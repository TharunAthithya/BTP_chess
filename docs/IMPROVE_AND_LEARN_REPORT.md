# Improve & Learn: Complete Technical and Pedagogical Report

**Repository:** `TharunAthithya/BTP_chess`  
**Inspected branch:** `coach_brain`  
**Report date:** 2026-11-13  
**Scope:** Existing Learn and Improve product flows, their teaching methodology, backend implementation, persistence, APIs, AI/engine responsibilities, tests, and limitations.

> **Reading this report correctly:** “Implemented” means supported by the inspected code. “Documented result” means recorded in `PROJECT_DOCS.md`; it is not a fresh test run in this review. Product proposals and incomplete ideas are explicitly labelled. No application code was changed while preparing this report.

---

## 1. Executive summary: what Learn and Improve are designed to do

Aura has two related but different learning products:

- **Learn** is the concept academy. A player chooses a chess skill even if Aura has not yet detected a personal weakness in it. The system teaches the idea, demonstrates it on a board, checks understanding, gives progressively more difficult positions, and eventually asks the player to use the skill in a complete game.
- **Improve** is the personalised correction loop. It starts from weaknesses detected in a player's analysed games or recorded skill evidence. It explains why the weakness matters, gives a correction routine and board habit, and trains the player on new positions before testing whether the habit appears in real play.

They share the adaptive training engine and the same opportunity-based skill-evidence model for the five supported curriculum skills. Their entry points and purpose remain different: Learn starts from a selected concept; Improve starts from evidence about this particular player.

The central teaching principle is:

**Explain the idea → show it on a real legal board → ask the player to recognise it → let the player execute it → require calculation and planning → test transfer in a normal game.**

The system does not treat “the player saw the answer” as proof of learning. Hints, solution reveals, mistakes and independent attempts are tracked separately. Completing a training level is also not automatically equivalent to permanent mastery.

### The two journeys at a glance

| | Learn | Improve |
|---|---|---|
| Starting point | Player chooses a skill | Recorded weakness / skill evidence |
| Main question | “How do I learn this chess idea?” | “How do I correct this recurring problem?” |
| Skill selection | Five-item curriculum catalogue | Ranked player-specific weakness list |
| Teaching | Four-step visual lesson and board demonstration | Meaning, impact, correction steps, habit; guided coaching where needed |
| Practice | Fresh positions at increasing complexity | Fresh positions targeted at the detected weakness |
| Progress evidence | Independent, varied skill opportunities | Shared evidence for adaptive-supported skills; separate legacy progress for unsupported families |
| Final test | Complete game with skill-focused opponent policy | Complete real-game proof for supported adaptive skills; legacy proof flow for other families |

---

## 2. Product architecture and end-to-end flow

The current 3D frontend is in `chess-frontend/`. The legacy 2D frontend in `frontend/` still contains older Learn, Train and Improve components. The active 3D app routes hash navigation to the new `LearnPage` and `ImprovePage`.

### High-level architecture

```mermaid
flowchart TD
    P[Player] --> UI{Choose learning route}
    UI -->|Learn| LH[LearnPage / LearnStudio]
    UI -->|Improve| IH[ImprovePage]
    LH --> LA[/api/learn]
    IH --> IA[/api/improve]
    IA --> WP[Improve weakness profile]
    WP --> E[Game + skill evidence]
    LA --> LS[learn_service]
    IA --> IS[improve_service]
    IS -->|supported skill| LS
    IS -->|legacy / unsupported family| LEG[Legacy Improve session]
    LS --> GEN[Position generation]
    GEN --> PY[chess / legal move checks]
    GEN --> SF[Stockfish verification]
    LS --> DB[(SQLite improve_sessions)]
    LS --> EV[(skill_practice_evidence)]
    LEG --> DB
    SF --> GR[Move grading and opponent reply]
    GR --> EV
    LS --> COACH[Deterministic lesson + grounded coach chat]
    COACH --> UI
    EV --> M[Mastery / readiness estimate]
    M --> UI
    GR --> PROVE[Level 4 full-game transfer]
    PROVE --> EV
    PROVE --> GH[(game history / match evidence)]
```

### Learn request lifecycle

1. The 3D app opens `#learn`; `chess-frontend/src/components/learn/LearnPage.tsx` loads the player ID from local storage.
2. It calls `GET /api/learn/skills` to load the five-skill catalogue and each skill's saved level/readiness.
3. The player chooses a skill. The page calls `POST /api/learn/sessions`.
4. `backend/training/learn_service.py` creates or resumes a persisted session in `improve_sessions`, generates a verified position and returns a public session object.
5. The frontend renders a demonstration/lesson or practice board.
6. Moves go to `POST /api/learn/sessions/{sid}/move`; lesson, hint, reflection, next-stage and chat actions go to `POST /api/learn/sessions/{sid}/action`.
7. The service evaluates chess actions, records one evidence observation per completed exercise when a genuine skill opportunity exists, persists the state and returns the updated session.
8. The frontend refreshes the mastery estimate and stage progress from the returned session.

