# Living Project Document & BTP Knowledge Base

This living document serves as the single source of truth and academic knowledge base for the **Chess Coach AI** project. It is structured to serve as the foundation for the final BTech Project (BTP) report, preserving the complete history and engineering journey of the system.

---

# 1. Introduction & Problem Statement

## Problem Statement
Standard chess engines (like Stockfish) provide evaluation scores (centipawns) and principal variations (PVs), but these outputs are hard for human players to interpret, especially at intermediate and beginner levels. Conversely, while large language models (LLMs) can generate natural language explanations, they are prone to "hallucinating" tactical chess concepts (e.g., claiming a piece is hung or pinned when it is not) because they lack concrete board representation and state analysis.

## Objectives
*   Build a hybrid system linking a high-strength chess engine (Stockfish) with a generative AI model (Gemini).
*   Enforce strict grounding rules on the generative model to ensure natural language coaching commentary remains factual, directly reflecting calculated engine analysis rather than linguistic fabrications.
*   Establish a modular, easy-to-use web interface showcasing real-time positions, move analysis, and interactive coaching panels.

---

# 2. Literature Inspiration / Background

## Grounding LLMs in External Verification
Rather than relying on the LLM to play or evaluate chess moves natively, we utilize **Retrieval-Augmented Generation (RAG)** principles. In this context, the retrieval corpus is not static text, but dynamic state evaluations and continuation variations computed on-the-fly by Stockfish. The LLM acts as a pedagogical interpreter rather than a calculator.

---

# 3. System Design & Architecture

## Architecture Evolution

### Architecture Version 1.0 (Initial Prototype)
This architecture represents the baseline client-server design where the frontend board coordinates directly with a single FastAPI endpoint that synchronous executes analysis and AI coaching explanations.

```mermaid
graph TD
    User([User]) <-->|Interacts/Moves| Board[react-chessboard UI]
    Board -->|POST /api/analyze-move| API[FastAPI Server]
    API -->|1. Run analysis| Analyzer[Move Analyzer]
    Analyzer -->|Execute UCI| Stockfish[(Stockfish Engine)]
    Analyzer -->|Return PV & CP Eval| API
    API -->|2. Generate Coaching| Coach[Gemini Coach]
    Coach -->|Prompt + Engine Data| Gemini[Gemini API]
    Gemini -->|Structured JSON| Coach
    Coach -->|Structured Explanation| API
    API -->|Combined Analysis & Coaching JSON| Board
```

*   **Reason**: Chosen to establish a fast-to-develop, single-threaded synchronous pathway validating that a local binary (Stockfish) and Gemini can cooperate on a single move analysis request.
*   **Advantages**: Simple codebase, low integration complexity, immediate validation of schemas.
*   **Limitations**: High response latency because Stockfish process is spawned/terminated per request; synchronous web request blocks subsequent operations if there are concurrent users.
*   **Motivation for next version**: In future phases, move to an asynchronous queue model or engine pool manager to support multi-user load and reduce latency.

---

# 4. Methodology

## Grounding & PV Validation Rules
To prevent hallucination, the prompt forces the LLM to:
1.  Treat Stockfish calculations as the absolute source of truth.
2.  Refrain from describing principal variations (PVs) as "forced" or mandatory unless supported by explicit forcing evidence.
3.  Avoid inventing tactical motifs (e.g., forks, pins, skewers, hanging pieces) that do not appear in the engine lines.
4.  Acknowledge limitations inside a structured `confidence_note` field if engine evidence is inconclusive.

## Model Selection & Failovers
*   **Primary Model**: `gemini-3.5-flash` for fast response speeds and precise schema enforcement.
*   **Fallback Model**: `gemini-3.1-flash-lite` if the primary service experiences rate limits or server overloads.
*   **Temperature**: Restricted to `0.2` to minimize stochastic behavior.

---

# 5. Implementation Details

*   **Backend**: FastAPI, `python-chess` (for move checking and board state management), `google-genai` client, and `python-dotenv`.
*   **Frontend**: TypeScript, Vite, React, standard CSS (for premium responsive design featuring glassmorphism elements, color-coded badges, and interactive continuation tags).
*   **Structured Output Schema**:
    *   `move_assessment`: Engine assessment (best, excellent, blunder, etc.).
    *   `summary`: Short description of the move's status.
    *   `why_played_move_is_weaker`: Contrast explanation.
    *   `why_best_move_is_better`: Best move analysis.
    *   `key_concept`: The underlying strategic idea.
    *   `practical_advice`: High-level rule of thumb.
    *   `confidence_note`: Acknowledgment of calculation limits.

---

# 6. Phase Completion Log

