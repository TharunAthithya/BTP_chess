# Chess Analysis Interpreter (`backend/analysis`)

The **Chess Analysis Interpreter** is a deterministic, machine-readable semantic analysis layer designed for the `chess-coach` backend. It converts raw Stockfish engine analysis, move notation, and board geometry into structured `ChessEvent` objects without generating any natural-language coaching prose.

---

## 1. Purpose of Chess Interpreter
The interpreter bridges the gap between raw numeric engine outputs (evaluations, principal variations, best moves) and high-level chess concepts (tactical motifs, piece safety blunders, king safety hazards). Its sole responsibility is to answer **WHAT** happened on the board. It provides a clean, factual contract for the future **Coach Brain** decision layer.

---

## 2. Input Contract
The interpreter accepts position and move information via its public entry point:

```python
ChessInterpreter.interpret_move(
    board_before: Union[chess.Board, str],
    move: Union[chess.Move, str],
    engine_before: Optional[Dict[str, Any]] = None,
    engine_after: Optional[Dict[str, Any]] = None
) -> List[ChessEvent]
```

- `board_before`: FEN string or `chess.Board` representing the position prior to the move.
- `move`: SAN/UCI string or `chess.Move` object played by the active player.
- `engine_before`: Optional Stockfish evaluation dict prior to the move (keys: `evaluation_cp`, `mate`, `best_move`).
- `engine_after`: Optional Stockfish evaluation dict after the move (evaluated relative to side-to-move).

---

## 3. Output Contract
Returns a prioritized `List[ChessEvent]` (or a dictionary via `interpret_move_ranked(...)` containing `"primary_event"` and `"secondary_events"`).

```python
class ChessEvent(BaseModel):
    event_type: EventType
    severity: Severity
    theme: EventTheme
    move: str
    best_move: Optional[str] = None
    evaluation_before: float
    evaluation_after: float
    evaluation_loss: float
    side: str  # "white" or "black"
    piece: Optional[str] = None
    square: Optional[str] = None
    confidence: float  # [0.0, 1.0]
    evidence: List[str]
```

---

## 4. Supported Event Types
- `HANGING_PIECE`: Undefended or underdefended active player piece exposed to capture.
- `FORK`: Double attack against multiple valuable targets.
- `PIN`: Absolute pin (to King) or relative pin (to higher-value piece behind).
- `SKEWER`: Line attack forcing a front target to move or exposing a rear target.
- `MISSED_THREAT`: Player move failing to address immediate opponent mate or forcing attack.
- `KING_SAFETY_FAILURE`: Exposing the King, destroying pawn shields, or allowing forcing checks/mates.
- `CALCULATION_FAILURE`: Overlooking short 1–3 ply concrete tactical opportunities or recaptures.

---

## 5. Severity Model
Severity is calculated strictly from evaluation loss in pawns (`calculate_severity(evaluation_loss)`):
- `LOW`: `loss < 0.50` pawns
- `MEDIUM`: `0.50 <= loss < 1.50` pawns
- `HIGH`: `1.50 <= loss < 3.00` pawns
- `CRITICAL`: `loss >= 3.00` pawns (or direct King/Queen forks and forced mates)

---

## 6. Evaluation Perspective
All evaluations are normalized into decimal pawns from the **moving player's perspective**:
- `evaluation_before`: positive means player is leading.
- `evaluation_after`: positive means player is leading after move.
- `evaluation_loss`: `max(0.0, evaluation_before - evaluation_after)`. Always non-negative.
- Symmetrical for both White and Black.

---

## 7. Confidence Meaning
`confidence` is a float in `[0.0, 1.0]` representing detector certainty based on explicit chess facts:
- High confidence (`0.95`–`0.99`): Direct undefended hanging major pieces or forced checkmates.
- Moderate confidence (`0.85`–`0.92`): Positional king safety weaknesses or complex calculation failures.

---

## 8. Event Ranking
Events are sorted deterministically using architectural hierarchy:
1. `KING_SAFETY_FAILURE` (Priority 1)
2. `HANGING_PIECE` (Priority 2)
3. `FORK` (Priority 3)
4. `PIN` (Priority 4)
5. `SKEWER` (Priority 5)
6. `MISSED_THREAT` (Priority 6)
7. `CALCULATION_FAILURE` (Priority 7)

Secondary sorting is applied by `Severity` (`CRITICAL` > `HIGH` > `MEDIUM` > `LOW`), then by `evaluation_loss` descending.

---

## 9. Primary / Secondary Event Model
- **Primary Event**: The highest-priority `ChessEvent` in the ranked list.
- **Secondary Events**: All remaining detected events. Useful as supporting evidence for Coach Brain.

---

## 10. Detector Responsibilities
Each detector function is isolated and single-purpose:
- `detect_hanging_piece()`
- `detect_fork()`
- `detect_pin()`
- `detect_skewer()`
- `detect_missed_threat()`
- `detect_king_safety_failure()`
- `detect_calculation_failure()`

---

## 11. False-Positive Philosophy
The interpreter prioritizes **precision over recall**. Ambiguous moves prefer **NO EVENT** over an incorrect event. Sound sacrifices (`eval_loss < 0.5`), pinned attackers, and equal material exchanges are filtered out.

---

## 12. Unit Testing Approach
Unit tests in `backend/tests/test_chess_interpreter.py` mock engine evaluation data and verify detector behavior deterministically across edge cases, serialization formats, color symmetry, and ranking rules without external engine or DB dependencies.

---

## 13. Stockfish Integration Testing Approach
Integration tests in `backend/tests/test_chess_interpreter_integration.py` invoke actual Stockfish engine instances to verify end-to-end pipeline compatibility.

---

## 14. What the Interpreter Does NOT Do
- Does **NOT** generate conversational text, coaching advice, or lessons.
- Does **NOT** depend on Gemini or LLM calls.
- Does **NOT** query or mutate the SQLite database.
- Does **NOT** maintain user profile state or learning history.

---

## 15. Future Coach Brain Integration Point
```text
                    STOCKFISH
                        │
                        ▼
                 Raw Chess Analysis
                        │
                        ▼
              CHESS INTERPRETER
                        │
                  ChessEvent[]
                        │
                        ▼
             [NEXT PHASE: COACH BRAIN]
                        │
                        ▼
               Coaching Decision
                        │
                        ▼
                    GEMINI
```
The interpreter terminates cleanly at `List[ChessEvent]`. The future **Coach Brain** will consume `ChessEvent[]` to determine **WHY** it matters, **WHAT** to teach, and **HOW** to teach it.