### Improve request lifecycle

1. The app opens `#improve`; `ImprovePage.tsx` loads the player's weakness list using `GET /api/improve/weaknesses`.
2. `training.improve_service.profile()` assembles and prioritises weakness candidates.
3. The player selects a weakness. `POST /api/improve/sessions` starts or resumes training.
4. If the weakness maps to one of the five adaptive skills, Improve creates a session with `source = improve_adaptive` and delegates the actual adaptive curriculum to `learn_service`.
5. If it maps to a recognised but not curriculum-supported family, Improve uses its legacy session generator and coaching state.
6. Moves, hints, guided coaching, reflections, chat, next positions and game completion use the Improve session endpoints.
7. The frontend stores the session ID in session storage so the player can resume it during that browser session.

### Important architectural distinction

There are older endpoints and UI components under `/api/training` and `frontend/src/`. They are not the same as the new 3D Learn/Improve route. The newer 3D pages use `/api/learn` and `/api/improve`. This report treats the latter as the primary implementation and calls out legacy components separately where they can otherwise cause confusion.

---

## 3. How Aura identifies what a player should learn

### Learn: player-selected skill

Learn does not require a weakness diagnosis first. Its catalogue is defined in `backend/training/learn_service.py`:

1. **Knight forks** (`fork`)
2. **Absolute pins** (`pin`)
3. **Mating patterns** (`mate`)
4. **Piece safety** (`safety`)
5. **Development** (`development`)

Each entry has a display name, category and tagline. The catalogue also returns the player's current level, any existing session ID, and the current mastery/readiness estimate.

### Improve: player-specific weakness selection

Improve assembles candidate weaknesses from multiple existing sources:

- Rows in the `weaknesses` table, including skill, sub-skill, severity and lifecycle status.
- Weakness labels already stored in `player_profiles.weaknesses` after completed-game analysis.
- Foundation-skill evidence in `skill_evidence`; a skill can be surfaced when at least two negative observations exist and it is not already represented.

For each candidate, the service attaches a concept-family mapping, a human explanation, a correction routine, and—where it can be attributed—a link to a relevant reviewed-game position.

### Improve prioritisation

The current profile logic combines four signals:

- **Frequency (35%):** proportion of negative evidence among the available evidence.
- **Severity (25%):** how damaging the negative evidence was; recorded engine loss is normalised, or the weakness severity label supplies a fallback.
- **Recency (20%):** recent evidence receives more weight using a 30-day half-life.
- **Practice need (10%):** fewer independent solves means more need for practice; if there are no practice results, a neutral default is used.

The implemented score is normalised by the sum of the configured weights (0.90). The UI turns it into High, Medium or Low priority. This is a heuristic ranking, not a clinically or statistically validated diagnosis of chess ability.

### Mapping a weakness to a teaching family

`training.improve_service.family()` maps text to broad practice families such as fork, fork defence, pin, mate, safety, development, endgame and tactics. The adaptive Learn curriculum currently has five supported skills. A family can be recognised by Improve but still not be supported by the new adaptive curriculum; those cases remain in the legacy Improve path rather than being silently mapped to an unrelated skill.

---

## 4. The actual learning pathway: how one skill is taught

The adaptive curriculum uses four levels. The UI labels are:

1. **See the idea**
2. **Spot the pattern**
3. **Build the plan**
4. **Use it in play**

The backend stores the levels as 1–4. Level 4 is a full game rather than another isolated puzzle.

### Level 1 — See the idea

Purpose: give the learner a first mental model and show why the skill matters.

- The backend finds a legal starting position and an engine-verified move that demonstrates the target skill.
- It creates a short sequence of demonstration frames, each with a FEN, move, explanatory caption and highlighted squares.
- The Learn lesson generator derives four teaching beats from the verified move and the before/after board:
  1. Meet the idea.
  2. Watch what changes.
  3. Understand why.
  4. Put it into words.
- The 3D board highlights the relevant piece, destination, target squares or attack lines.
- The player can step backward, advance, replay and ask Aura a question about the current board.
- The final understanding check uses concept-specific multiple-choice answers. The correct answer is not sent to the browser as part of the public lesson payload.
- After a correct answer, the frontend automatically opens fresh practice.

Examples of what the four beats teach:

- **Fork:** one knight attacks two valuable targets; the player sees the two attack lines and why the opponent cannot save both targets.
- **Pin:** a piece is tied to its king; moving it off the line would expose the king to check. The lesson also explains that a pinned piece may still move along the line if the king remains safe.
- **Mate:** checkmate means the king is attacked and has no legal escape; the lesson distinguishes check from checkmate.
- **Safety:** identify threatened pieces and check the destination square, not just whether the moving piece escapes.
- **Development:** move minor pieces from their starting squares into useful play to improve control and prepare king safety.

The lesson content is generated from the actual verified demonstration board by `backend/training/learn_lessons.py`; it is not simply a generic paragraph detached from the position.