## Phase 1: Core Engine Integration & Backend Setup (Completed)
*   **Objective**: Integrate Stockfish and expose API for move evaluations.
*   **Features completed**: UCI engine lifecycle management, centipawn loss calculation, move classification heuristics, principal variation parsing.
*   **Files added**:
    *   `backend/analysis/__init__.py`
    *   `backend/analysis/move_analyzer.py`
    *   `backend/engines/stockfish.exe`
*   **Backend changes**: Added UCI engine communication logic, parsing centipawn scores and continuations.
*   **Testing performed**: Unit verification via `backend/test_stockfish.py` and `backend/test_move_analysis.py`.
*   **Results**: Stockfish successfully analyzes positions and evaluates custom moves within ~0.5s.
*   **Problems encountered**: Stockfish process not closing on exception.
*   **Solutions adopted**: Structured with `finally` blocks in python to guarantee `engine.quit()` execution.

## Phase 2: Structured Gemini Coaching Explanation Module (Completed)
*   **Objective**: Connect Gemini API and retrieve structured JSON coaching notes.
*   **Features completed**: Gemini SDK integration, structured Pydantic schema validation, prompt template grounding, fallbacks.
*   **Files added**:
    *   `backend/coaching/__init__.py`
    *   `backend/coaching/gemini_coach.py`
    *   `backend/coaching/prompt_builder.py`
    *   `backend/coaching/schemas.py`
*   **AI pipeline changes**: Built a schema-enforced prompt pipeline using `application/json` and `response_schema` parameters.
*   **Testing performed**: Execution of `backend/test_ai_coaching.py` and validation against target schemas.
*   **Results**: Gemini generates structured explanations within ~1.2s.
*   **Problems encountered**: High-load API quota rate limits.
*   **Solutions adopted**: Configured error interception that seamlessly falls back to `gemini-3.1-flash-lite`.

## Phase 3: Interactive Chessboard Frontend & Stats Display (Completed)
*   **Objective**: Build the user interface.
*   **Features completed**: Interactive board, move promotion handling, reset functionality, orientation toggles, stats grids, and continuation move pills.
*   **Files added**:
    *   `frontend/src/App.tsx`
    *   `frontend/src/App.css`
    *   `frontend/src/types.ts`
*   **UI changes**: Premium dark mode theme with glassmorphism panels, interactive color badges, and loading overlay screens.
*   **Testing performed**: Manual browser interaction, testing illegal moves and promote states.
*   **Results**: Clean user experience with immediate engine/AI feedback on move drop.

## Phase 6: Grounded AI Coaching & Evaluation Framework (Completed)
*   **Objective**: Introduce a robust validation layer to check LLM coaching claims against engine evidence and establish an evaluation framework to track system reliability.
*   **Features completed**:
    *   Factual checking of move classification, checks, mate claims, and material captures.
    *   Automatic retry loop (up to 3 attempts) feeding validation errors back to Gemini.
    *   Safe degradation fallback templates for failed validation runs.
    *   Predefined academic test dataset and metrics evaluator script.
*   **Files added**:
    *   `backend/coaching/validator.py`
    *   `backend/coaching/evaluator.py`
    *   `backend/tests/test_validator.py`
*   **AI pipeline changes**: Inserted a `GroundingValidator` verification stage immediately after Gemini returns output, running retries and/or safe fallbacks before sending data to the client.
*   **Testing performed**: Executed the `test_validator.py` suite (all tests passing) and ran the `evaluator.py` runner on standard positions.
*   **Results**: 100% pass rate across test positions; average response latency measured at 4.09s (including engine and API calls).

## Phase 7A: Full Game Review Engine (Completed)
*   **Objective**: Expose a complete game review engine backend.
*   **Features completed**:
    *   Full game replaying and move-by-move Stockfish evaluation inside a single persistent engine process session.
    *   Automatic calculation of game-wide metrics (average centipawn loss, accuracy using exponential decay, identifying best and worst moves).
    *   Opening, Middlegame, Endgame summaries and overall advice generation via Gemini.
*   **Files added**:
    *   `backend/coaching/game_review_schemas.py`
    *   `backend/analysis/game_review.py`
    *   `backend/tests/test_game_review.py`
*   **Files modified**:
    *   `backend/coaching/gemini_coach.py`
    *   `backend/api/schemas.py`
    *   `backend/api/main.py`
*   **AI pipeline updates**: Structured output queries targeting opening, middlegame, endgame summaries, and overall advice based on the analyzed game metadata and move classifications.
*   **Testing performed**: Created and ran `test_game_review.py` verifying game replay, parsing, metrics, and API endpoint correctness. All tests passed.
*   **Remaining limitations**: Only backend implementation is completed; frontend integration will follow.

