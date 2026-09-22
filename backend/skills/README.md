# Phase 2 — Skill System & Coaching Journey Architecture

## Overview

The Skill Engine transforms objective `ChessEvent` models produced by the Chess Analysis Interpreter into persistent player skill evidence, maintaining a deterministic, explainable skill state for each player.

```
Stockfish
    ↓
Chess Analysis Interpreter (ChessEvent)
    ↓
Skill Mapper (SkillEvidence)
    ↓
Skill State Engine (Confidence / Mastery)
    ↓
Persistent Storage (player_skills & skill_evidence)
    ↓
Primary Skill Selection Engine
    ↓
Coaching Journey Service
```

This system avoids non-deterministic LLM calculations for player skill tracking. All skill state transitions, evidence weighting, confidence updates, and primary skill selections are 100% deterministic, explainable, and unit-testable.

---

## Foundation Skill Taxonomy

Phase 2 establishes exactly 5 foundation skills:

| Skill ID | Name | Category | Priority | Description |
|---|---|---|---|---|
| `threat_awareness` | Threat Awareness | TACTICS | 1 | Detects and addresses opponent threats, checks, and attacks |
| `piece_safety` | Piece Safety | PIECE_SAFETY | 2 | Keeps pieces defended and prevents hanging material |
| `move_verification` | Move Verification | CALCULATION | 3 | Performs pre-move blunder checks on destination squares |
| `checks_captures_threats` | Checks/Captures/Threats | TACTICS | 4 | Systematically scans forcing candidate moves every turn |
| `basic_calculation` | Basic Calculation | CALCULATION | 5 | Calculates short forcing variations (1–3 plies) accurately |

---

## Domain Models

### `PlayerSkillState`
- `player_id`: Player unique identifier.
- `skill_id`: Foundation skill identifier.
- `confidence` ($[0.0, 1.0]$): System belief in player's skill possession.
- `mastery` ($[0.0, 1.0]$): Demonstrated performance consistency.
- `evidence_count`: Total accumulated behavioral evidence records.
- `status`: Controlled `SkillStatus` enum.
- `last_evidence_at`, `created_at`, `updated_at`: Timestamps.

### `SkillStatus` Enum
- `NEW`: Initial cold-start state (`evidence_count < 3`).
- `LEARNING`: Early evidence gathered, low mastery ($< 0.4$).
- `DEVELOPING`: Repeated evidence with improving performance ($0.4 \le \text{mastery} < 0.7$).
- `STABLE`: Consistent successful demonstrations ($0.7 \le \text{mastery} < 0.85$).
- `MASTERED`: High sustained evidence ($\text{mastery} \ge 0.85$, $\text{confidence} \ge 0.7$).
- `MAINTENANCE`: Mastered skill needing periodic reinforcement.
- `REFRESH`: Skill showing meaningful recent regression due to severe blunders.

---

## Event → Skill Mapping

`ChessEvent` instances map deterministically to primary and secondary skills:

| Event Type | Primary Skill | Secondary Skill |
|---|---|---|
| `HANGING_PIECE` | `piece_safety` | `move_verification` |
| `MISSED_THREAT` | `threat_awareness` | `checks_captures_threats` |
| `FORK` | `threat_awareness` | `checks_captures_threats` |
| `PIN` | `threat_awareness` | `piece_safety` |
| `SKEWER` | `threat_awareness` | `piece_safety` |
| `KING_SAFETY_FAILURE` | `threat_awareness` | `piece_safety` |
| `CALCULATION_FAILURE` | `basic_calculation` | `move_verification` |

---

## Evidence Weighting & Bounded Update Engine

### Evidence Weight Formula
$$W = \text{SeverityWeight} \times \text{RelevanceWeight} \times \text{DetectorConfidence} \times \text{EvalLossFactor}$$
Where:
- `SeverityWeight`: `CRITICAL` (1.0), `HIGH` (0.75), `MEDIUM` (0.5), `LOW` (0.25).
- `RelevanceWeight`: `primary` (1.0), `secondary` (0.5).
- `EvalLossFactor`: $\min(1.5, \max(0.5, 0.5 + 0.1 \times \text{evaluation\_loss}))$.
- $W$ is bounded within $[0.05, 1.0]$.

### Bounded Confidence Update Formula
- **Positive Evidence**: $\text{conf}_{\text{new}} = \min(1.0, \text{conf} + W \times \eta \times (1.0 - \text{conf}))$
- **Negative Evidence**: $\text{conf}_{\text{new}} = \max(0.0, \text{conf} - W \times \eta \times \text{conf})$
Where learning rate $\eta = 0.15$.

### Mastery Formula
$$\text{PositivityRatio } R_{pos} = \frac{\text{positive\_evidence}}{\text{total\_evidence}}$$
$$\text{VolumeScale } E = \min(1.0, \frac{\text{total\_evidence}}{10.0})$$
$$\text{Mastery} = \min(1.0, \max(0.0, (0.6 \times R_{pos} + 0.4 \times \text{confidence}) \times E))$$

---

## Primary Skill Selection & Supporting Habits

- **Cold-Start**: If total evidence count $< 3$, returns `{"primary_skill": null, "reason": "INSUFFICIENT_EVIDENCE"}`.
- **Priority Scoring**: Evaluates candidate skills using status multipliers (`REFRESH` > `LEARNING` > `DEVELOPING` > `NEW` > `STABLE` > `MASTERED`), weakness gap, recent negative evidence boost, and skill priority tie-breaker.
- **Supporting Habits**: Maps the primary skill to actionable habits:
  - `threat_awareness` $\rightarrow$ "Before every move, identify opponent's checks, captures and threats."
  - `piece_safety` $\rightarrow$ "Before moving, verify whether your destination piece can be captured."
  - `move_verification` $\rightarrow$ "Perform a final blunder-check before committing the move."
  - `checks_captures_threats` $\rightarrow$ "Scan forcing moves before choosing a move."
  - `basic_calculation` $\rightarrow$ "Calculate forcing responses for 2–3 plies before committing."

---

## Database Storage & Testing

- SQLite Tables: `player_skills` (PRIMARY KEY `(player_id, skill_id)`), `skill_evidence`.
- Fully isolated in pytest using temporary SQLite fixtures (`isolated_db`), ensuring `backend/chess_coach.db` is never modified during tests.