### Level 2 — Spot the pattern

Purpose: move from watching the answer to recognising the target skill in a new position.

- The player receives a fresh board rather than the original game position.
- The target motif should be immediately available in the position and on the engine's preferred line.
- The player must choose a legal move that demonstrates the concept.
- The backend checks both general engine soundness and whether the move actually expresses the target motif.
- A successful move completes the exercise and becomes an independent result only if the player did not rely on hints, reveals or mistakes.
- Position diversity is tracked; the learner cannot satisfy the requirement by repeatedly solving the same structural pattern.

For most skills, the level-progress requirement is four independent solutions across at least three different structural families. Mating patterns have a special curriculum requirement at Level 2: two examples each of back-rank mate, supported-queen mate and two-rook mating net (six total). The special mate requirement accepts assisted completions for its pattern coverage, while the general skill-readiness evidence still distinguishes independent from assisted work.

### Level 3 — Build the plan

Purpose: teach the learner to prepare and calculate, not merely recognise an obvious one-move motif.

- Positions contain more pieces and are derived from denser legal play or engine-discovered lines.
- The motif is not necessarily available as an immediate move. The engine's principal variation is searched for a target opportunity several of the player's turns ahead.
- The player must make sound preparatory moves and keep the skill opportunity reachable.
- The service can derive a shorter starting position from a longer verified engine line when needed.
- The opponent's reply is selected from sound engine candidates, with preference for a reply that preserves or tests the target motif.
- Off-goal or unsound moves enter a reflection/retry flow rather than being counted as a successful demonstration.

The normal Level 2/3 progression requirement is still evidence-based: four independent plans/solves over at least three structural position families. The exact number of attempts is not a fixed number of games; the player may need more attempts if evidence is weak or lacks variety.

### Level 4 — Use it in play

Purpose: test transfer from a training position into a normal chess game.

- The board starts from the normal chess starting position.
- The player plays a complete game against Stockfish.
- The opponent is not allowed to make arbitrary blunders just to help the student. Its move selection favours sound lines that expose, preserve or test the active skill.
- The game is played normally; the player is not told every time the target motif is available.
- The service records genuine opportunities, successful recognition, missed opportunities, mistakes and whether the player needed hints.
- If no verified opportunity for the target skill occurs in the game, that game is marked as having no opportunity and does not count as a skill failure.
- A full-game observation is recorded only when the game actually contained relevant opportunities.

This is the most important distinction between puzzle success and skill transfer: solving a fork puzzle does not prove the player will notice a fork in an ordinary game.

---

## 5. How many ways does Aura help the player learn?

There are several distinct teaching and practice mechanisms. They are not all separate courses; they are different forms of support used at different points in the pathway.

| Method | What the player experiences | What it is for |
|---|---|---|
| 1. Concept explanation | Meaning, impact, steps and a reusable board habit | Build the mental model |
| 2. Visual demonstration | Verified move played on the 3D board with highlights/arrows | Make the idea visible |
| 3. Step-by-step lesson | Four short teaching beats with navigation/replay | Explain cause and effect |
| 4. Understanding check | Concept-specific multiple-choice question | Check immediate comprehension |
| 5. Pattern-recognition exercise | Fresh position; player finds the target move | Recognise the motif independently |
| 6. Multi-move calculation | Prepare the position and keep the motif reachable through replies | Build calculation and planning |
| 7. Realistic application | More populated positions with less obvious motifs | Generalise beyond simple examples |
| 8. Guided hints | Progressive clues, visual rings/arrows, piece or target guidance | Scaffold a learner who is stuck |
| 9. Board-grounded chat | Ask questions about the current FEN; receive engine-grounded help | Resolve confusion without guessing |
| 10. Reflection and retry | Explain the intention behind a questionable move, inspect the provisional board, then retry | Correct misconceptions and move-selection habits |
| 11. Simpler fresh position | Step down to an easier new board when the current one is too difficult | Prevent repeated failure |
| 12. Solution reveal / reviewed attempt | Show the engine's recommended move and let the learner explore it | Demonstrate a solution, but not award independent credit |
| 13. Full-game transfer test | Play a complete game where the opponent policy tests the target skill | Check real-play application |
| 14. Progress/readiness feedback | See independent results, evidence count, confidence and whether review is due | Make progress visible and guide next practice |

**How many?** The implementation provides at least 14 distinguishable learning/support mechanisms in the combined Learn and Improve experience. Some are available only in Improve's guided legacy path or only at a particular stage; they are not 14 buttons shown simultaneously.

### Improve's guided-help ladder

The older/legacy Improve session has an additional explicit guided-coaching sequence. It can offer:

- Piece-movement basics.
- Piece-value basics.
- Destination-square safety.
- Target recognition (for example, recognising both fork targets).
- A demonstration of the target move and, where useful, an engine reply.
- Progressive clues, from a starting clue to more explicit help or demonstration.
- A simpler fresh position after repeated attempts or hints.