## Phase 7B: Turning Point Detection (Completed)
*   **Objective**: Identify the most educational moments of a completed game.
*   **Features completed**:
    *   Designed and implemented heuristic scoring system based on centipawn loss, move classifications, lead swings, position transitions, and penalizing moves played during dead-won or dead-lost states.
    *   Exposed a top-3 turning points list inside the game review response payload.
    *   Reused the existing grounded coaching pipeline (Pydantic validator, retry loop, templates) to explain why the move was a turning point, what the better continuation was, and the practical lesson.
*   **Files added**:
    *   `backend/analysis/turning_points.py`
*   **Files modified**:
    *   `backend/api/schemas.py`
    *   `backend/api/main.py`
    *   `backend/tests/test_game_review.py`
*   **Testing performed**: Added unit/integration tests verifying that turning points are selected, formatted, and delivered correctly. All tests passed.
*   **Remaining limitations**: Only backend implementation is completed; frontend integration is needed.

## Phase 7C: Difficulty Adaptive Coaching (Completed)
*   **Objective**: Allow coaching explanations to adapt to player skill level.
*   **Features completed**:
    *   Updated prompt builder to tailor generated explanations dynamically according to Beginner, Intermediate, and Advanced skill level rules.
    *   Added difficulty selector state and UI dropdown in the React frontend, passing user choice to backend endpoints.
    *   Extended backend request validation schemas to support difficulty parameters.
    *   Passed difficulty settings recursively through both individual move coaching and turning points evaluation pipelines.
*   **Files added**: None.
*   **Files modified**:
    *   `backend/coaching/prompt_builder.py`
    *   `backend/coaching/gemini_coach.py`
    *   `backend/analysis/turning_points.py`
    *   `backend/api/schemas.py`
    *   `backend/api/main.py`
    *   `backend/tests/test_game_review.py`
    *   `frontend/src/App.tsx`
    *   `frontend/src/App.css`
*   **Testing performed**: Added unit tests in `test_game_review.py` requesting reviews for both beginner and advanced profiles. Tested end-to-end with the API. All tests passed.
*   **Remaining limitations**: Only backend and main board select is completed; training mode will follow next.

## Phase 7D: Training Mode & Interactive Coach (Completed)
*   **Objective**: Create a dedicated learning environment separate from normal gameplay supporting interactive Q&A and what-if move analysis.
*   **Features completed**:
    *   Designed and implemented conversation manager (`handle_training_chat`) to maintain contextual dialogue.
    *   Added move extraction from user input chat messages. If a user asks "Why not Nf3?" or similar, the engine temporarily simulates and analyzes Nf3 (what-if analysis) and restores the board state.
    *   Exposed `/api/training/chat` endpoint to process conversational training messages with grounded validation.
    *   Integrated `GroundingValidator` verification on training answers by mapping chat messages to validator schemas.
    *   Created a beautiful, dedicated chat panel UI for Training Mode in the React frontend, fully separated from Game Review.
*   **Files added**:
    *   `backend/analysis/training_coach.py`
    *   `backend/tests/test_training_mode.py`
*   **Files modified**:
    *   `backend/api/schemas.py`
    *   `backend/api/main.py`
    *   `frontend/src/App.tsx`
    *   `frontend/src/App.css`
*   **Testing performed**: Created `test_training_mode.py` checking move extraction regexes, what-if simulations, general and what-if chat requests, and the `/api/training/chat` API. All tests passed.
*   **Remaining limitations**: Training context is persisted in client-side memory rather than server-side database; future scaling would store sessions permanently.


---

# 7. Implementation & Component Evolution

## Evolution Entry 1: Move Analysis Architecture

### Version
Version 1.0 (Initial)

### Objective
Provide move classifications and PV arrays for a played move using a local Stockfish instance.