The guided component records how much help was used. It does not treat a move shown by Aura as an independent solve.

---

## 6. How positions and exercises are generated

The system does not simply take a random board and label it “fork” or “pin”. It tries to generate a legal position and then verify that the requested idea exists.

### Candidate generation

In `training.learn_service.generate()`:

- Levels 1–2 use the simpler legal position constructor in `training.improve_service.candidates()`.
- Level 3 uses legal-history play and the seed/search candidates in `training.skill_positions.candidates()`.
- Mating-pattern curriculum has special legal template variations for the required mate types.
- Candidate positions are filtered by uniqueness, piece density, legal state, and whether the skill can be found on the engine line.
- The search has a bounded time budget (45 seconds in Learn generation).
- If no suitable position is found, the service returns a retryable error and preserves the player's saved progress. It does not knowingly substitute an unrelated puzzle.

### Engine validation

For each candidate, Stockfish is used to:

1. Analyse the current board.
2. Obtain the best line.
3. Reject positions where the player is already in a materially bad position beyond the configured tolerance.
4. Search the principal variation for the target skill.
5. Check the distance to the opportunity. Immediate opportunities are used for simpler levels; Level 3 requires a longer preparation distance.
6. Check structural diversity so practice is not just repeated near-identical boards.

The code uses python-chess to validate legal moves and identify board features. Stockfish evaluates the position and supplies principal variations. The generated position is therefore checked by chess logic and engine analysis before it is presented.

### Freshness

The generator tracks seen positions and also avoids positions copied from the player's reviewed games where the relevant FEN can be found. This is intended to prevent memorising the answer from the original mistake instead of learning to recognise the concept in a new setting.

### Opponent policy

For multi-move exercises and full games, the opponent reply is chosen from legal Stockfish candidate moves. The selector first filters for acceptable engine quality, then favours replies whose engine line preserves or tests the target motif. The bot is therefore skill-conditioned, not simply cooperative.

A principal variation is an engine's best calculated line, not a promise that every opponent must play that line. The report and UI should not describe a candidate line as forced unless the engine evidence actually supports that claim.

---

## 7. Move grading, feedback, hints and reflection

### Move grading

For an exercise move, the service checks:

- The session and exercise ID are current.
- The submitted FEN matches the expected current board.
- It is the player's turn.
- The move is legal.
- The engine's evaluation before and after the move.
- Whether the move demonstrates or preserves the target skill.
- Whether a verified target opportunity is present.

A move can be legal and still be wrong for the lesson. For example, a sound developing move does not satisfy a knight-fork recognition exercise if it does not address the fork objective. Conversely, the system should not reject a sound alternative simply because its SAN text differs from one preferred answer; the motif detector and engine evidence are the relevant checks.

### Feedback categories

- **Sound and on target:** continue the sequence or complete the exercise.
- **Sound but off target:** explain that it does not address the current skill and ask the learner to reconsider the objective.
- **Engine-unsound:** show that the opponent has a stronger reply and request reflection/retry.
- **Assisted:** the learner succeeds after hints or solution exposure; the result is recorded as assisted/reviewed, not independent.
- **No verified opportunity:** especially in a full game, do not record an artificial failure when the motif never occurred.

### Reflection

In Improve's guided flow, a rejected or questionable legal move can be shown as a provisional board state. The live exercise position does not advance while the player reflects. The player can choose an intent such as unsure, explain, improve, threat or another guided category and optionally type an explanation. The service compares named squares/pieces with board facts and can show whether the moved piece attacks the named target or whether the destination is attacked. The player can then retry from the original position.

This is deliberately narrower than claiming to understand every natural-language chess plan. The board facts and engine remain the authority; the text helps the learner reason about them.

### Hints and solution reveal

Hints are contextual. Learn can provide a board-checked move clue and a chat explanation; Improve has a progressive visual clue ladder and optional explicit demonstration/reveal. Asking for a clue, using a hint or revealing a solution changes the attempt's independence status. The learner can still learn from assisted work, but it does not inflate independent mastery.

---

## 8. Role of Gemini, Stockfish and deterministic chess logic

The architecture separates chess truth from natural-language teaching.

| Responsibility | Primary mechanism |
|---|---|
| Legal moves, board state, attacks, pins, check, FEN | python-chess / chess.js |
| Position evaluation and principal variation | Stockfish |
| Candidate position verification | Stockfish + deterministic motif checks |
| Move grading | Stockfish evaluation + motif/goal checks |
| Opponent replies | Stockfish candidate filtering and skill-aware selection |
| Lesson text and board annotations | Deterministic templates derived from the verified board |
| Guided Improve reflection | Deterministic board facts and chess checks |
| Open-ended conversational questions | Existing Gemini-backed training coach, supplied with current FEN and engine context |
| Mastery/readiness calculation | Deterministic Python/statistical logic |

### Does Gemini decide whether a move is correct?

No. The adaptive Learn move endpoint calls the service's engine-based grading path. Gemini is not the scoring authority for independent success or skill mastery.

### What Gemini does

The Learn lesson chat can call the existing `handle_training_chat()` service with the FEN of the current lesson step and the learner's question. The training coach gathers engine facts and passes context to Gemini. If the conversational service fails, the lesson falls back to its deterministic lesson explanation.

Improve chat similarly uses the current board context and the existing training coach. The guided instruction and board-grounded reflection are largely deterministic. This reduces the risk that an LLM invents a fork, pin or legal move.

### Grounding boundary

The LLM is a teaching-language layer. It may explain, answer a question or adapt wording, but it must not replace legal move validation, Stockfish evaluation or the deterministic skill evidence rules.

---

## 9. Personalisation: how Learn and Improve adapt to a player

### Improve personalisation

Improve selects a weakness from the player's game/skill evidence and attaches a skill-specific guide. Its profile includes priority, severity, occurrences, practice count, independent solves, assisted solves, current stage and attributable reviewed-game evidence.

For example, a player repeatedly missing knight forks can receive a fork-specific definition, impact statement, three correction steps, a board habit and fork-only training positions. Another player with piece-safety errors receives attacked-piece and destination-safety instruction instead.

### Learn personalisation

Learn lets the player choose any of the five concepts, then remembers the saved level and session. The catalogue shows a readiness estimate for each player/skill. The generator adapts challenge based on recent independent results and uses prior evidence to avoid repeatedly showing the same structure.

### Difficulty adaptation

The adaptive state maintains a challenge value. Independent completion raises the challenge; assisted or unsuccessful work lowers it. Position generation uses this challenge when deciding how much material/complexity to include. This is not a guarantee that every next position will be exactly one rating point harder; generation is constrained by finding a legal, relevant, engine-verified position.

### Player DNA is adjacent, not the same mastery model

The repository also contains a Player DNA / trait model in `services/player_dna.py`, with traits such as fork recognition, calculation depth, piece safety, opening repertoire and endgame conversion. It includes rating-band priors, evidence updates, coaching goals, hypotheses and a simple SRS recommendation schedule.

That model is useful context for player intelligence, but it should not be confused with the newer adaptive skill-readiness model in `training/skill_mastery.py`. The latter is the one used by the new Learn curriculum to decide evidence-based readiness for a skill level.

---

## 10. Mastery, progression and spaced repetition

### Practice evidence dimensions

The shared mastery service defines the following nominal weights:

| Dimension | Weight | What it represents |
|---|---:|---|
| Recognition | 25% | Did the player notice the relevant opportunity? |
| Execution | 30% | Did the player carry out a sound move/sequence? |
| Planning | 20% | Did the player preserve a valid plan through the position? |
| Conversion | 15% | Did the player turn the opportunity into a useful result? |
| Independence | 10% | Was the success achieved without help/reveal? |

The weighted score is stored as a performance summary. It is important not to mistake this weighted score for the entire readiness decision.

### Readiness calculation

The current implementation:

- Stores one evidence row per exercise, using the exercise ID to avoid duplicate inserts.
- Reads up to 80 recent observations for the same user, skill and level.
- Deduplicates correlated examples by structural family and day.
- Uses independent successes to estimate the success rate.
- Applies a Beta(2,2)-style smoothed estimate: `(successes + 2) / (observations + 4)`.
- Calculates a one-sided 90% Wilson lower confidence bound.
- Requires at least three distinct structural families.
- Checks the recent independent-success rate.
- Applies skill-specific target thresholds.

| Skill | Target readiness |
|---|---:|
| Fork | 85% |
| Pin | 82% |
| Mate | 88% |
| Safety | 85% |
| Development | 80% |

Readiness requires the lower bound to be within 10 percentage points of the target, the recent rate to meet the target, and at least three structural families. When enough independent timed observations exist, a fluency check is also applied. The target thresholds are research parameters, not experimentally proven universal standards.

### Time and retention

The Learn UI tracks active time for the first relevant recognition opportunity. After at least six valid timed independent observations, the service compares the recent median time with the player's baseline median. This is a secondary readiness check; the system is not supposed to reward random speed at the expense of correct calculation.

The service also exposes:
- `retention_checked`: whether there is an independent observation separated from another by at least a day.
- `review_due`: whether the newest observation is more than three days old.

These are indicators, not a fully automated spaced-repetition scheduler. The current code does not itself create calendar reminders or guarantee a scheduled review exercise is pushed to the player.

### Separate legacy SRS

The older Player DNA service calculates recommended intervals from trait value, trend and confidence (1, 3, 5 or 14 days). That is a simple recommendation list. It is not the same as the newer skill mastery evidence model and should be described separately in a presentation.

---

## 11. Database and persistence model

The new adaptive Learn/Improve sessions share SQLite persistence.