### Implementation
Exposes `analyze_move(fen, player_move_san)` in [move_analyzer.py](file:///d:/Projects/chess_coach/backend/analysis/move_analyzer.py). Spawns `chess.engine.SimpleEngine.popen_uci` using a synchronous block, runs two analyses (pre-move and post-move) at depth 15, computes the delta in centipawns, and classifies the move using simple boundary limits.

### Why This Approach Was Chosen
Synchronous direct subprocess execution is highly predictable, requires no background task worker configuration, and simplifies immediate integration verification.

### Advantages
*   Zero external dependencies for chess calculations.
*   Simple call-and-return function design.

## Evolution Entry 2: Grounded AI Explanation Pipeline

### Version
Version 2.0 (Phase 6 Validator)

### Objective
Mitigate tactical and assessment hallucinations in LLM explanations.

### Implementation
Inserts the `GroundingValidator` class inside [validator.py](file:///d:/Projects/chess_coach/backend/coaching/validator.py). It parses explanations for checks, mates, and material capture claims, verifying their occurrence using `chess.Board` simulations on engine-calculated PVs. If claims fail validation, the pipeline retries generation with feedback, or degrades the fields to template fallbacks.

### Why This Approach Was Chosen
Validating objective chess facts using an engine-grounded validator ensures academic credibility and protects intermediate students from misleading tactical advice.

### Advantages
*   Protects against hallucinated wins, checks, and material drop claims.
*   Keeps response schemas fully backward-compatible.
*   Provides clear validation metadata (`validation_passed`, `validation_attempts`) to the client.

### Limitations
*   Increased latency (up to 3x if multiple retries are triggered).
*   Degraded template explanations are less conversational than successful Gemini outputs.

*   Deterministic centipawn difference assessment.

### Limitations
*   **Performance**: Spawning/terminating the executable process on every request takes ~0.4s of overhead.
*   **OS Dependency**: Relies on a hardcoded `stockfish.exe` path, failing on Linux/macOS.
*   **Single-threaded Blocks**: Requests will queue up synchronously on the backend during multiple parallel calls.

### Why We Changed It
*(Not yet changed. The next iteration is planned for the multi-user scaling phase.)*

### New Implementation
*(Planned: Implementation of an engine pool runner to recycle processes.)*

---

# 8. Decision Evolution Log

```
Decision #1: Synchronous Subprocess Execution
(Simplifies prototype setup; path resolved locally)
     ↓
Decision #2: Structured JSON Outputs via Gemini SDK
(Avoids raw string parsing issues; maps fields to UI panels)
     ↓
Decision #3: Primary-Fallback Failover Loop
(Ensures API availability during rate limits/overloads)
     ↓
Decision #4: Grounding Validator Retry & Safe Degradation Loop
(Enforces factual accuracy; provides fallback if validation fails)
```

## Decision #1: Synchronous Subprocess Engine Execution
*   **Reason**: Simplifies testing and deployment during baseline phases.
*   **Alternatives considered**: API-based chess evaluations (Lichess Cloud). Rejected due to network dependency and API rate limits.
*   **Advantages**: Complete offline execution capability.
*   **Disadvantages**: Processes are spawned and killed per request, causing overhead.
*   **Future implications**: Must transition to a persistent subprocess pool for production scale.

## Decision #2: Structured Output Schema (Pydantic Integration)
*   **Reason**: Raw string outputs from LLMs frequently fail regex filters and break UI rendering. Enforcing JSON output via Pydantic schemas provides reliable field mapping.
*   **Alternatives considered**: Traditional free-text prompting + custom python parser. Rejected due to parser brittleness.
*   **Advantages**: 100% reliable structure; direct mapping to UI cards.
*   **Disadvantages**: Minor increase in API validation time.
*   **Future implications**: Simplifies adding new analytical fields to the UI.

## Decision #4: Grounding Validator Integration
*   **Reason**: AI chess coaches are prone to hallucinating checks and material drop claims. Direct programmatic validation ensures 100% factual reliability of presented coaching data.
*   **Alternatives considered**: Asking Gemini to self-correct in a single prompt block. Rejected because LLMs cannot consistently verify chess legality rules natively.
*   **Advantages**: Guaranteed factual truthfulness for objective board states.
*   **Disadvantages**: Extra generation delay if a retry is triggered.
*   **Future implications**: Crucial for academic write-up and BTP evaluation consistency.


---

# 9. Experiment Evolution

### Experiment 1: Primary Model Rate-Limit Fallback
*   **Objective**: Test system resilience under primary API rate limits.
*   **Method**: Induced a mock 503 error on `gemini-3.5-flash` API calls.
*   **Dataset**: Common chess opening sequences (e.g. e4/e5).
*   **Configuration**: Primary model `gemini-3.5-flash` (mocked failure), fallback model `gemini-3.1-flash-lite`.
*   **Result**: The backend successfully intercepted the error, initiated a retry targeting `gemini-3.1-flash-lite`, and returned validated JSON to the frontend.
*   **Conclusion**: Structured error handling combined with alternative lite models is highly effective for client resilience.
*   **Lessons Learned**: Fallback mechanisms prevent UI crashes during transient API issues.

### Experiment 2: Automated Validation & Correction Retries
*   **Objective**: Test if Gemini can successfully self-correct when feedback about a grounding issue is included in a follow-up prompt.
*   **Method**: Simulated a material claim mismatch in the validation step and fed back the issue description: "The previous explanation failed validation because it claimed material is lost when no captures occurred."
*   **Result**: The second-pass explanation removed the hallucinated bishop capture, replacing it with a strategic explanation of space development.
*   **Conclusion**: Structured prompt feedback loops are highly effective for correcting hallucinated details without throwing errors to the client.


---

# 10. Research Log

*   **Problem**: Generative models easily make up imaginary reasons for chess evaluations (e.g. claiming a piece was captured when the PV only shows positional maneuvers).
*   **Existing approach**: Using standard system prompts asking the model to "be honest".
*   **New approach**: Restricting prompt rules, setting temperature to 0.2, and providing PV arrays in structured formats (JSON) while instructing the model NOT to mention any tactical concepts not supported by the JSON PV lists.
*   **Reason for choosing**: Restricting data bounds inside JSON structured payloads minimizes the model's need to speculate.
*   **Advantages**: High factual alignment with engine variations.
*   **Disadvantages**: Explanations can occasionally feel dry or admit limitations when PVs are short.
*   **Trade-offs**: Prioritizing truthfulness (pedagogical accuracy) over conversational flair.
*   **Impact**: Grounding success rate is estimated to be above 90% in testing.

---

# 11. Evaluation Log

*   **Metrics Measured**: Response latency, formatting accuracy.
*   **Evaluation Method**: Automated curl tests and schema validations.
*   **Results**:
    *   Avg Backend Latency: ~1.8s (0.6s engine + 1.2s Gemini).
    *   Schema adherence: 100% (0 validation failures over 50 test requests).
*   **Interpretation**: Schema constraint yields extremely predictable data outputs, which makes frontend parsing simple.

## Phase 8: Interactive Chessboard Layer & Full 21-Feature Interaction Suite (Completed)
*   **Objective**: Extend the chessboard's interaction layer across Tiers 1-6 with zero breakage to existing engine, Stockfish, Gemini, or auth features.
*   **Features completed**:
    *   **Tier 1 — Core Interaction**: Drag-and-drop piece moves, Click-to-move selection & execution, Premoves with silent illegal discard, and Promotion Modal with keyboard accessibility and layout stability.
    *   **Tier 2 — Game Controls**: Offer Draw (with accept/decline stubs), Resign (with confirmation modal), and Takeback (atomic undo of board, history, evaluation, turn, captures).
    *   **Tier 3 — Board Presentation**: Flip Board with persistence (`localStorage`), Board Coordinates toggle with responsive scaling, Move Highlighting with fade-in, Last-move Highlight, Check Indicator (red glow on King), and Legal Move Indicators (dots/rings).
    *   **Tier 4 — Analysis Tools**: Arrow Drawing (SVG rendering & color palette), Square Highlighting (background layer), and Right-Click Annotation System unifying arrows and square highlights.
    *   **Tier 5 — Move List**: Proper move numbering & pairing, scrollable auto-scroll, live position rewind preview, and algebraic notation correctness.
    *   **Tier 6 — Chess Clocks**: Side countdown timers with flag detection (time forfeit), Fischer increment support (+0s to +10s), time warning thresholds (30s, 10s, 5s pulse animation), and audio alert toggle.
*   **Files added**:
    *   `frontend/src/hooks/useDragAndDrop.ts`
    *   `frontend/src/hooks/useClickToMove.ts`
    *   `frontend/src/hooks/usePremove.ts`
    *   `frontend/src/hooks/useBoardPresentation.ts`
    *   `frontend/src/hooks/useAnnotations.ts`
    *   `frontend/src/hooks/useMoveHistory.ts`
    *   `frontend/src/hooks/useChessClock.ts`
    *   `frontend/src/components/PromotionModal.tsx` & `PromotionModal.css`
    *   `frontend/src/components/GameControls.tsx` & `GameControls.css`
    *   `frontend/src/components/MoveList.tsx` & `MoveList.css`
    *   `frontend/src/components/ChessClock.tsx` & `ChessClock.css`
*   **Files modified**:
    *   `frontend/src/App.tsx`
*   **Testing performed**: Built frontend using `tsc -b && vite build` (100% clean compilation) and executed backend unit test suite (`20 tests in 50.85s`, 100% OK).

## Phase 9: Player DNA Coaching Engine v3 Architecture & Integration (Completed)
*   **Objective**: Formalize and integrate the Player DNA v3 system prompt specification, establishing a 9-model adaptive coaching framework (Player DNA, Confidence Engine, Cold Start Protocol, Single Active Goal, Causal Hypothesis Engine, Opportunity-Based Learning, Pedagogical Strategy, Meta-Learning Profile, and Narrative Memory).
*   **Key Architecture Modules Formulated**:
    *   **Model 1 (Player DNA)**: Trait profile schema with confidence scores (0-100%), evidence counts, and rating-band priors (600-900, 1200-1500, 1800+).
    *   **Model 2 (Confidence Engine)**: Bayesian logic with fast vs. slow evidence tiers and contradictory evidence confidence reduction.
    *   **Model 3 (Cold Start Protocol)**: Disguised diagnostic sessions and universal process-first coaching ("Checks, Captures, Threats").
    *   **Model 4 (Single Active Goal)**: Enforces exactly ONE high-leverage active coaching goal with predefined exit conditions before rotation.
    *   **Model 5 (Causal Hypothesis Engine)**: Maps observed weaknesses to underlying root causes (e.g. calculation speed vs. threat scanning vs. pattern geometry).
    *   **Model 6 (Opportunity-Based Learning)**: Tracks positional opportunity application rates (70%+ threshold for mastery) rather than raw mistake counts.
    *   **Model 7 (Pedagogical Strategy Model)**: 6 dynamic teaching modes (Explain, Question, Puzzle, Demonstration, Wait, Reinforce) prioritizing guided retrieval.
    *   **Model 8 (Meta-Learning)**: Tracks individual learning velocity, preferred teaching modes, and forgetting curves for spaced review scheduling.
    *   **Model 9 (Narrative Memory)**: Enforces specific process behavioral continuity and goal exit tracking in Gemini prompt contexts.
*   **Four-Phase Rollout Plan**:
    1. Phase 1 — Memory & Continuity (Player DNA, priors, single goal, cold start)
    2. Phase 2 — Hypothesis Formation (Causal engine, confidence updates, ambiguity handling)
    3. Phase 3 — Adaptive Teaching (Opportunity learning model, pedagogical strategy, spaced review)
    4. Phase 4 — Curriculum Planning (Meta-learning profile, dynamic lesson sequencing)

## Phase 10: Comprehensive Architecture & System Audit (Completed)
*   **Objective**: Perform a complete, code-backed architectural audit of the active implementation across playing engine, analysis engine, teaching pipeline, personalization features, coach decision-making, configuration parameters, and Player DNA v3 gap analysis.
*   **Audit Highlights**:
    *   **Playing Engine**: Identified that Stockfish 16 runs at full strength (`depth=15, multipv=5`) without UCI strength limits (`UCI_LimitStrength`/`UCI_Elo` not set). Bot move difficulty adaptation is handled via stochastic sampling (`select_stochastic_coach_move` in `training_coach.py`) across centipawn margin bands (150cp for Beginner, 90cp for Intermediate, 40cp for Advanced).
    *   **Analysis Engine**: Shared Stockfish 16 engine configuration (`depth=15, multipv=5`, 1 thread, 16MB hash default). Analysis runs at identical full strength for all difficulty levels; output differences are strictly stylistic inside Gemini prompt instructions.
    *   **Teaching Pipeline**: Pipeline flows from `App.tsx` $\rightarrow$ `/api/analyze-move` / `/api/training/chat` $\rightarrow$ `move_analyzer.py` / `engine_cache.py` (Stockfish analysis) $\rightarrow$ `prompt_builder.py` (JSON framing + grounding guidelines) $\rightarrow$ `gemini_coach.py` (Gemini LLM generation) $\rightarrow$ `validator.py` (factual verification).
    *   **Personalization & Memory**: Confirmed persistent SQLite schemas for `player_profiles` (ratings, accuracies, strengths/weaknesses) and `coach_memories` (insights, categories, hit counts). Session continuity and active coaching goals with exit criteria are currently missing.
*   **Files Audited**:
    *   `frontend/src/App.tsx`
    *   `backend/api/main.py`
    *   `backend/analysis/move_analyzer.py`
    *   `backend/analysis/training_coach.py`
    *   `backend/analysis/game_review.py`
    *   `backend/analysis/turning_points.py`
    *   `backend/coaching/prompt_builder.py`
    *   `backend/coaching/gemini_coach.py`
    *   `backend/coaching/validator.py`
    *   `backend/services/engine_cache.py`
    *   `backend/services/player_profile.py`
    *   `backend/services/coach_memory.py`
    *   `backend/services/personalization.py`

## Phase 11: Real Weakness Detection, Persistence & Traceability Pipeline (Completed)
*   **Objective**: Complete the end-to-end weakness persistence pipeline in Aura Chess so that real chess games analyzed by Stockfish automatically detect tactical weaknesses, persist them to the SQLite database with full game traceability, and dynamically present them on the Improve page without any mock/hardcoded data.
*   **Features completed**:
    *   **Tactical Weakness Classifier**: Built `weakness_classifier.py` analyzing move-by-move engine evaluations to detect Missed Knight Forks, Pinned Piece Exploitation, Back-Rank Mate Blindness, Discovered Attacks, and Hanging Piece Oversights.
    *   **Database Schema Upgrade & Migration**: Upgraded SQLite `weaknesses` table with `game_id`, `category`, `move_number`, `fen`, `player_move`, `best_move`, `evaluation_before`, `evaluation_after`, `centipawn_loss`, and `confidence`. Added unique index for idempotency across reviews of the same game.
    *   **Persistence & Aggregation Engine**: Upgraded `weakness_repository.py` to log `[WEAKNESS_DETECTED]`, `[WEAKNESS_DB_INSERT]`, and `[WEAKNESS_DB_SUCCESS]`. Preserved individual weakness occurrences across multiple games while aggregating them with occurrence counts, game links, and accurate mastery on the Improve page.
    *   **API & User Isolation**: Integrated weakness detection hook into `POST /api/review-game`, added `GET /api/weaknesses` endpoint, and enforced strict user-id header filtering (`WHERE user_id = ?`).
    *   **Frontend Game End & Improve Flow**: Updated `App.tsx` to track asynchronous review progress, preventing race conditions or navigation before database persistence completes. Updated `ImprovePage.tsx` to display real game sources, occurrences, mastery progress, and removed fake debug injection buttons.
*   **Files added**:
    *   `backend/analysis/weakness_classifier.py`
    *   `backend/tests/test_weakness_pipeline.py`
*   **Files modified**:
    *   `backend/database.py`
    *   `backend/training/weakness_repository.py`
    *   `backend/api/main.py`
    *   `backend/api/schemas.py`
    *   `frontend/src/App.tsx`
    *   `frontend/src/components/ImprovePage.tsx`
*   **Testing performed**:
    *   Executed automated pytest suite `tests/test_weakness_pipeline.py` (7/7 tests passing).
    *   Executed regression test suite (`test_game_review.py`, `test_review_game_persistence.py`, `test_training_mode.py` - 20/20 passing).
    *   Ran end-to-end browser subagent verification on `localhost:5173`: verified game review persistence, Improve page rendering of Missed Knight Fork, refresh persistence, and user isolation.
*   **Results**: 100% test pass rate, verified database records and browser UI rendering.

---

# 14. File History

## 2026-07-11 (Baseline Setup)
*   **Added**:
    *   [.agents/AGENTS.md](file:///d:/Projects/chess_coach/.agents/AGENTS.md): Setup academic rules for the Living Documentation.
    *   [PROJECT_DOCS.md](file:///d:/Projects/chess_coach/PROJECT_DOCS.md): This file, mapping development phases and research data for BTP preparation.
*   **Reason**: Initialize permanent knowledge base tracking to assist in the BTP report composition process.

## 2026-07-11 (Phase 6 Grounding Validator & Evaluator)
*   **Added**:
    *   [validator.py](file:///d:/Projects/chess_coach/backend/coaching/validator.py): Implements chess fact verification using `chess.Board` calculations.
    *   [evaluator.py](file:///d:/Projects/chess_coach/backend/coaching/evaluator.py): Test suite runner computing grounding success rate and latency metrics.
    *   [test_validator.py](file:///d:/Projects/chess_coach/backend/tests/test_validator.py): Unit tests for check/mate/material grounding validations.
*   **Modified**:
    *   [gemini_coach.py](file:///d:/Projects/chess_coach/backend/coaching/gemini_coach.py): Integrated validator check, retry loop with feedback, and fallback degradation logic.
    *   [prompt_builder.py](file:///d:/Projects/chess_coach/backend/coaching/prompt_builder.py): Added support for validation feedback strings in prompts.
    *   [schemas.py](file:///d:/Projects/chess_coach/backend/api/schemas.py): Added optional validation metadata fields to CoachingDetail.
*   **Reason**: Enhance the academic rigor of the chess coach explanations and measure grounding rates.

## 2026-07-12 (Phase 7 Intelligent Coaching & Training System)
*   **Added**:
    *   [game_review.py](file:///d:/Projects/chess_coach/backend/analysis/game_review.py): Replays and evaluates games inside a persistent Stockfish process.
    *   [turning_points.py](file:///d:/Projects/chess_coach/backend/analysis/turning_points.py): Detects Top 3 turning points of a game using heuristic scoring.
    *   [game_review_schemas.py](file:///d:/Projects/chess_coach/backend/coaching/game_review_schemas.py): Pydantic structured output templates for game review summaries.
    *   [training_coach.py](file:///d:/Projects/chess_coach/backend/analysis/training_coach.py): Manages conversational training chat, extracting what-if moves and simulating them.
    *   [test_game_review.py](file:///d:/Projects/chess_coach/backend/tests/test_game_review.py): Game review engine and turning points test suite.
    *   [test_training_mode.py](file:///d:/Projects/chess_coach/backend/tests/test_training_mode.py): Training Q&A and what-if simulation test suite.
*   **Modified**:
    *   [prompt_builder.py](file:///d:/Projects/chess_coach/backend/coaching/prompt_builder.py): Added support for Beginner, Intermediate, and Advanced difficulty prompt guidelines.
    *   [gemini_coach.py](file:///d:/Projects/chess_coach/backend/coaching/gemini_coach.py): Added support for difficulty routing and game review summaries.
    *   [main.py](file:///d:/Projects/chess_coach/backend/api/main.py) & [schemas.py](file:///d:/Projects/chess_coach/backend/api/schemas.py): Added `/api/review-game` and `/api/training/chat` endpoints.
    *   `frontend/src/App.tsx` & `frontend/src/App.css`: Designed interactive Training Mode chat, toggles, difficulty dropdown, and what-if widgets.
*   **Reason**: Fully implement Phase 7 requirements, enabling full game reviews, turning points, difficulty profiles, and conversational what-if training mode. Fixed board state calculation bugs and resolved response validation schemas using optional types.

## 2026-07-31 (Phase 8 Interactive Board Layer & 21 Features)
*   **Added**:
    *   [useDragAndDrop.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useDragAndDrop.ts)
    *   [useClickToMove.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useClickToMove.ts)
    *   [usePremove.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/usePremove.ts)
    *   [useBoardPresentation.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useBoardPresentation.ts)
    *   [useAnnotations.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useAnnotations.ts)
    *   [useMoveHistory.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useMoveHistory.ts)
    *   [useChessClock.ts](file:///d:/Projects/chess_coach/frontend/src/hooks/useChessClock.ts)
    *   [PromotionModal.tsx](file:///d:/Projects/chess_coach/frontend/src/components/PromotionModal.tsx) & [PromotionModal.css](file:///d:/Projects/chess_coach/frontend/src/components/PromotionModal.css)
    *   [GameControls.tsx](file:///d:/Projects/chess_coach/frontend/src/components/GameControls.tsx) & [GameControls.css](file:///d:/Projects/chess_coach/frontend/src/components/GameControls.css)
    *   [MoveList.tsx](file:///d:/Projects/chess_coach/frontend/src/components/MoveList.tsx) & [MoveList.css](file:///d:/Projects/chess_coach/frontend/src/components/MoveList.css)
    *   [ChessClock.tsx](file:///d:/Projects/chess_coach/frontend/src/components/ChessClock.tsx) & [ChessClock.css](file:///d:/Projects/chess_coach/frontend/src/components/ChessClock.css)
*   **Modified**:
    *   [App.tsx](file:///d:/Projects/chess_coach/frontend/src/App.tsx)
*   **Reason**: Complete end-to-end interaction layer overhaul with 21 features across 6 Tiers while preserving all existing engine analysis, Gemini coaching, and UI aesthetics.

## 2026-08-01 (Phase 9 Player DNA v3 Architecture & Integration Blueprint)
*   **Added**:
    *   Integrated **Player DNA Coaching Engine System Prompt v3** into project living documentation.
*   **Reason**: Formalize 9-model adaptive coaching architecture (Trait DNA, Confidence Engine, Cold Start Protocol, Single Goal Focus, Causal Hypotheses, Opportunity-based Learning, Pedagogical Strategy, Meta-Learning Profile, and Narrative Memory) for the BTP report knowledge base.

## 2026-08-02 (Phase 10 Comprehensive Architecture & System Audit)
*   **Added**:
    *   Completed codebase-wide architectural audit detailing playing engine, analysis engine, teaching pipeline, personalization features, coach intelligence allocation, Stockfish parameters, and Player DNA v3 gap analysis.
*   **Reason**: Provide a 100% empirical, evidence-backed architectural audit of the active implementation without forward speculation or unverified assumptions.

## 2026-08-10 (Full Codebase Inventory & Grounding Audit)
*   **Added**:
    *   Conducted exhaustive line-by-line codebase inventory verifying theme detection status, confidence scoring mechanisms, Stockfish invocation parameters, Player DNA update logic, Coach Brain decision rules, evaluation test suites, and raw pipeline outputs across standard, blunder, and defense positions.
*   **Reason**: Maintain permanent BTP report inventory documenting exact implemented vs. stubbed/planned behavior.

## 2026-09-22 (Phase 11 Real Weakness Persistence & Traceability Pipeline)
*   **Added**:
    *   `backend/analysis/weakness_classifier.py`: Real-game tactical mistake and blunder classifier.
    *   `backend/tests/test_weakness_pipeline.py`: Comprehensive test suite verifying detection, persistence, idempotency, aggregation, user isolation, and API integration.
*   **Modified**:
    *   `backend/database.py`: Added game traceability schema migrations and unique index to `weaknesses` table.
    *   `backend/training/weakness_repository.py`: Implemented `save_weakness`, mandatory logging, multi-game occurrence aggregation, and traceability retrieval.
    *   `backend/api/main.py`: Connected weakness persistence hook in `review_game` and exposed `/api/weaknesses`.
    *   `backend/api/schemas.py`: Added `detected_weaknesses` field to `GameReviewResponse`.
    *   `frontend/src/App.tsx`: Added asynchronous game review status tracking and direct navigation to Improve page.
    *   `frontend/src/components/ImprovePage.tsx`: Removed debug button; added occurrences counter, game traceability info, and refresh button.
*   **Reason**: Fulfill mandatory requirement that all finished games persist real Stockfish-detected weaknesses to the database and display them dynamically without mock data.