| Table | Purpose |
|---|---|
| `improve_sessions` | Stores session ID, user ID, weakness key, serialised session state and update time. Learn and adaptive Improve sessions are stored here. |
| `skill_practice_evidence` | Stores one skill/level evidence payload per exercise, including score, dimensions, independence, structural family, time and timestamp. |
| `weaknesses` | Stores game-derived weakness records and lifecycle state for the legacy/Improve entry path. |
| `skill_evidence` | Stores positive/negative skill observations derived from chess events. Used in skill diagnosis and Improve candidate assembly. |
| `player_skills` | Stores foundation-skill confidence, score, mastery, evidence count and status. |
| `player_profiles` | Stores player-level performance, strengths/weaknesses and phase ratings. |
| `game_history` | Stores reviewed games and their analysis response/metadata. Used for evidence attribution and transfer context. |
| `player_dna_traits` | Stores Player DNA trait values, confidence, evidence count and trend. |
| `player_coaching_goals` | Stores coaching goal text, exit condition and lifecycle. |
| `causal_hypotheses` | Stores competing hypotheses about why a weakness occurs. |
| `opportunity_tracks` | Stores concept opportunities and recognition counts in the Player DNA model. |
| `meta_learning_profiles` | Stores learning velocity, preferred teaching mode, forgetting-curve days and frustration tolerance. |

The adaptive session state is serialised JSON. It includes the current skill, level, weakness context, current exercise, FEN, attempts, hints, results, seen positions, progress and, where relevant, lesson navigation or full-game opportunity counters.

The API uses an `X-User-Id` header for the user-scoped Learn/Improve endpoints. Session reads are checked against the owner ID. The frontend also stores the Learn player ID in local storage and the active Improve session ID in session storage.

---

## 12. API inventory

### Learn API — `backend/api/learn_endpoints.py`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/learn/skills` | List the five curriculum skills and readiness |
| POST | `/api/learn/sessions` | Start/resume a selected skill |
| GET | `/api/learn/sessions/{sid}` | Load a saved session for the current player |
| POST | `/api/learn/sessions/{sid}/move` | Submit a move for engine grading |
| POST | `/api/learn/sessions/{sid}/action` | Lesson navigation, answer, hint, chat, reflection, retry, next/practice actions |

### Improve API — `backend/api/improve_endpoints.py`

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/improve/weaknesses` | Return prioritised weakness/skill profile |
| POST | `/api/improve/sessions` | Start training for a weakness key |
| GET | `/api/improve/sessions/{sid}` | Resume session |
| POST | `/api/improve/sessions/{sid}/move` | Submit a move |
| POST | `/api/improve/sessions/{sid}/next` | Move to next position or stage |
| POST | `/api/improve/sessions/{sid}/end` | Finish a full-game proof session |
| POST | `/api/improve/sessions/{sid}/chat` | Ask the coach / reveal solution |
| POST | `/api/improve/sessions/{sid}/guide` | Request a guided teaching action |
| POST | `/api/improve/sessions/{sid}/reflect` | Submit move intention/reflection |

Both routers use the shared `get_current_user` dependency from `training_endpoints.py`, which reads `X-User-Id`. They share the session lock to protect mutable session state.

### Legacy APIs

The older `/api/training` routes expose a different weakness/session implementation. They should not be mixed into diagrams of the current 3D adaptive Learn/Improve flow unless the presentation is explicitly about the legacy prototype.

---

## 13. Caching and performance

The repository has a multi-level Stockfish/coaching cache architecture. The database defines:

- Engine cache TTL: 180 days.
- General explanation cache TTL: 365 days.
- Personalised coaching cache TTL: 30 days.

The adaptive position-generation and move-evaluation code can reuse the engine cache service through `services.engine_cache` / `managed_engine`. The Learn generator still performs current engine checks on candidate positions; cached evaluations help reduce repeated work where the cache key and analysis configuration match.

The position generator runs synchronously inside the training service with a bounded search budget. Improve generation has a shorter bounded search window; Learn generation allows up to 45 seconds. The UI has busy/error states and supports retry. This is a practical trade-off: only a validated exercise is returned, but the user may wait or receive a retry message when no suitable candidate is found.

The shared lock protects concurrent session mutations, but it also means long engine work can serialize other operations that use the same lock. This deserves performance measurement under concurrent users.

---

## 14. Testing and verification status

### What the project documentation records

The inspected `PROJECT_DOCS.md` records the following historical verification:

- **Improve v2:** 17 backend tests passed, including both colours, move idempotency, stale/illegal moves, multi-move replies, independent/assisted/reviewed outcomes, motif enforcement, progression, position uniqueness, evidence attribution and session recovery. Production frontend build passed; a Playwright browser check verified the redesigned flow and fresh 3D board.
- **Improve v3 guided coaching:** 28 backend tests passed across live Improve and guided-coaching tests. Coverage included demonstration/replay, both colours, reflection locks and persistence, ownership/stale exercise checks, grounded named-square feedback, progressive help and simpler practice. Production build and real-engine browser checks were recorded as passing.
- **Adaptive Learn + Improve reuse:** the project log records a combined 46-test backend regression suite, including all five initial concepts, long fork preparation, both colours, and the shared adaptive logic. Production frontend build passed; a fresh-player browser test covered the lesson, fresh practice, hints, session resume, mobile layout and Improve handoff.
- **Learn Studio v2:** 31 distinct relevant backend tests are recorded as passing, plus a browser suite for desktop/mobile layout, lesson resume, chat, wrong/correct answers, practice entry, hints and completion. The browser suite used deterministic legal positions and mocked conversational replies; it did not evaluate live AI answer quality.

### Verification performed for this report

This report was prepared by inspecting source and documentation on branch `coach_brain`. **Pytest and the frontend build were not rerun during this report-writing pass.** Therefore the pass counts above are historical results recorded in the repository's project log, not a claim that I executed the suite again on 2026-11-13.

The tests and browser evidence should be rerun against the exact commit intended for demonstration, especially because this repository contains both legacy and new frontends and several generations of training endpoints.

---

## 15. What is implemented, partial, legacy or not yet proven

### Implemented in the inspected adaptive path

- Five-skill Learn catalogue.
- Learn session persistence/resume.
- Four-step concept lesson for Learn.
- Verified board demonstration and visual annotations.
- Understanding check with private answer key.
- Fresh position generation and engine validation.
- Motif-aware move grading.
- Multi-move calculation/planning positions.
- Skill-conditioned engine replies.
- Guided hints/chat and reflection actions.
- Separate independent/assisted/reviewed outcomes.
- Shared practice evidence and statistical readiness estimate.
- Full-game Level 4 transfer attempt.
- Improve weakness profile, priority score, concept guide and session flow.
- Reuse of the adaptive Learn service for supported Improve skills.

### Partial or heuristic

- Weakness priority is a hand-designed weighted heuristic, not a learned diagnostic model.
- Motif-family mapping is based partly on weakness-name text.
- The five-skill catalogue is limited; not every chess concept is supported by the adaptive curriculum.
- Position generation has a bounded search budget and may fail to find a suitable board.
- Structural-family diversity is a proxy for generalisation, not a full measure of chess-position diversity.
- The mastery thresholds are configurable research values, not empirically calibrated standards.
- Improve's guided natural-language reflection verifies immediate board facts; it does not fully understand arbitrary strategic intent.
- The current delayed-retention flags are not a complete scheduling/notification system.

### Legacy or separate

- The old 2D Learn mode compares top candidate moves and gives heuristic explanations; it is not the same as the new concept curriculum.
- The old `/api/training` adaptive session routes and `frontend/src/components/AdaptiveTrainingSession.tsx` are a separate implementation generation.
- Player DNA SRS and the newer `skill_practice_evidence` readiness estimator are different systems.
- Player profile skill ratings and Player DNA traits are adjacent player-intelligence models, not the same as the new Learn level-promotion algorithm.

### Not demonstrated by the current evidence

- A controlled study proving that Learn improves chess strength over time.
- Long-term retention across weeks/months.
- Reliable transfer improvement across a large real-game dataset.
- Live Gemini answer quality under a comprehensive benchmark.
- Mastery threshold calibration for different player populations.
- Generation latency and reliability under concurrent multi-user load.

---

## 16. Limitations, risks and recommended next improvements

1. **Validate the full learning effect.** Run a beginner study measuring first-attempt recognition, independent solve rate, delayed recall and real-game transfer. Immediate lesson quiz success alone is not mastery.
2. **Broaden position coverage.** Add reviewed seeds and validated generators for pins, mating patterns, safety and development, particularly for long plans and diverse structures.
3. **Calibrate readiness statistically.** Validate target rates and confidence bounds against observed outcomes. Current values are engineering/research settings.
4. **Improve opportunity attribution.** Make sure real-game opportunities are detected reliably and linked to the correct player side, game and skill.
5. **Make review scheduling actionable.** Turn `review_due` into a genuine next-review queue or reminder, while keeping the player in control.
6. **Measure generator performance.** Track generation latency, candidate rejection reason, timeout rate and success rate by skill and level.
7. **Benchmark engine quality.** Verify that skill-conditioned opponent replies remain sufficiently strong and do not distort normal play.
8. **Clarify unsupported concepts.** Surface a clear “not yet supported” explanation rather than implying all weakness labels have a validated adaptive curriculum.
9. **Separate legacy and current routes.** Document which frontend and API are authoritative; avoid accidental use of old `/api/training` endpoints in new UI work.
10. **Improve evidence transparency.** Show why a weakness was selected and what evidence contributed to its priority, with explicit confidence/coverage limitations.
11. **Audit privacy and identity.** Ensure all player-scoped routes consistently enforce the user context and avoid fallback identities in production.
12. **Add end-to-end regression for the full chain.** Test game analysis → weakness detection → Improve start → lesson/practice → full-game proof → transfer evidence → updated readiness.

---

## 17. Mentor-ready explanation and questions to discuss

### A concise way to explain the feature

“Learn is Aura's concept-teaching module. A player chooses one of five chess skills. Aura first demonstrates the concept on a legal chess position and explains what changes on the board. It checks understanding, then gives fresh positions that progress from immediate recognition to multi-move planning. At the final level, the player plays a complete game against an engine whose sound move selection is biased toward testing that skill. Improve is the personalised version: it analyses the player's mistakes and skill evidence, ranks the most important weakness, explains how to correct it, and sends the player through targeted training. Both paths use Stockfish and deterministic chess rules to validate moves; Gemini helps explain and answer questions but does not decide whether a move is correct or whether mastery has been achieved.”

### Example: teaching a knight fork

1. **Identify the need:** Improve detects repeated missed fork opportunities, or the player chooses Knight Forks in Learn.
2. **Explain:** Aura says a fork is one piece—usually a knight—attacking two valuable targets at once. It teaches the learner to find the landing square and check whether the knight can safely occupy it.
3. **Demonstrate:** Aura shows a verified legal move on the 3D board, highlights the knight's destination and both targets, and explains why the opponent cannot save both.
4. **Check understanding:** The player answers what makes the position a fork.
5. **Recognise:** Aura gives a fresh position and asks the player to find the fork.
6. **Calculate:** A richer position requires the player to prepare the fork and calculate the opponent's reply.
7. **Apply:** The motif is hidden in a more realistic position; the player must keep the opportunity alive.
8. **Prove:** The player plays a full game. Aura records whether a real fork opportunity occurred and whether the player recognised it without help.
9. **Update evidence:** Only verified opportunities contribute to the skill evidence; no opportunity means no artificial failure.

### Questions worth asking the mentor

- Are the five initial skills the correct first curriculum scope?
- Should each skill have expert-reviewed position templates in addition to engine-discovered positions?
- Are the mastery targets (80–88%) and confidence requirements appropriate, or should they be calibrated through a user study?
- What evidence is sufficient to claim transfer: one full game, multiple games, or delayed performance across several sessions?
- Should review scheduling be a first-class Learn feature rather than a “review due” indicator?
- How should the system explain confidence and uncertainty to a beginner without overwhelming them?
- Which unsupported weaknesses should be prioritised for the next curriculum expansion?

---

## 18. Source files inspected

The following source and documentation files were read from `coach_brain` while preparing this report. The list intentionally distinguishes the current 3D UI from older frontend generations.

### Current 3D frontend

- `chess-frontend/src/App.tsx`
- `chess-frontend/src/components/learn/LearnPage.tsx`
- `chess-frontend/src/components/learn/LearnStudio.tsx`
- `chess-frontend/src/components/improve/ImprovePage.tsx`
- `chess-frontend/src/components/improve/GuidedCoach.tsx`
- `chess-frontend/src/services/learn-api.ts`
- `chess-frontend/src/services/improve-api.ts`

### Backend API and learning logic

- `backend/api/main.py`
- `backend/api/learn_endpoints.py`
- `backend/api/improve_endpoints.py`
- `backend/api/training_endpoints.py`
- `backend/api/schemas.py`
- `backend/training/learn_service.py`
- `backend/training/learn_lessons.py`
- `backend/training/learn_curriculum.py`
- `backend/training/skill_positions.py`
- `backend/training/skill_mastery.py`
- `backend/training/improve_service.py`
- `backend/training/improve_coaching.py`
- `backend/training/weakness_repository.py`
- `backend/training/session_service.py`
- `backend/training/adaptive_engine.py`
- `backend/training/queue_manager.py`
- `backend/skills/__init__.py`
- `backend/skills/service.py`
- `backend/skills/mapper.py`
- `backend/skills/state.py`
- `backend/skills/taxonomy.py`
- `backend/coaching/intervention_service.py`
- `backend/coaching/demonstration_models.py`
- `backend/analysis/training_coach.py`
- `backend/services/player_profile.py`
- `backend/services/player_dna.py`
- `backend/database.py`

### Legacy UI inspected for comparison

- `frontend/src/App.tsx`
- `frontend/src/components/ImprovePage.tsx`
- `frontend/src/components/AdaptiveTrainingSession.tsx`
- `frontend/src/components/PlayerDashboard.tsx`
- `frontend/src/components/GameReviewPanel.tsx`
- `frontend/src/types.ts`

### Project documentation and reference

- `.agents/AGENTS.md`
- `PROJECT_DOCS.md`
- `docs/mentor/ADAPTIVE_LEARN_MASTERY.md`
- `README.md`
- `frontend/package.json`

---

## Documentation maintenance decision

`.agents/AGENTS.md` asks for project documentation to be maintained after analysis. However, the existing `PROJECT_DOCS.md` already contains detailed Improve v2/v3, adaptive Learn, shared mastery, Learn Studio and testing/evaluation sections. Its analysis and implementation history is therefore not clearly missing. In accordance with the user's explicit instruction, **`PROJECT_DOCS.md` was left unchanged**. This report is the new consolidated, feature-focused document.
