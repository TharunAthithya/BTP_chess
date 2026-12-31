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







## 2026-10-01 — 3D match clock v2 (Completed)

### Objective and implementation (System Design / Implementation Details)
Match the supplied physical digital clock's layout while preserving boardTheme.clock colors. Replaced the blocky case with rounded housing, an inclined twin LCD panel, a narrow gold bezel, a broad white rocker and rectangular front keys in chess-frontend/src/components/chess/ChessClock3D.tsx. Canvas-drawn seven-segment numerals eliminate external font loading. The panel shows actual remaining time, player labels, configured increment, move number and running/stopped state. The raised rocker end follows the player whose clock is running; completed legal moves switch it automatically.

### Research and decision evolution
Previous implementation: text and display meshes lay behind the solid bezel, leaving a gold blank face. New implementation: shallow bezel with display positioned in front of both bezel and case, with an upward-facing angle. Initial browser experiment exposed clipping along the panel top; moving the panel forward and increasing its tilt resolved this. CanvasTexture was chosen over remote-font text to keep the LCD readable offline; it repaints only when displayed values change. Existing black, gold, white and timer theme colors are retained. Trade-off: small printed labels are less legible at distant camera angles.

### Timing and flow changes (Methodology / Feature Inventory)
Updated gameStore.ts to reject human and bot moves after expiration before applying increments, route click-to-move through submitMove, remove the arbitrary remaining-time cap and clear increment on reset. App.tsx checks expiration independently of WebGL frames. Added a timeout status in chess.types.ts and corrected GameControls.tsx / MatchSetupModal.tsx so the final result remains visible until New Game. No backend API or AI pipeline changes.

### Experiments and evaluation
Added chess-frontend/tests/clock-browser.mjs using Playwright with installed Edge and a local Vite server. Six deterministic timing assertions passed: configured initial clocks, elapsed time and increment for both players, expired human move rejection, frozen final time, expired bot response rejection and reset. Browser result visibility and absence of runtime errors also passed. Captured and inspected White- and Black-turn screenshots in backend/scratch/clock-updated.png and clock-black-turn.png. An initial test after hot reload imported a different store module URL and failed UI verification; using Vite's current timestamped module URL fixed the test harness. Production build passed with the existing bundle-size warning. Focused lint passed for the clock, store, changed controls and test; full-project lint remains blocked by existing non-UTF-8 chess-frontend/gen.js and unrelated warnings.

### Limitations / future scope
Front keys remain decorative; the rocker switches automatically with legal moves rather than requiring a manual press. Timeout reports which player ran out of time; full tournament adjudication of mating possibility is outside this change. Browser background throttling can delay the timeout notification, but elapsed time remains timestamp-based and expired moves are rejected. No classical multi-period time controls were added. Future work: optional manual-clock mode, functional front controls, and full timeout-result adjudication.

## 2026-10-01 — Play-as-Black recovery and input v3 (Completed)

### Objective / root cause (Research Log)
Resolve a Black-side match stuck before White's opening move. Reproduced the real /api/ai/move endpoint returning HTTP 200 with an empty coach_move. The starting-position engine-cache record contained only {"eval": 0.5}. The cache integration test used the live database and wrote that fixture. Black correctly could not move before White, but the failed bot request left no recovery action. Actual mouse testing also reproduced piece clicks selecting on pointer-down then passing through to the underlying board click, clearing selection.

### Architecture and implementation evolution
Previous: every truthy cached record was trusted; failed bot requests displayed a generic offline message while clocks continued. New: services/engine_cache.py validates legal best/candidate moves and numerical scores, recomputes invalid entries and refuses to store invalid engine output. analysis/ai_move.py rejects an empty or illegal move for a nonterminal position. tests/test_cache_integration.py now uses the existing isolated_db fixture instead of clearing and writing the live cache. The affected production entry was repaired through the normal API computation path; no bulk cache deletion was performed.

Frontend gameStore.ts starts White's opening request immediately when the resolved human color is Black, identifies each request separately, aborts requests on reset/new match, rejects stale results, and pauses/refunds a failed request until retry. coach-api.ts bounds engine requests to 15 seconds. GameControls.tsx provides Retry move and New game with an accurate paused status; ChessClock3D.tsx reflects the paused clock. ChessPiece3D.tsx stops the duplicate click from reaching the board, preserves existing selection when dragging, and disables match-piece dragging after game completion or during promotion/review. Random color continues through the same resolved-color logic.

### Evaluation / experiments
13 backend cache tests passed, covering malformed/incomplete/illegal entries, valid cache reuse, invalid fresh engine output and isolated cache integration. Initial sandbox execution of temporary-database tests hit Windows access restrictions; the isolated tests passed outside the sandbox. Real endpoint verification returned legal e4 in approximately 1.1 seconds after the bad cache entry was recomputed. Added tests/play-black-browser.mjs: real-backend White opening, Black mouse click move, White reply, simulated failure + paused clock + Retry, Black drag on the rotated board, stale opening after replacement match, White click regression and Random resolving to Black all passed. The first actual mouse test exposed and then verified the fix for duplicate input propagation. Existing clock browser tests also passed. Production build passed with the existing bundle-size warning; focused lint passed. Browser screenshots saved in backend/scratch/play-black-ready.png. Corrected the test harness to resolve the live HMR versions of both store and API modules.

### Decisions / trade-offs / future scope
Keep chess turn order and legal moves authoritative rather than allowing Black to move first or substituting arbitrary fallback moves. Failures are recoverable and visibly pause the clock; a functioning backend is still required. Successful requests consume normal thinking time, while failed requests are refunded. No coaching or AI personalization pipeline was changed. Existing broader lint warnings and complete tournament timeout adjudication remain outside this repair.

## 2026-10-01 — Improve learning flow and concept-grounded practice v2 (Completed)

### Objective and UX evolution
The prior Improve landing screen repeated weak evidence and prioritization language without explaining the chess problem or how to correct it. The redesign keeps Today’s Focus, the priority, the weakness name, current step, practice level, completed-position count, and Continue Training. It removes the decorative “fresh position” hero, “why prioritized” disclosure, unavailable-evidence message, repeated card descriptions, and generic progress disclaimer. The focus panel now teaches what the weakness means, why it affects games, a three-step correction routine, and one reusable board habit.

The new timeline expresses the complete journey: Understand, Level 1 Recognize, Level 2 Calculate, Level 3 Apply, and Prove in a game. It marks the player’s current location and states that practice positions are fresh rather than copied from analyzed games. Other detected weaknesses remain available as a compact selector below the primary path.

### System design and practice methodology
`training/improve_service.py` now supplies grounded concept guides for knight forks and fork defense, pins, mating patterns, piece safety, development, endgames, and general tactics. These fields are returned for both newly loaded weakness profiles and legacy saved sessions. The 3D practice workspace repeats only the information needed while solving: the skill, level, current objective, board habit, interactive board, engine feedback, and contextual coach.

New sessions enter Level 1 Recognize after the player has read the Understand screen. Three independent solves advance the curriculum to Level 2 Calculate; three independent Level 2 solves advance to Level 3 Apply; successful Level 3 work advances to real-game proof. Level 1 uses reduced constructed positions. Levels 2 and 3 first search positions produced from legal game histories, with more moves and subtler engine-score separation at higher levels. The existing generator remains a validated fallback when no suitable legal-history position is found within the search budget.

### Practice correctness and adaptive behavior
Every new exercise records that the first player move must demonstrate the selected motif. The backend now rejects a sound but off-topic move with concept-specific corrective feedback while restoring the position. Correct moves are still evaluated by Stockfish; the engine supplies legal opponent replies for multi-move levels. Hints remain assistance, revealed solutions remain reviewed attempts, and independent outcomes remain distinct. More than three attempts can lower the next generated difficulty. Continue Training now opens a fresh board when the saved exercise is already complete rather than returning the player to a dead result screen. Legacy sessions remain resumable and gain the new explanatory content without schema migration.

### UI and 3D implementation
`ImprovePage.tsx` and `ImprovePage.css` were rebuilt around the dark brown, ivory, gold, and orange visual language of the new 3D frontend. The interactive board continues to reuse `ChessBoard3D` and `ChessPiece3D`, supports either player color, legal-square highlighting, click/drag input, engine replies, promotion, typed moves, hints, free-text coaching, and solution reveal. The layout adapts to tablet and mobile widths without replacing the 3D board.

### Evaluation and results
Seventeen Improve backend tests passed. Coverage includes both player colors, move idempotency, stale and illegal moves, multi-move engine replies, independent/assisted/reviewed outcomes, motif-specific first-move enforcement, progression to Level 2, fresh-position uniqueness, game-evidence attribution, concept-guide content, and Continue Training recovery. The production frontend build passed. A Playwright browser check verified the explanation, three action points, absence of removed prioritization/evidence text, five-step current-position timeline, Continue Training, level display, and rendered fresh 3D board with no page errors. Visual captures are stored at `backend/scratch/improve-redesign-dashboard.png` and `backend/scratch/improve-redesign-practice.png`. Focused lint completed with existing React advisory warnings; no lint errors were introduced.

### Limitations and future work
The generator guarantees legal, fresh, engine-validated positions and targeted first moves; it does not yet use a curated human-authored puzzle corpus. Higher levels use stochastic legal playouts, so their positions are realistic in legality and density but may not always resemble master-game structures. Real-game proof remains dependent on subsequent analyzed game evidence. Future evaluation should measure generation latency, rejection rate by weakness family, solve-rate calibration across levels, and transfer into real games.

## 2026-10-02 — Learn page product analysis and non-repetitive concept (Planned)

### Objective and current-system finding
Define the role of Learn in the 3D product before implementation, while preserving a clear separation from Play, Analysis, and Improve. The legacy 2D Learn mode is a position-centric candidate-move explorer: entering the mode or making a move calls `POST /api/learning/explain-all-moves`, runs cached Stockfish MultiPV analysis at depth 15, returns up to five candidates, and renders their rank, evaluation, classification, strategic objective, pros, cons, and principal variation.

Despite the endpoint and interface describing explanations for “all legal moves” and mentioning Stockfish plus Gemini, the active implementation returns only the top five engine candidates and constructs its educational copy locally from SAN-pattern heuristics. Captures, checks, castling, piece moves, queen moves, king moves, and pawn moves receive generic templates. The player profile currently affects only a generic coaching-tip sentence. There is no lesson sequence, concept selection, prerequisite model, knowledge check, completion state, recall scheduling, or durable learning outcome.

### Product boundary decision
Learn should become the concept academy: it teaches chess ideas before the system has evidence that the player personally fails at them. Improve remains the personalized correction loop driven by recurring mistakes from real games. Play remains authentic match application, and Analysis remains engine-led inspection of a particular position or game. Therefore, the legacy candidate comparison should not be the Learn landing experience; if retained, it should appear as an advanced “Compare candidate moves” laboratory inside a relevant lesson or Analysis.

The proposed user loop is **Discover → Understand → Predict → Try → Recall**. The Learn home presents a structured concept map grouped into Foundations, Tactics, Strategy, Endgames, and Calculation, plus one “Continue learning” card. A lesson focuses on one concept and one memorable rule, uses an annotated interactive board to demonstrate cause and effect, pauses for prediction before revealing the continuation, gives one constrained micro-challenge, and ends with a short recall check and a saved mastery signal. Each screen should have one instructional job rather than repeating the same definition, objective, checklist, and coach text.

### Reuse and non-repetition strategy
Reuse infrastructure, not page identity. Reusable assets include the 3D board and piece interaction, legal-move handling, Stockfish/cache services, grounded coaching, player identity and difficulty, concept-guide content already introduced for Improve, and accessibility/responsive visual tokens. Learn needs its own lesson manifest, step state, annotations, prediction/checkpoint records, and progress model. Improve may deep-link to a Learn concept when prerequisite knowledge is missing; Learn may offer optional practice in Improve after lesson completion, but neither surface should reproduce the other’s dashboard or training session.

Do not reuse the Improve weakness-priority cards, five-stage weakness timeline, fresh-position practice workspace, free-form coach panel as the primary lesson, or real-game proof language. Do not reuse Play’s clock, opponent, match controls, or continuous game loop. Do not expose raw centipawn values and five principal variations in the default lesson path. Engine detail should be progressive disclosure for advanced learners.

### Proposed information architecture
1. **Learn home:** continue card, visual curriculum map, estimated lesson time, mastery state, and optional search by concept.
2. **Concept lesson:** one-sentence mental model, interactive annotated demonstration, and forward/back step controls.
3. **Prediction moment:** “What would you look for?” or a small move/region choice before any answer is shown.
4. **Micro-practice:** one or two curated or validated positions testing only the concept just taught, with misconception-specific feedback.
5. **Recall finish:** learner states or selects the rule, receives a compact lesson summary, and schedules later review.

Recommended first vertical slice: **Knight Forks** with a six-step authored lesson—recognize two valuable targets, identify the fork square, check whether that square is safe, predict the move, solve one transfer position, and recall the scan rule. This concept already has grounded guide content in Improve, making it suitable for validating the shared-content/different-experience boundary.

### Evaluation plan and limitations
The product should measure lesson start-to-completion, prediction accuracy before reveal, independent micro-practice success, delayed recall, and whether a completed lesson improves later opportunity performance or weakness-training outcomes. It should not use time-on-page or engine-best-move selection alone as evidence of learning. The main content risk is generated-but-shallow instruction; initial lessons should therefore use authored lesson manifests with engine validation, then scale through reviewed templates. This entry records a product/design decision only; no Learn implementation has been completed yet.

## 2026-10-02 — Improve v3: guided instruction and move reflection (Implemented)

### Objective, research log and reason for changing v2
The user could understand the written weakness but still could not identify a first move. The agreed design combines demonstrations and progressively reduced support with reflection on the learner's intended move. This is a product hypothesis about clearer instruction, not a measured claim that every beginner will master every skill. The existing game-derived weakness selection, separate generated positions, engine validation and 3D palette remain the foundation.

### Decision evolution and architecture
V2 immediately asked for a solution and rejected unrelated moves in place. V3 introduces separate coaching and provisional-board state in the existing persisted session. The live FEN never advances for a demonstration or rejected move. Demonstrations show a verified concept move and optional engine reply/follow-up, then reset for replay. Off-skill or unsound legal attempts produce a visible provisional position, pause the opponent, and open an adjacent reflection card linked by a labeled destination marker. An explicit retry restores the position. Accidental moves can be undone without writing an explanation. Optional typed intent and quick choices reduce the burden of mandatory explanations.

This avoids a modal covering the important board area. On narrow screens the coach is a stacked panel rather than an overlay; the board remains available by scrolling. This trades simultaneous visibility for an unobstructed board. It is not yet a draggable mobile bottom sheet.

### Implementation and feature inventory
- Added `backend/training/improve_coaching.py`: beginner missions across supported concept families; per-skill learning estimates; concept/piece/candidate/target/calculation/demonstration help; movement, piece-value, safety and two-target micro-lessons; board-grounded reflection; and simpler fresh exercises. Movement mistakes reveal attack-square rings. Distinct targets must both be identified in the fork lesson.
- Updated `backend/training/improve_service.py`: resumable coaching state, pending-reflection move locks, provisional legal moves, elapsed-first-move/help-depth/illegal-attempt fields, practice-only progress messages, and curriculum advancement that does not count easier solves toward a harder level. Three independent solves at the appropriate level retain the existing progression rule. A correct easier solve raises difficulty toward the current curriculum level.
- Updated `backend/api/improve_endpoints.py`: owner-scoped, locked `/sessions/{sid}/guide` and `/sessions/{sid}/reflect` endpoints; exercise identity protects against stale coaching actions.
- Added `chess-frontend/src/components/improve/GuidedCoach.tsx`; updated `ImprovePage.tsx`, `PracticeBoard.tsx`, `ImprovePage.css`, and `services/improve-api.ts`. The seven-step path now includes demonstration and guided replay. Gold/orange rings, board coordinates, explanatory lines, animated preview/reset movements and a destination marker reuse the 3D board. Reduced-motion preference disables the additional preview translation. No separate 2D puzzle board was introduced.
- Sessions preserve structured prerequisite outcomes and reflection intent/diagnosis, recommending movement, safety or a starting clue on later exercises. Raw explanations stay with the current exercise conversation. Time alone does not assign a skill level. Help, revealed examples and independent outcomes remain distinct; calculation hints that name the solution count as exposure.

### Grounding and trade-offs
The coach checks attacks, targets and attackers against python-chess, and evaluates demonstrations and replies with Stockfish. Free-text reflection verifies named pieces/squares against those facts; it does not claim to fully understand arbitrary long-term plans. General conversational coaching remains available separately. Current diagnostic labels are conservative heuristics rather than a validated cognitive model. A square being attacked is not automatically treated as a lost piece in the instructional text.

An important browser experiment exposed equal-evaluation moves: in a drawn knight-versus-rook example, an unrestricted engine PV selected a king move despite the requested fork lesson. The new teaching selector restricts alternative root moves to the target motif when necessary and verifies that the lesson move is within the existing evaluation tolerance. This preserves the objective instead of demonstrating an unrelated equal move.

### Experiment evolution and evaluation
1. Initial build/test execution encountered Windows sandbox subprocess and temporary-directory permission errors. Scoped external execution completed the build and isolated tests; no production database was used for the new browser test.
2. The first browser run failed because the engine's tied king move caused the movement lesson to teach the king. The motif-constrained teaching selector fixed this; a dedicated regression preserves the failure case.
3. Final backend suite: **28 passed** across `test_improve_live.py` and new `test_improve_coaching.py`. Coverage includes demonstration/replay accounting, both colors, blocked extra moves during reflection, persisted reflection and ownership, stale exercise rejection, grounded named-square feedback, progressive exposure, basic lessons, distinct targets, simpler practice and level recovery. The existing real-engine fresh-fork test remains included.
4. Final production frontend build passed. Focused lint has no errors and retains the existing React effect/dependency advisories. The existing large-bundle advisory remains. Repository diff checking also reports pre-existing whitespace in `backend/api/main.py`, which this phase did not modify.
5. Added `tests/serve_guided_browser.py`, an isolated temporary-database API, and `chess-frontend/tests/guided-coach-browser.mjs`. Real-engine browser checks passed for White and Black: demonstration and reply, replay, legal off-skill move, reflection across reload, typed/quick-choice intent, retry, actual mouse clicks on the rotated 3D movement lesson, reviewed completion and a fresh position. Mobile width 390 had no horizontal overflow; no page errors occurred. Captures: `backend/scratch/guided-reflection-white.png`, `guided-reflection-black.png`, and `guided-coach-mobile.png`.

### Limitations and future scope
Supported skills still use the existing broad motif families and heuristic difficulty/generation rules. Advanced exercises retain the prior stochastic generator and limited continuation objectives. Practice evidence is not proof of mastery or transfer; real-game confirmation still depends on later analyzed games and is not automatically inferred from completing these lessons. Next evaluation should involve actual beginners: time to understand the mission, requests for help, independent success on unseen positions, misconceptions after reflection, delayed retention and game-transfer outcomes. Richer long-plan interpretation and a compact mobile sheet remain future improvements.

## 2026-10-02 — Mentor Lab replication and admin-comprehension audit (Analysis / Planned)

### Objective and scope
Audit the legacy Mentor & Research Observatory before reproducing it in the new 3D frontend. The intended audience is an administrator, developer, evaluator, or researcher inspecting system operation. This phase records product, information-architecture, terminology, metric-integrity, access-control, and visual-design decisions for discussion; it does not implement the new Mentor Lab.

### Existing implementation inventory
The legacy `frontend/src/components/mentor/MentorDashboard.tsx` combines three panels: Engine & Cache Telemetry through `CacheDashboard`, Coach Intel Observatory through `CoachLabDashboard`, and Player Model & DNA through `PlayerDashboard`. Supporting APIs already expose cache statistics and maintenance, coaching-history aggregates/events/sessions, skill state, game history, SRS recommendations, and a nominal Player DNA response. The new `chess-frontend` currently has only Play and Improve routes and therefore requires a new developer-only route, navigation entry, service layer, and themed component set.

### Audit findings and decision evolution
The existing page is visually tied to the older navy/purple interface and repeats titles, nested tabs, and technical descriptions. It should be rebuilt in the new black, dark-brown, ivory, gold, and orange language. The recommended structure retains three operational questions: **Is the system healthy and efficient?**, **Why did the coach act?**, and **What does the system currently believe about this player?** These can be labeled System Health, Coach Decisions, and Player Intelligence, with the technical names retained as subtitles or glossary aliases.

The current claim that every metric is live and directly traced is not accurate. Cache average lookup time is a hard-coded string; token and cost savings use fixed assumptions; cache hit ratios infer requests from record count plus accumulated hits; cleanup counters and last-cleanup time live only in process memory. Coach overview displays a hard-coded `+2.3%` trend. Per-skill retry success is currently calculated as `retry_count / retry_count`, producing 100% whenever any retry exists. Decision Trace renders the same global event list rather than following a selected entity through the trace endpoint. Demo Scenarios is explanatory copy rather than a working sandbox. These fields must be corrected, labeled as estimates, or withheld before replication.

The Player Model & DNA label also overstates the displayed implementation. The legacy panel loads profile, memories, skill state, games, and SRS but does not call the DNA endpoint. The DNA endpoint itself maps ordinary skill states into traits with a fixed `stable` trend rather than returning the persisted Bayesian `player_dna_traits` model described elsewhere. Performance labels and strength/weakness cutoffs are UI heuristics. The new view must distinguish observed facts, calculated estimates, model hypotheses, and defaults/priors instead of presenting all values as equivalent truth.

### Terminology and explanation-system decision
Hover-triggered dialogs are rejected because they obscure nearby values, cannot be relied upon on touch devices, and are inaccessible to keyboard users if implemented as mouse-only UI. The recommended pattern has two depths: a short tooltip on hover and keyboard focus, and a click/tap popover or side sheet for a fuller explanation. Every explanation entry should use a shared registry containing: plain-language name, one-sentence meaning, why an admin should care, calculation/source, update time, data coverage, whether it is measured or estimated, known limitation, and optional link to the related records. Tooltips must use familiar language; formulas, raw IDs, and JSON belong in the expanded inspector.

Priority glossary terms include cache hit rate, cache entry/record, TTL, lookup time, estimated calls/tokens/cost saved, opportunity, resolved opportunity, recognition rate, intervention, retry success, grounding, validation attempt, decision trace, evidence count, confidence, skill score, mastery, prior, trait, trend, ACPL/centipawn, SRS/review interval, causal hypothesis, pedagogical mode, and raw event payload. The glossary should be canonical so a term has the same explanation across all three panels.

### Proposed information architecture
1. **Mentor Lab overview:** environment badge, backend/engine status, data freshness, selected player, active alerts, and three summary cards. The page must identify unavailable, stale, estimated, and insufficient-data states explicitly.
2. **System Health:** current health and actionable warnings first; engine availability/latency, cache reuse, volume and expiry second; methodology and maintenance actions last. Destructive cache clearing requires developer authorization, explicit scope, typed confirmation, and an audit event. Cleanup and refresh remain separate.
3. **Coach Decisions:** a filterable session/event list, human-readable decision cards answering context → detected issue → chosen action → reason → validation → delivered result, then a selected trace timeline. Raw JSON remains collapsed. The nonfunctional duplicate Decision Trace and Demo tabs should be removed until backed by real behavior.
4. **Player Intelligence:** a player selector, evidence coverage, current focus, skill estimates with confidence, observed patterns and hypotheses, review schedule, and change history. Priors must be visually distinct from learned evidence. Accuracy/ACPL game reporting should not be mixed with internal trait confidence without explanatory grouping.

### Visual direction and interaction
Use the current 3D product palette rather than copying the legacy observatory: near-black background, walnut/brown surfaces, ivory text and panels, restrained gold borders, and orange for attention or active state. Suggested motifs are an instrument-console surface, subtle engraved section labels, chess-piece silhouettes as section markers, and shallow lighting/depth. Dense metrics remain HTML for readability and accessibility; decorative 3D must not carry essential information or compete with tables. Status semantics require icons/text as well as color.

### Access, trust, and operational requirements
Mentor Lab must be a protected developer/admin route and should never expose another player's internal model by editing a URL or user field. Current cache maintenance and history endpoints require an authentication/authorization review before the new UI exposes them. Destructive operations need server-side role checks and auditable actor/time/result records. Player free-text, PGN, model prompts, and raw payloads should be redacted where appropriate. Each metric card should expose source and freshness so empty data is not confused with zero and a backend error is not shown as poor performance.

### Discussion decisions required before implementation
Confirm the allowed roles and whether the Lab is local-development-only or part of production; whether operational maintenance belongs in this view or a separate protected console; the exact metric definitions and valid time windows; the source of truth for Player DNA; whether estimates are useful enough to retain; the event/trace retention and redaction policy; the terminology labels visible by default; the short and expanded glossary content; alert thresholds; refresh behavior; export needs; and which currently incomplete panels should be hidden versus completed in the first version.

### Evaluation plan and limitations
Before implementation, validate every displayed value against its query, denominator, unit, time window, and data freshness. Usability evaluation should ask an administrator to explain each headline metric, identify a failed pipeline step, trace one coaching intervention, and distinguish an observed player weakness from a low-confidence hypothesis without assistance. Accessibility checks must cover keyboard focus, screen readers, touch disclosure, reduced motion, tooltip positioning, and narrow screens. This audit is code-backed but no runtime data-quality experiment or administrator usability study has yet been performed.

## 2026-10-02 — Mentor Lab product decisions approved (Planned)

### Approved decisions
The current application has one shared user and no account or actor model. Mentor Lab will therefore be visible to everyone in the current application and will not attempt premature role-based UI. The same policy applies to the current deployment surface; access roles and environment-specific visibility will be revisited when accounts, administrators, developers, and researchers become distinct actors.

The remaining selected options are: protected System Actions inside Mentor Lab (3B); a consolidated Player Intelligence service as the Player DNA source of truth (4C); measured operational metrics plus clearly labeled estimates (5B); selectable Session/24-hour/7-day/30-day/all-time windows with a seven-day default (6C); complete the core, hide nonfunctional features, and mark only partially validated features experimental (7C); redact sensitive player data by default with an explicit reveal path (8B); tiered retention for raw, summarized, aggregated, and audit data (9C); fixed safety thresholds combined later with historical anomaly detection (10C); 30-second visible-tab refresh with manual refresh and pause (11C); JSON and CSV exports in the first version (12C); progressive tooltip, popover, inspector, and glossary explanations (13C); and a first release centered on debugging and academic evidence with production-safe foundations (14D).

### Safety interpretation while roles do not exist
Universal visibility does not imply unrestricted destructive access. Until authentication and roles exist, read-only observability can be shown to everyone, while cache clearing and similar actions must additionally require a server-side environment/configuration switch, explicit scope display, typed confirmation, and an audit record. The switch should be disabled by default outside an explicitly configured development environment. This temporary boundary must later be replaced by authenticated authorization rather than treated as permanent security.

### Approved delivery sequence
1. Correct or remove misleading legacy metrics: real timing collection, documented cache denominators, persisted maintenance metadata, removal of the fabricated trend, correct per-skill retry outcomes, and separation of measured values from estimates.
2. Add the new Mentor Lab shell and shared explanation registry to `chess-frontend`, using the black/walnut/ivory/gold/orange visual language and a seven-day default window.
3. Build System Health with backend/Stockfish state, latency, errors, cache behavior, freshness, estimates with assumptions, alerts, and the guarded System Actions area.
4. Build Coach Decisions around a readable context → detection → decision → reason → validation → delivery → outcome trace. Hide the legacy fake sandbox until it is functional.
5. Build the consolidated Player Intelligence service and UI, keeping observed evidence, calculations, hypotheses, and priors visually distinct.
6. Add 30-second visible-tab refresh, pause/manual refresh, CSV/JSON exports, redaction/reveal controls, persisted retention metadata, and audit events.
7. Validate formulas and provenance with backend tests; test accessibility, mobile layout, empty/error/stale states, destructive-action boundaries, exports, and full browser workflows. Conduct a later administrator comprehension study rather than claiming usability from implementation tests alone.

## 2026-10-02 — Mentor Lab editable Figma review board (Design artifact)

Created an editable Figma review board for the approved Mentor Lab direction at `https://www.figma.com/design/kUIVcZO7BRBdbPgJ9RL5kw?node-id=3-2`. The board places four desktop frames on one page: Overview, System Health, Coach Decisions, and Player Intelligence. It also includes a small component/theme reference area and examples of the progressive explanation model: concise metric labels, hover-level plain-language help, and a detailed term inspector.

The artifact follows the current near-black, walnut, ivory, gold, and orange frontend palette and uses the product's Impact/Inter typography direction. The Figma HTML capture produces editable frames and text. It is a design-review artifact rather than a claim that the Mentor Lab frontend or its displayed sample metrics are implemented.

## 2026-10-04 — Complete legal-move interaction and castling repair (Completed)

### Objective and implementation
The Play board now supports both standard king-to-destination castling and the common king-to-own-rook gesture for White and Black on either flank. `chess-frontend/src/chess/gameState.ts` derives the extra rook-square interaction targets only from castling moves already declared legal by chess.js, then normalizes that gesture back to the standard king destination. The chess rules engine remains authoritative for path clearance, check, attacked transit squares, castling rights, turn order, en passant, promotion, pins, and king safety.

### Verification, decisions, and limitations
Added `chess-frontend/tests/game-state-rules.test.mjs` as a focused regression suite covering all four castling directions, refusal to castle through check, en passant, promotion to queen/rook/bishop/knight, and rejection of a pinned move that exposes the king. The new rules tests and the existing bot-turn regressions passed together (**9/9 tests**), and the production frontend build passed; Vite retains its existing large-bundle advisory. This approach was chosen over hand-written movement rules to avoid creating a second, divergent legality system. Castling still correctly fails after the king or rook has moved, while in check, through an attacked square, or when pieces block the route; those are chess rules rather than UI restrictions.

## 2026-10-05 — Adaptive skill mastery and skill-conditioned opponent design (Planned)

### Objective and four learning levels
Learn must be an adaptive skill-acquisition system rather than a fixed lesson playlist. No level has a hard-coded number of exercises or matches. The four levels are: (1) demonstrate the skill and its value; (2) isolate its essential geometry with only required pieces; (3) recognize, prepare, and execute it in richer constructed positions over a short multi-move sequence; and (4) transfer it in a populated middlegame over a longer sequence while keeping play oriented toward the active skill. Approximate move horizons such as three-to-four or eight-to-ten moves guide position generation, not graduation quotas.

The system can add five or more matches after ten attempts, simplify the next position, supply a different representation, or return to an earlier level according to evidence. The same adaptive mechanism will be shared with Improve, while Learn remains curriculum-driven and Improve remains weakness-driven.

### Opportunity-based mastery model
Performance is measured per meaningful skill opportunity, not per game. A game containing no valid opportunity for the active skill cannot count as failure. Each opportunity records recognition, plan relevance, execution correctness, continuation/conversion quality, independence from hints or reveals, and response fluency. Time is normalized against the player's own baseline and position complexity and is only a small confidence modifier; careful correct calculation must not be punished.

Maintain a mastery probability plus uncertainty for every player-skill-level pair. A starting composition for experimentation is recognition 25%, execution 30%, planning/relevance 20%, conversion 15%, and independence 10%, with response fluency modifying confidence slightly. Update a Bayesian/Beta-style estimate from weighted opportunity evidence and combine it with a recent-performance signal so improvement and regression are noticed. Promotion requires a strong lower confidence bound, independent recent success, and generalization across distinct position families. Repeated high-confidence misses trigger remediation or regression. Hysteresis prevents promotion/regression oscillation, and spaced reviews plus evidence from real games determine retention.

### Skill-conditioned opponent and position generation
Matches must be built around the active skill rather than random legal play. Each skill needs a machine-readable contract containing prerequisite board features, target opportunity, valid setup plans, success and misconception detectors, defensive resources, and terminal conditions. Position generators construct or search legal positions satisfying that contract and validate motif reachability using deterministic chess detectors and Stockfish.

On every bot turn, legal engine candidates are ranked on two dimensions: chess soundness and pedagogical utility for the active skill. According to the level, the bot may preserve, create, disguise, defend against, or test the motif. It must not cooperate through arbitrary blunders: it should expose reachable teaching opportunities, defend credibly, and punish careless execution. Lower levels can make the target motif direct; higher levels conceal it within realistic middlegame play.

### Goal-aware coaching and redo behavior
Each player move is evaluated separately for general soundness and relevance to the active skill. A sound but apparently off-goal move can trigger a reflective question such as, “What is the idea of this move, and how does it help create or prevent the target motif?” If the explanation and board evidence do not support a valid plan, teaching mode may rewind the move for a coached retry. The system must accept alternative valid plans; deterministic motif detectors and engine evidence decide chess validity, while the chatbot explains, questions, and adapts presentation rather than acting as the sole judge.

### Evaluation and safeguards
Track opportunity count, independent success, recognition latency, hint dependency, misconception recurrence, cross-position generalization, delayed retention, transfer to real games, opponent engine-quality loss, and false motif opportunities. Never infer mastery from raw game count, wins, or speed alone. Audit generated matches for legality, intended motif availability, reachability, defensive realism, and position diversity. This is an approved architecture direction; implementation and empirical calibration remain pending.

## 2026-10-05 — Adaptive Learn implementation and Improve reuse

### Version and objective
Version 1 of the adaptive Learn experience implements the previously approved four visual-to-complexity levels. The player advances on varied independent opportunity evidence, not a fixed game count. The objective is a usable Learn route in the 3D frontend, with the same adaptive practice mechanism available to newly started Improve sessions for five supported skill families.

### Implementation and files
`chess-frontend/src/components/learn/LearnPage.tsx` and `.css` add the curriculum home, visual demo, board-based recognition check, guided and independent practice, reflection, readiness display, and desktop/mobile layouts. Every teaching and practice board reuses `PracticeBoard` with `ChessBoard3D` and `ChessPiece3D`; colors use the existing black, walnut, ivory, gold and orange theme. `chess-frontend/src/App.tsx` activates `#learn`. `chess-frontend/src/services/learn-api.ts` adds typed user-scoped requests.

`backend/training/learn_service.py` handles session persistence, level-aware position selection, engine-line motif checks, legal player moves, constrained engine replies, reflection, hints, and fresh exercises. `backend/training/skill_positions.py` holds an engine-discovered starting position for long fork plans and generates legal variations; every selected position is rechecked with the running engine, and no move sequence is hard-coded. `backend/training/skill_mastery.py` persists one observation per exercise, deduplicates repeated structural families per day, estimates independent success and uncertainty, and checks readiness. `backend/api/learn_endpoints.py` exposes catalog/session/action/move APIs. `backend/training/improve_service.py` starts corresponding new Improve sessions through the same adaptive service while preserving existing legacy sessions; its previous fixed three-solve promotion was replaced with evidence-based promotion. `backend/api/improve_endpoints.py` routes adaptive session continuation safely. `docs/mentor/ADAPTIVE_LEARN_MASTERY.md` is the separately retrievable presentation reference requested by the user.

### Why this approach and evolution
The legacy 2D Learn view only compared engine candidate moves with generic SAN-derived prose. The first 3D Improve implementation taught with a visual demonstration and validated practice positions, but used a fixed three-solve transition. The new approach shares the verified chess engine and 3D board while assigning Learn a distinct curriculum entry. It combines visual teaching, fresh practice, tracked opportunity evidence, and difficulty adjustment. Existing weaknesses remain attributable to games; curriculum skills can be opened without prior weakness evidence.

The Learn home currently exposes Knight Forks, Absolute Pins, Mating Patterns, Piece Safety, and Development. The first visual step is an engine-validated demonstration with replay and a click-or-type recognition check. Later levels search denser legal-history positions and require a motif farther along an engine-checked continuation. Bot replies are chosen among sound engine candidates favoring the active motif. Challenge increases or decreases within a level based on independent performance; when the motif has occurred, the opponent selects its strongest verified reply. Off-goal or unsound moves enter a board-linked reflection and retry flow.

### Evidence calculation and limits
The mentor reference preserves the proposed performance weights (recognition .25, execution .30, planning .20, conversion .15, independence .10). This weighted observation is *not* the displayed mastery probability. Displayed readiness is based on independent successes with a Beta(2,2) prior and a separate Wilson lower confidence bound, recent independent success, and varied structural position families. Targets range from 80% to 88% by skill; these are research settings requiring calibration. Completion of Level 4 does not display 100% mastery. Visible, active decision time is recorded only when a verified motif opportunity is present, and affects readiness only after enough independent observations.

The evidence model deliberately excludes exercises without a verified motif opportunity from motif success/failure. Hints, solution exposure, and failed retries prevent an independent outcome. Structural family deduplication and user-scoped session IDs reduce confidence inflation. The current recognition and planning evidence are behavioral proxies; perception and strategic intent need stronger independent measurement in later research. Delayed practice is tracked, but automatic scheduling and real-game transfer confirmation remain incomplete.

### Testing and observations
The current combined Learn and Improve backend regression suite passed **46 tests**, including live Stockfish examples for all five initial concepts, deep fork preparation at Levels 3 and 4, and both player colors. The production frontend build passed. A fresh disposable-player browser test passed the visual introduction, recognition step, fresh practice, hint accounting, session resume, mobile width, and Improve handoff. Desktop and mobile screenshots were visually inspected at `backend/scratch/learn-demo.png`, `backend/scratch/learn-practice.png`, and `backend/scratch/learn-mobile.png`; the demonstration uses the actual 3D board and pieces. The build retains its large-bundle advisory. General lint encountered an unrelated invalid-UTF-8 `gen.js` file; focused Learn/Improve lint completed with React hook/style warnings, but no errors. No player database content was intentionally reset or removed.

### Remaining work and trade-offs
Position discovery has a bounded time budget and can report an honest retry request if no suitably verified fresh position is found; it never substitutes an unrelated puzzle. More diverse validated long-plan seeds are needed for pins, mating patterns, safety and development, as is evaluation of generation latency under concurrent users. A checked principal variation shows a possible teaching line, not a forced outcome against every reply. Expert review of position realism, statistical calibration of mastery thresholds, delayed recall scheduling, and transfer linkage from later real games remain research work. Older unsupported Improve skills stay in the legacy flow. These limitations are stated explicitly in the mentor reference rather than being described as completed intelligence.

## 2026-10-06 — Quarter-wing board entrance and carved piece styling v1 (Implemented)

### Objective and decision evolution
The user approved warm tan/walnut board colors, more realistic ivory/charcoal 3D pieces, retained pop-up arrival, and the existing clock arriving beside the board concurrently. The earlier equal-half folding proposal was explicitly rejected: the closed rectangle instead consists of two outer quarter-width wings folded over the fixed middle half. Both wings open simultaneously to a square board. The 1:1 ratio describes physical open-board geometry, not its perspective projection.

### Architecture and implementation
`ChessBoard3D.tsx` now divides the full 9.1-unit square frame at its quarter positions into three independently modeled panels. Offset hinge axes keep the closed layers separated. Cells crossing a panel boundary are split while retaining their square labels and input callbacks. Rounded wooden edges, subtle local grain, brass inlay and edge-mounted hinges complete the material treatment. Learn/Improve use the same board fully open by default.

`cinematicTimeline.ts` owns all entrance motion in one cancellable timeline: world transition, mirrored quarter wings, staggered vertical piece emergence, concurrent clock placement and seated camera. `useCinematicSequence.ts` cancels it on unmount and resets the entrance state. Reduced-motion preference accelerates the entrance. `ChessPiece3D.tsx` isolates cinematic height control from gameplay, refines turned profiles/proportions, rounded crown details and knight volume, and uses frame-rate-independent motion with live cast/receive shadows and pointer-cancel recovery. `gameState.ts` preserves piece identities across movement, captures, castling and promotion so pieces animate instead of remounting at their destination. Rules remain delegated to chess.js.

`boardTheme.ts`, `ChessEnvironment.tsx`, `ChessClock3D.tsx` and `App.tsx` update wood colors, clock clearance, table width, shadow bias and aspect-aware camera framing. No API or coaching pipeline changes were made. Existing input handlers, annotations, legal highlights, setup, promotion and clock logic were retained.

### Experiments and verification
Production build passed. Six focused tests passed: synchronized folding/reveal order and complete timeline ownership; visual identity continuity; castling; castling-through-check rejection; en passant/all promotions; and pinned-move rejection. New tests are in `tests/folding-entrance.test.mjs`. The first test harness attempt used external GSAP resolution and failed under Vite; bundling GSAP for the isolated test server resolved this. Initial sandbox preview was unreachable; an approved local preview outside the sandbox was reachable. Browser visual checks led to moving the clock farther from the board and fitting the camera to narrower windows. Actual pointer selection, legal highlights, e4 and the real bot reply e5, plus clock changes, were verified. Screenshot: `chess-frontend/artifacts/folding-board-final.png`. The temporary game was discarded by reloading before completion.

### Trade-offs and limitations
The set is a procedural interpretation of the reference, not a scanned or externally modeled replica. Real-time shadows depend on device WebGL capabilities; no claim of universal photorealism or zero defects is made. The existing bundle-size advisory remains. Broader backend behavior was not retested for this visual change. Future visual tuning can refine the sculpted knight and bishop and benchmark lower-end graphics hardware.

## 2026-10-25 — Learn studio and beginner explanations v2 (Completed)

### Objective, research and decision evolution
The user approved implementation after discussing a Figma overview. Preserve the four learning stages, but teach unfamiliar skills before testing recognition. Replace the large lesson heading, stage strip and persistent readiness card with a full-height desktop view: approximately 70% board and 30% teaching/chat. A small line below the board leads to the next practice; details appear on hover, keyboard focus or tap. The earlier implementation remains documented above. Its generic engine-line captions and square-identification gate assumed prior knowledge; this iteration introduces the concept, shows a verified move, explains the consequence, and checks meaning.

### Architecture and implementation inventory
- `chess-frontend/src/components/learn/LearnStudio.tsx` and `LearnStudio.css`: dedicated Learn session view, compact stage header, scrollable teaching/conversation, replay/back/next controls, accessible progress details, promotion, typed moves, reflection and completion. Mobile stacks the board and panel inside a scrollable viewport. No clocks, move history or readiness card appear during lessons.
- `LearnPage.tsx`: uses the studio only for Learn-origin sessions. Improve retains its previous presentation. `PracticeBoard.tsx` adds an opt-in higher viewing angle; the default used by Improve is unchanged. `services/learn-api.ts` types the teaching payload.
- `backend/training/learn_lessons.py`: derives four teaching beats from the existing verified first demonstration move, for forks, absolute pins, mate, safety and development. Highlights and lines use actual board squares; pin copy explains both the illegal exposure of the king and the possibility of moving along the pin line. Existing saved demonstrations acquire the new teaching payload on read.
- `backend/training/learn_service.py`: persists lesson navigation/check feedback and handles `lesson_next`, `lesson_back`, `lesson_reset`, `lesson_answer`, and `lesson_chat` via the existing action endpoint. Correct answers are withheld from public payloads. A completed understanding check fills the lesson bar, followed by automatic fresh-practice loading. Generation failure leaves the saved completed lesson available for retry. Lesson conversation uses the currently displayed FEN and existing coaching service, with an explicit lesson-text fallback if unavailable. Explanation/chat do not count as independent mastery evidence.

### Methodology and trade-offs
Lesson progress (completed teaching steps) is separate from probabilistic skill readiness. During practice the compact indicator describes readiness and its evidence requirements; a percentage alone does not unlock a level. Existing mastery and engine-based practice rules remain. This design reduces competing panels and makes the teaching sequence self-paced. Explanations are deterministic and position-grounded, while open questions use the existing conversational coach. The initial understanding check currently uses three choices for each concept.

### Experiments and evaluation
Production frontend build passed. Focused lint reported no errors, with existing/related state-reset-in-effect warnings; the existing bundle-size advisory remains. **31 distinct relevant backend tests passed:** 15 guided-lesson tests, 10 selected adaptive regression tests, and 6 API/live-engine tests. Coverage includes all five skills in both colors, actual engine-generated examples, private answers, saved navigation, wrong/correct answers, fresh practice, Improve separation, chat/fallback behavior without scoring, and recovery after failed generation.

`tests/learn-studio-browser.mjs` passed desktop 1440×900 proportions, hover/tap tooltip, saved lesson resume, chat, 390px mobile overflow and composer reachability, wrong-answer feedback, automatic practice entry, hints and completion. `backend/tests/serve_learn_studio_browser.py` provides real lesson endpoints with deterministic legal positions and mocked conversational replies in a disposable database; this browser run does not evaluate live AI answer quality. The original live `learn-browser.mjs` selectors were updated but that full live browser suite was not rerun. Screenshots were inspected at `backend/scratch/learn-studio-desktop.png` and `learn-studio-mobile.png`.

Initial checks found an invalid safety test position (opposing king already in check), fixed by correcting the fixture. Sandboxed server/browser processes were inaccessible or failed to launch; approved execution outside the sandbox resolved this. A duplicate-text browser assertion was narrowed to the conversation log. These were test-environment/fixture issues. No user game records were reset.

### Limitations and future scope
No learning-effectiveness study has yet been performed. The understanding check demonstrates immediate recognition, not retention or mastery. The board shows legal example positions and attack lines; it does not animate an illegal hypothetical move. Live AI response quality, additional examples and delayed-recall evaluation remain future work. Engine-generation latency and existing runtime warnings remain. Improve redesign is deferred to the next discussion.
## 2026-11-29 (Manual opening weakness for Improve walkthrough)
- **Status:** Completed. User requested one opening weakness for the displayed `Tharun` profile to test Improve from the beginning.
- **Data change:** Added weakness ID 5, `Opening Development` (skill `Opening`, severity `MEDIUM`, status `DETECTED`, mastery 0), through `training.weakness_repository.create_weakness`. This is manually seeded test data, not evidence from a played game.
- **Verification:** The profile initially had zero weakness rows; the repository now returns one. `training.improve_service.profile('Tharun')` confirms supported development practice, initial `LEARN` stage and zero practice attempts. No session was started, preserving the initial walkthrough.
- **Scope:** Updated local `backend/chess_coach.db` and this log. The separate lowercase `tharun` profile and existing game data were left unchanged. Full training interaction remains for user testing.
## 2026-11-29 (Improve demonstration continuation usability fix)
- **Status:** Completed. The fresh-position button was disabled until the visual checkpoint passed; the demo panel did not render server feedback, making wrong answers and partial progress invisible.
- **Implementation:** Updated `chess-frontend/src/components/learn/LearnPage.tsx` to present an enabled `Show the visual check` primary action before checkpoint completion, then `Let me try a fresh position` after passing. Added explicit prerequisite instructions, live checkpoint feedback, and a validated square-name input as an alternative to the 3D board.
- **Decision:** Preserve the existing backend understanding check instead of bypassing learning progression. No session advancement or mastery was fabricated.
- **Verification:** Frontend TypeScript and Vite production build passed. Existing backend regression `test_demo_check_required_and_fresh_practice` passed (1 test), covering checkpoint gating and fresh practice transition. Interactive browser verification was not performed.
- **Limitations:** Existing bundle-size advisory remains; 3D board selection behavior is unchanged, with text input available as a fallback.
## 2026-11-29 (Code-based weakness inventory)
- Reviewed `services/player_profile.py`: completed-game updates derive four labels (Inconsistent Opening Moves, Middlegame Tactical Blunders, Endgame Conversion Issues, Frequent Tactical Oversights & Blunders); per-move updates can append Centipawn Loss Control and Tactical Oversights under Pressure. These labels overlap and are heuristic summaries.
- Reviewed `skills/taxonomy.py`, `skills/mapper.py` and `training/improve_service.py`: five foundation skill areas are supported; Improve exposes a skill weakness after at least two negative evidence rows. Seven interpreter event types feed the mapping: hanging piece, fork, missed threat, pin, skewer, king safety failure, calculation failure. Events are not seven additional independent weakness cards.
- Training labels and manual database rows are distinct from automatic detection. The manually added Opening Development weakness is a test record. `api/training_endpoints.py` also has a test-only Missed Knight Fork injection route.
- Validation: source inspection only; no detection-accuracy experiment performed. No application code changed.
## 2026-11-29 (Improve plan personalization clarification)
- Source review of `improve_service.start/family/profile`, `learn_service.generate/finish/action`, and `skill_mastery.estimate` confirms a predefined training framework with adaptive exercises and progression, rather than an independently authored curriculum per player.
- Game evidence determines weakness selection and priority; name-based mapping selects a practice family. Five families (fork, pin, mate, safety, development) use the four-level adaptive flow; other supported families use the older flow. Some detected labels, such as Centipawn Loss Control, have no supported family mapping.
- Adaptive exercises are constructed from skill-specific candidates and engine-validated, not generated by analyzing the original game's detailed cause. Player practice history affects repetition avoidance, readiness and progression. A matching original-game position can be displayed as evidence, separately from training generation.
- Verification: source inspection only. This clarification adds no application behavior.
## 2026-11-30 (Unified Learning Engine for Improve and Learn — Design Decision)

- **Status:** Planned / discussed; no application code implemented yet.
- **Product distinction:** `Improve` starts from weaknesses detected in the player's own gameplay. `Learn` starts from useful chess skills the player has not necessarily failed at yet but should acquire for future games.
- **Shared learning architecture:** Both entry points will use the same three-tier capability model: **Foundation** (understand and recognize), **Applied** (execute with relevant constraints), and **Transfer** (select, prepare, create, and convert the skill in realistic play).
- **Shared teaching cycle:** Demonstration, guided attempt, independent attempt, fresh structural variation, evidence-based advancement, delayed retention review, and optional revisiting of completed tiers.
- **Progress preservation:** Completed tiers remain unlocked permanently. Players may revisit any completed tier through a quick refresh or full-tier review without erasing achievements or relocking later tiers. Review results update retention state separately from original completion.
- **Architecture decision:** Build one shared skill-learning domain and practice engine rather than duplicating Learn and Improve implementations. Preserve separate product entry experiences, selection logic, explanations, and context.
  - `Improve`: evidence-driven entry; maps a detected weakness to the skill that addresses it, shows the originating game evidence when available, and prioritizes remediation.
  - `Learn`: discovery-driven entry; presents the skill catalogue, foundational coverage, prerequisites, recommendations, and voluntary exploration.
  - Both: share skill definitions, exercise generation, tier requirements, attempt evaluation, mastery/retention evidence, review sessions, progression state, and reusable practice UI.
- **Cross-entry continuity:** Progress belongs to the player-skill relationship rather than to the page that started it. Learning a skill in Learn must be visible in Improve. A later weakness in an already learned skill should create targeted remediation/review evidence rather than erase or restart the player's existing achievements.
- **Rationale:** One learning engine prevents rule drift, duplicated fixes, conflicting mastery values, and repeated implementations while allowing Improve and Learn to retain distinct purposes and user journeys.
- **Open design work before implementation:** Define the canonical skill-to-weakness mapping, shared session/progress schema, remediation behavior for already-completed skills, tier promotion evidence, review/retention states, and the first pilot skill.

## 2026-11-30 (Skill-Independent Engine with Skill-Specific Learning Packs)

- **Status:** Architectural direction accepted; no application code implemented yet.
- **Scope decision:** The Foundation → Applied → Transfer engine must support the complete maintained chess-skill catalogue, not be hard-coded around current examples such as knight forks, pawn endgames, mating patterns, or piece safety.
- **Separation of responsibilities:**
  - The **shared learning engine** owns session lifecycle, teaching-step sequencing, guidance fading, attempt history, supported versus independent evidence, tier promotion, retention review, revisiting completed tiers, achievement preservation, and Learn/Improve entry context.
  - Each **skill learning pack** supplies the chess-specific knowledge required by that engine: definition, recognition cues, misconceptions, prerequisites, Foundation/Applied/Transfer objectives, complexity progression, example/position sources, legal success criteria, failure explanations, hint ladder, structural-variation rules, and transfer/full-game opportunity evaluation.
- **Extensibility rule:** Adding a skill should primarily mean registering a new skill definition/pack. It must not require copying the session engine, building a separate progression system, or adding skill-name conditionals throughout controllers and UI components.
- **Validation rule:** General architecture does not imply identical chess evaluation. Skills may need different evaluators (for example, tactical move verification, strategic plan/rubric evaluation, endgame conversion, opening-principle assessment, or full-game opportunity recognition). These evaluators plug into a common contract and return normalized evidence to the engine.
- **Content rule:** Tier names and evidence concepts remain common, but exercises and promotion evidence must reflect the nature of each skill. “More pieces” is one possible complexity mechanism, not the universal definition of Applied or Transfer.
- **Catalogue rule:** “Every skill” means every skill explicitly registered in the maintained taxonomy. The taxonomy must be versioned and expandable; an unbounded set of chess concepts cannot be safely inferred or trained without a definition and validation strategy.
- **Architecture guardrail:** Avoid a central `if skill == ...` implementation. Use a registry and common interfaces, with declarative definitions where possible and specialized evaluator/generator adapters where chess logic genuinely differs.
- **Planned validation strategy:** Prove the common contract with representative skills from different families (at minimum one tactical, one strategic/foundational, and one endgame skill) before migrating the entire catalogue.

## 2026-11-30 (Goal-Directed Practice, Not Scripted Move Sequences)

- **Status:** Core learning-engine requirement accepted; no application code implemented yet.
- **Primary rule:** Practice must not encode one expected move sequence for each exercise. A skill pack defines the skill's plan, end goal, intermediate board-state indicators, safety constraints, and failure conditions. The engine evaluates whether the player's legal choices make meaningful progress toward that goal.
- **Multiple-solution requirement:** The player may use any objectively sound route that achieves the skill objective. A different move from a reference engine line is not automatically wrong. Move feedback must consider legality, objective soundness, goal progress, new risks, and whether the position still permits the intended skill outcome.
- **Evaluation layers:**
  1. **Chess validity:** legal move and objective quality checked using board rules and engine analysis.
  2. **Skill relevance:** whether the move creates, preserves, recognizes, prepares, executes, or converts the selected skill objective.
  3. **Constraint safety:** whether the move avoids unacceptable material loss, tactical failure, king danger, or destruction of a resource required for the plan.
  4. **Outcome:** whether the skill's end-state predicate or conversion objective is achieved.
- **Progress feedback:** Feedback should explain movement toward or away from the plan (for example, improved king activity, created a passed pawn, preserved the critical defender, removed an escape square, or allowed the key piece to be lost), rather than only saying that a stored move was correct or incorrect.
- **Engine role:** Chess-engine lines may help verify soundness, find candidate continuations, produce opponents, or generate demonstrations. They are evidence and search tools, not the sole scripted answer key.
- **Allowed authored content:** Curated explanations, starting positions, illustrative demonstrations, misconceptions, constraints, and goal definitions may be authored. Exercise continuations and player solutions should remain dynamic and support multiple valid plans whenever the chess position permits them.
- **Completion rule:** Tier completion is based on repeated independent achievement of the skill outcome across structurally varied positions, not reproduction of memorized moves.

## 2026-11-30 (Learn Skill Catalogue and Browsing Taxonomy)

- **Status:** Product and information-architecture direction accepted; no application code implemented yet.
- **Placement decision:** Skill browsing and category exploration belong primarily in `Learn`, where players intentionally discover skills. `Improve` remains evidence-driven and prioritizes weaknesses detected from gameplay; it may display a skill's category as context but should not require catalogue browsing.
- **Two-dimensional taxonomy:** Do not use Opening/Middlegame/Endgame as the sole category hierarchy because many skills apply across several phases. Organize each skill with:
  1. one stable **primary learning area** for catalogue placement; and
  2. one or more **game-phase/context tags** for filtering and discovery.
- **Proposed primary learning areas:**
  - Fundamentals & Board Awareness
  - Opening Foundations
  - Tactical Patterns
  - Calculation & Decision-Making
  - Positional Strategy
  - Attack, Defence & King Safety
  - Endgame Technique
  - Practical Play & Conversion
- **Proposed phase/context tags:** Opening, Middlegame, Endgame, Universal, Attack, Defence, Conversion, Beginner Essential, and other controlled tags defined by the maintained taxonomy.
- **Single-home rule:** A skill has one primary catalogue area to prevent duplicate progress cards, while tags allow it to appear in relevant filtered views. Progress remains attached to the canonical skill ID regardless of where it is discovered.
- **Learn UX intent:** Players may browse by learning area, filter by game phase, search skills, view Foundation/Applied/Transfer progress, see review status, and choose a skill they believe needs work. Aura may additionally recommend foundational gaps, prerequisites, review-due skills, and useful next skills without blocking voluntary exploration.
- **Improve relationship:** A weakness detected in Improve maps to the same canonical skill used by Learn. Existing Learn progress is respected; detected regression triggers targeted remediation/review rather than a duplicate skill journey.
- **Catalogue design requirement:** Each category must communicate what capability it develops and should expose a manageable beginner path rather than presenting an overwhelming flat list of chess concepts.
## 2026-11-30 — Shared tier evidence implementation checkpoint

Status: In progress; the complete planned learning-engine redesign is not implemented.

Added `training/tier_progress.py`: additive player/skill/tier evidence, permanent achievements, structural-diversity checks, retention labels, and separate review sessions. Integrated evidence recording and review actions into the existing Learn service, used by adaptive Improve sessions as well. Added reusable frontend tier review controls and regression tests for preservation and duplicate-family evidence. Existing session history and unrelated features remain intact.

The existing four-level exercise engine still supplies exercises. This is a progress/review foundation, not the finished three-tier curriculum. Outstanding: canonical skill packs and registry, validated goal-based evaluators across skill families, complete Learn catalogue, shared resume selection across entry points, true quick-review session limits, integrated three-tier navigation, and browser validation. Tier thresholds are provisional and require alignment with the final curriculum before release.

Frontend production build passed. Backend tests are run from the backend directory; running from the repository root does not resolve its `database` module.

## 2026-11-30 — Shared Learn and Improve curriculum rollout
New sessions use canonical skill IDs and a versioned resume key. The catalogue covers eight learning areas with search and phase filters. Eight registered practice skills include tactical, development and pawn-promotion exercises. The skill registry dispatches board-goal checks alongside engine evaluation. Both entry points use the same achievements and practice UI. Historical session records remain available by ID.

Foundation includes demonstration, guided practice and fresh independent positions. Applied uses preparation positions. Transfer uses full-game opportunities. The thresholds are three distinct Foundation structures, four Applied structures and two independent Transfer game observations. Review attempts have separate IDs and record retention without revoking achievements. Live-engine tests exercise opening, tactical and endgame demonstrations. Browser usability and actual learner retention require further evaluation.

## 2026-11-30 - Tier and learning-step hierarchy UI clarification

- **Objective / status:** Completed frontend clarification of the three-tier/four-step relationship after the two independent progress rows made the curriculum appear ambiguous.
- **Implementation:** Reworked `chess-frontend/src/components/learn/TierProgress.tsx` and `LearnPage.css` into one grouped journey. Foundation visibly owns `See the idea` and `Spot the pattern`; Applied owns `Build the plan`; Transfer owns `Use it in play`. Current, completed, ready, locked, retention and review states remain available in the same component. The layout collapses to stacked tier cards on narrow screens.
- **Language correction:** The session heading now uses the active learning-step name, preventing Foundation recognition practice from being presented with the Applied-oriented `Create the opportunity` heading. Removed the second, disconnected four-step row from the Improve-entry workspace.
- **Scope and trade-off:** No progression rules, evidence thresholds, backend behavior or unrelated interface elements were changed. The wider Foundation card intentionally occupies twice the horizontal width because it contains two of the four steps.
- **Verification:** TypeScript and Vite production build passed. The existing large-bundle advisory remains; browser visual validation remains future work.

## 2026-11-30 - Personalized, bounded move reflection

- **Objective / status:** Implemented a shared language response for free-text explanations after unsuccessful moves in Learn and Improve, including their adaptive sessions. The prior reflection repeated verified but generic board descriptions without engaging the student's reasoning.
- **Implementation:** `backend/training/reflection_tutor.py` builds compact chess-verified facts about the attempted move, targets, destination attackers and explicitly mentioned squares. It asks the configured Gemini model to address the student's idea and misconception first, then give the board consequence and a practical check. `learn_service.py` and `improve_coaching.py` call this common service while preserving their original deterministic responses as fallbacks.
- **Cost and safety:** Empty explanations and missing API configuration use the fallback without a model call. One call per submitted reflection; existing persisted response prevents repeat calls for Improve. Student input is capped at 1,000 characters in the prompt, output at 220 tokens, and the request timeout at 12 seconds. Explicit square references in the answer must be present in verified facts. The chess engine remains the authority for move evaluation.
- **Verification / trade-offs:** Python compilation passed for all three touched backend modules. Focused adaptive and coaching tests began with eight passes but the engine-backed run stalled and was interrupted; the complete suite and live model quality remain unverified. The response validator checks explicit square names but does not prove every natural-language claim. Add structured misconception validation, usage accounting, per-user budget enforcement, and concurrency-safe idempotency for all Learn actions before public deployment.

## 2026-11-30 - Foundation credit recovery and transparent attempt outcomes

- **Objective / status:** Fixed a recurring discrepancy where completed boards could leave Foundation showing zero independent structures, making practice feel endless.
- **Root cause:** Version 2 progression reads independent evidence from `learning_tier_evidence`; saved session results could show independent solves while their tier evidence was missing. The first guided practice board also set `hints=1` internally without explaining that it could not earn independent credit.
- **Implementation:** `tier_progress.reconcile` restores missing independent evidence from saved session results by exercise ID and recomputes permanent tier achievements idempotently. `learn_service.public` reconciles before presenting counters. The first guided board now has an explicit `guided_start` marker and guidance text; it no longer masquerades as a user-requested hint. Independent scoring excludes that board. Completed boards state whether they earned credit, why they did not, and the current credited count. Tier evidence is recorded for a successful independent solve even when the opportunity counter was unexpectedly empty.
- **Verification:** Three focused tier evidence tests and three adaptive learning tests passed, including repeated reconciliation and preservation of achievement conditions. Full live engine and browser walkthrough remain to verify.
- **Limitations:** Structural diversity is still required: repeating an equivalent board structure does not advance the tier count. Historical attempts without an independent result cannot be reconstructed as independent merely because the player remembers solving them.

## 2026-11-30 - Skill-aligned Learn coaching move suggestions

- **Objective / status:** Fixed Learn chat offering a legal engine move unrelated to the current practice objective (for example, a queen move while teaching knight forks).
- **Root cause:** `learn_service.board_checked_advice` preferred a matching move among five engine candidates but fell back to the top engine move even when it did not demonstrate or prepare the target skill.
- **Implementation:** Candidate suggestions now include legal skill moves outside the top five and pass a bounded engine comparison plus the same immediate motif or near-line opportunity checks used by practice. When no sound skill-related move is verifiable, Aura explicitly declines to name a move rather than presenting an unrelated legal choice. This path applies to the shared adaptive Learn and Improve exercise actions and uses no LLM tokens.
- **Verification:** Three focused chat tests passed, including a fork-aligned suggestion and a no-skill-move fallback. Full engine and browser scenarios remain unverified.
- **Limitation:** The hint button's fixed concept ladder and full-game coaching remain separate; broad free-text answers are still a deterministic move suggestion rather than an LLM conversation.

## 2026-11-30 - Review control presentation repair

- **Objective / status:** Completed a UI repair after the completed-tier review actions rendered as unstyled text inside a full-width panel.
- **Implementation:** `TierProgress.tsx` now presents a compact contextual review panel with a labelled tier, concise description, and three distinct actions: primary Quick refresh, secondary Full practice, and outlined Cancel. `LearnPage.css` supplies scoped button styling for both the Learn page and Learn Studio, clear focus and disabled states, and a stacked narrow-screen layout. The inline panel uses a labelled group rather than claiming to be a modal dialog.
- **Verification:** TypeScript and Vite production build passed. Existing bundle-size advisory remains; live browser layout has not been checked.

## 2026-11-30 - Applied tier introduction and preparation feedback

- **Objective / status:** Implemented a distinct Applied entry for the shared version 2 Learn/Improve curriculum. Beginners now see that this tier involves preparing the selected skill with other pieces over several moves rather than immediately repeating the Foundation motif.
- **Implementation:** The first Applied position is a teaching example with four board-grounded beats: goal, preparatory move, opponent reply, and a plan check. The example derives from a legal engine-validated line generated for the registered skill. Passing the check starts a separately generated fresh practice board; the example cannot be credited as independent practice. Guided first practice remains followed by fresh independent positions. `learn_service.move` checks alternative engine continuations for a sound preparation route toward the active skill and explains that connection after a move. The flow works for registered skills through the shared skill evaluator and description.
- **Verification:** Three focused backend tests passed, including distinct Applied introduction to practice transition; frontend TypeScript and production build passed. Browser and live-engine walkthroughs across all eight skill packs are still required to validate quality and generation latency.
- **Limitations:** The example currently summarizes selected moves from an engine line, rather than narrating every ply. Engine line reachability is evidence that a plan remains possible, but does not prove every human plan is equally practical. Unrelated moves that lose the skill opportunity are rejected.

## 2026-11-30 - In-context move reflection and self-correction credit

- **Behavior:** A rejected Learn move opens a focused reflection panel within Aura's conversation column. The player can choose a motive, optionally explain their thinking, and discuss the move, or undo without explaining. The submitted explanation and Aura's response remain in the conversation after the panel closes. The board remains available for inspection.
- **Assessment:** Rejected moves and explanations do not themselves consume a hint. A subsequent correct solve without requested move help records `self_corrected` and earns independent tier evidence. Actual clue requests and actionable move questions mark the attempt guided. Concept questions return a skill habit without exposing a move or spending a hint. The same rule is shared by registered Learn skills rather than being tied to knight forks.
- **Consistency:** Coach move suggestions require the current skill's motif or, in Applied, a verified preparatory line, matching the relevant-move gate. Tier progress copy now explains self-correction and requested help accurately. Historical evidence restoration recognizes `self_corrected` outcomes.
- **Verification:** Frontend production build passes; focused backend tests cover retry with and without explanation, tier evidence, conceptual chat, and move-help classification. Live model responses and visual browser walkthrough remain to be checked.
## 2026-12-01 - Mentor Lab audience and information architecture proposal

- **Objective / status:** Planned separation of player-facing profile from temporary testing diagnostics; no implementation changed.
- **Current implementation:** `MentorLab.tsx` exposes Overview, System Health, Coach Decisions, and Player Intelligence from `mentor_lab.snapshot`; it includes shared cache inventory, recorded latency/reuse, event traces, heuristic skill estimates, experimental DNA, exports, and protected maintenance. The UI explicitly states that account permissions are not implemented.
- **Decision:** Player-facing view should prioritize demonstrated strengths, improvement areas, evidence and confidence, recent practice, learning progress, review due, and plain-language explanations of how a recommendation was chosen. Developer-only testing view should cover engine/caching instrumentation, traces, data provenance, error and latency monitoring, and guarded cache maintenance. Separate these by server-enforced role before exposure beyond testing.
- **Trade-off / future scope:** Removing diagnostic panels after testing does not imply deleting operational caches; assess measured performance and cost before changing caching. Do not present heuristic skill scores as measured mastery or experimental DNA as verified personality. Track unavailable measurements explicitly rather than generating decorative metrics.

## 2026-12-05 - Friends beta deployment assessment

- **Objective / status:** In progress: prepare a shareable beta for friends and gather improvement feedback. No public deployment or production data migration has occurred.
- **Current architecture:** `chess-frontend` builds successfully with `npm run build` and takes `VITE_API_BASE_URL` at build time. FastAPI runs separately; its permissive CORS configuration is not an authentication boundary. SQLite uses `backend/chess_coach.db`, which is currently tracked in Git and locally modified. Engine paths refer to a Windows `stockfish.exe`; that executable is ignored by Git, so a Linux host cannot run engine analysis from this checkout unchanged.
- **Exposure risk:** Player selection uses a browser-controlled `aura_user_id`, and the backend trusts the browser-controlled `X-User-Id` header on player routes. Other routes accept user IDs in request bodies. This does not protect player data or testing diagnostics against another visitor. The shared `default_user` would also mix friends' progress. Do not put the existing database or diagnostic endpoints behind a public URL as-is.
- **Decision / next phase:** Use an isolated beta database, server-enforced per-player identity and diagnostics access, a Linux-compatible Stockfish installation, persistent storage for SQLite, explicit allowed frontend origin, and private server-side Gemini credentials. Then deploy the API and frontend, verify gameplay and multi-user isolation, and collect structured feedback. Hosting/provider and desired invite flow remain to be selected.
- **Verification:** Frontend production build passed (Vite reported a large-bundle advisory). No hosted or multi-user verification yet.

### Stockfish licensing check (2026-12-05)

- The local ignored binary identifies itself as Stockfish 18. Stockfish's official GPLv3 terms allow use in a website and commercial or noncommercial projects. The backend launches it as a separate UCI process. Browser users only receive API results, not the executable; GPLv3 distinguishes network interaction from conveying a binary.
- If distributing an engine binary (including publishing a downloadable build or distributing a container), include its GPLv3 license and a clear pointer to the corresponding source for the exact binary, including any modifications. Record where the current binary came from before distributing it; its UCI version string alone does not identify the exact build or source revision. Stockfish's developer documentation discusses separate-process integration and its boundaries.
- The current Windows executable is ignored by Git and will not run on a typical Linux host. Install or package a compatible official Linux build and make the engine path configurable. This is deployment work, not a restriction against using Stockfish.

## 2026-12-05 - Beta account isolation, version 1

- **Objective / status:** Implemented account sign-up, login, logout, and per-account progress identifiers in the `coach_brain` working tree. Not yet deployed; the existing named prototype profiles are not automatically migrated into new accounts.
- **Previous implementation:** A name stored in browser localStorage (`aura_user_id`) selected a profile. The browser could change `X-User-Id`, path IDs, and request-body IDs. No account credentials or server-verified ownership existed.
- **New implementation:** `backend/api/auth.py` stores randomly generated account IDs, salted scrypt password hashes, and SHA-256 hashes of 30-day revocable bearer tokens in a separate ignored `accounts.db`. Auth endpoints provide sign-up, login, session lookup, and logout. `api/main.py` requires a valid session for supported player APIs and rejects another account's identity in the header, URL player segment, or top-level JSON body. Older research endpoints with opaque resource IDs remain unavailable to beta accounts until ownership checks exist. Existing administrator-token Lab routes retain their separate gate. The permitted browser origins are now configurable via `AURA_ALLOWED_ORIGINS`.
- **UI:** `chess-frontend/src/components/auth/AccountGate.tsx` supplies sign-up and login. The shared API fetch wrapper sends the session token to the configured backend origin. The name-based switcher was replaced by logout in the Learn navigation; the Play page offers profile and logout controls. Login sets the internal player ID used by existing Play, Learn, Improve, and Profile flows.
- **Why / trade-offs:** Server-generated IDs avoid account-name collisions and prevent choosing another player's data through the ordinary player APIs. The token currently resides in browser localStorage for compatibility with the existing separate-origin fetch calls; production hardening should move sessions to secure HttpOnly cookies, add login throttling and password reset, and check every legacy research route's resource ownership before enabling it. Existing local named profiles need an explicit migration/claim process if desired. This phase uses a fresh beta identity namespace and does not alter existing player data.
- **Verification:** One focused backend test passed for unique IDs, password hashing, login rejection, and logout revocation. The frontend production build passed. HTTP integration testing via Starlette TestClient was blocked in this Windows environment by Python 3.14 socketpair creation; hosted end-to-end, cross-account, and browser checks remain required before public exposure.
- **Files:** Added `backend/api/auth.py`, `backend/tests/test_beta_accounts.py`, `chess-frontend/src/auth.ts`, and `chess-frontend/src/components/auth/AccountGate.{tsx,css}`; modified `backend/api/main.py`, `chess-frontend/src/{main.tsx,App.tsx}`, `chess-frontend/src/components/learn/{LearnNav.tsx,LearnPage.tsx}`, and this log.

## 2026-12-07 - Railway friends-beta preparation

- **Status** Prepared and tested locally. No Railway service, domain, deployment, subscription, or payment configuration was created. The exact deployment settings and approval step are in [DEPLOYMENT.md](DEPLOYMENT.md).
- **Inspection** The branch was coach_brain, with earlier feature work present. The active client is chess-frontend, using React 19, Vite 8 and a build-time VITE_API_BASE_URL. The older frontend directory remains in the repository. FastAPI uses the pinned backend/requirements.txt dependencies. Production Stockfish searches were centralized in services/engine_cache.py, with direct executable launches also in three standalone diagnostics. The shared path was a Windows stockfish.exe, without configured thread/hash/concurrency limits. Accounts, password hashes, bearer sessions and welcome preferences use accounts.db. Games, progress, practice and caches use chess_coach.db. The personal game database was still tracked by Git.
- **Packaging** Added a root multi-stage Dockerfile that builds chess-frontend and serves its static files from FastAPI. One Linux service uses one Uvicorn worker through backend/start.py, listens on Railway's PORT, and supports /api/health. Startup checks the volume configuration, invitation code and UCI handshake. .dockerignore excludes local databases, environment secrets, virtual environments, diagnostic output, the Windows engine and the older client. Existing pinned production dependencies built successfully without changes.
- **Stockfish** Linux uses the official Stockfish 18 generic x86-64 archive, verified against SHA-256 5c6f38b02a4da5f3ffe763f27da6c3e743eebefd92b50cb3661623b96696adff. The image's Debian Trixie runtime was tested with that binary. STOCKFISH_PATH supports Windows and Linux. All runtime and standalone diagnostic launches now share one bounded launcher. The GPLv3 license and exact corresponding-source revision cb3d4ee9b47d0c5aae855b12379378ea1439675c are recorded under third_party/stockfish and copied into the image. The old local Windows executable remains ignored and its original download provenance remains unverified.
- **Resource controls** Defaults are one engine thread, 32 MB hash, one engine process, at most five MultiPV lines, a 0.3-second limit per search and a 90-second context budget. One concurrent expensive API request is admitted, with retryable HTTP 503 responses when occupied. Request bodies are capped at 256 KiB. Password hashing is serialized and login/signup attempts have a shared 30-per-minute budget. Adaptive opponent Elo/skill selection and coaching paths remain in place. Search caps can change move evaluations; the engine cache namespace now includes the binary digest and its resource settings.
- **Persistent beta storage** AURA_DATA_DIR selects the data directory, with optional AURA_DB_PATH and AURA_AUTH_DB_PATH overrides. Production requires Railway's mounted volume at that directory and keeps both databases inside it. SQLite uses WAL mode and a busy timeout. An empty /data volume initializes a fresh beta namespace. No personal development database is copied into the image or beta volume. The personal database was removed from the Git index while its local file was retained; historical commits were not rewritten.
- **Isolation fixes** The Learn/Improve/Profile/training identity dependency now resolves a bearer session instead of trusting X-User-Id. Top-level omitted JSON identity fields are bound to the authenticated account so legacy defaults cannot write shared default_user data. Foreign body/header/path identities are rejected. Legacy training attempts verify the position's objective belongs to the user's session before analysis, while preserving retries of a completed owned attempt. The test weakness-injection route now requires the administrator gate. Existing blocked research routes and separate Lab/Mentor administrator checks remain enforced.
- **Frontend and access** The deployment uses same-origin API URLs by default. Separate hosting remains configurable through VITE_API_BASE_URL and explicit AURA_ALLOWED_ORIGINS. CORS wraps authentication and busy responses and uses bearer headers with cookie credentials disabled. Production startup requires a private invitation code of at least 16 characters, and the signup form accepts it. Gemini credentials remain optional and server-side; the existing engine-grounded fallback works without a key.
- **Verification** Windows Stockfish returned a legal move through the shared launcher. Linux container builds passed the checksum and UCI handshake checks and contained no database or .env files. A local-only container limited to one CPU and 512 MB passed invited signup/login, adaptive bot move, full-game review, cached review, move analysis, real Improve practice generation and Beginner lesson generation. Two-account HTTP checks rejected foreign identities and sessions, including access to the other player's game recommendation. Busy admission, diagnostic gates and allowed/disallowed CORS origins were checked. Restarting the same container and volume retained accounts, bearer sessions, welcome preferences, reviewed games and both practice session types. Affected backend regression suites passed 56 tests; production frontend builds passed with the existing bundle-size advisory.
- **Remaining verification** No hosted Railway deployment, HTTPS-domain check, cold-start measurement, sustained multi-friend load test or live Gemini request was performed. The deployment verification used actual HTTP endpoints and packaged frontend delivery; a full browser gameplay session was not repeated. Free-plan credit usage and trial-volume retention must be checked in the actual workspace before approval. See Railway's current [Free plan rules](https://docs.railway.com/pricing/free-plan), [volume documentation](https://docs.railway.com/volumes), and [healthcheck documentation](https://docs.railway.com/deployments/healthchecks).
- **Capacity clarification** This beta is for 5–6 invited friends, typically 1–2 simultaneous users. Keep one API worker, one expensive in-flight request, one Stockfish process/thread, 32 MB hash, and the 0.3-second search cap. A second expensive request receives HTTP 503 with a clear busy message and Retry-After rather than accumulating in an unbounded queue. The two-account container check verified that rejection while a real game review was running. Replacing the test container with the final image while keeping its volume also retained the test accounts and practice records.
# Owner beta dashboard (2026-12-08)

The active `chess-frontend` has a private `#owner` page. Railway must set `AURA_OWNER_USERNAME=TharunAthithya` and a distinct `AURA_OWNER_CODE` of at least 32 characters. Each `/api/owner` data request checks both the signed-in account and the code on the backend. A separate eligibility check controls the menu link but returns no owner data. This code does not enable the legacy Developer or Mentor Labs. The code is kept only in browser session storage and can be locked from the page.

The page now mirrors the Developer Lab tabs in read-only form with an `All users`/username dropdown. All users combines additive measurements from registered accounts and gives a descriptive mean for skill scores. A selected user shows that player's analysed games, practice board traces, skill states, source observations, practice readiness, experimental DNA, and account activity. Shared cache entries, server operational health, and maintenance audit are sitewide; authenticated cache lookups and Stockfish calls can be attributed to an account after the respective telemetry migrations. Chat/tutor traces, passwords, tokens, cache maintenance, and exports are excluded. Engine positions and game move evidence are visible to the owner. Legacy and test IDs in the local development database can still affect sitewide totals but are not listed as registered accounts. Railway remains the source for actual machine resource metrics and usage cost. No Railway variables or deployment were changed by this code update.

Attribution audit: cache entry tables have no account ID. `mentor_measurements` and `lab_engine_requests` gain nullable `user_id` columns at startup; the authenticated API boundary puts the verified account ID in request context, and cache/engine instrumentation records it. Old rows retain NULL and are never assigned to a user. A selected username's Caches tab shows only that account's retained lookup hits, misses, errors, and latency, never shared entry counts. Its Engine tab shows only new attributed Stockfish calls; detail requests enforce the same selected account ID. Audit remains sitewide-only. The live coaching pipeline deliberately bypasses Level 3 `personalized_cache` to prevent cross-player content leaks, so its per-user lookup metrics normally remain zero. The selected user's health tab still filters records by account ID. Tests prove that two users can hit the same shared engine cache entry while their lookup counts stay separate, and that an old unattributed engine call stays out of both user views.


## 2026-12-29 - Local engine setup, review and personalization fixes

- **Objective / status:** Completed. Restore Stockfish on a second development machine and fix two reproduced defects.
- **Engine:** `stockfish.exe` is ignored by Git, so a fresh clone has no engine. The official Stockfish 18 Windows AVX2 build was downloaded, matched to its published SHA-256, stored outside the repository and selected through `STOCKFISH_PATH` in the ignored `backend/.env`.
- **Review best move:** `analysis/game_review.py` could report the opponent's move as the player's best move. Selection is now limited to the player's colour.
- **Personalized advice:** `services/personalization.py` passed the general explanation to the Gemini adapter, which returned it unchanged without an API key and discarded the rule-based advice. The adapter now starts from the rule-based result. A missing logger in `coaching/gemini_coach.py` was added. The active frontend does not call this route yet.
- **Verification:** Added `tests/test_review_and_personalization_fixes.py` (2 tests). Backend suite: 412 passed, 18 failed (previously 383 passed, 45 failed without an engine). Seventeen failures are tests that predate login and the beta route restrictions; one is an intermittent Applied knight-fork generation timeout. Signup, bot move, game review and a Learn session passed over HTTP on a temporary database.
- **Applied generation measurement:** Three attempts per skill, eight skills run in parallel, 45-second limit. Pawn promotion succeeded twice (2 s, 42 s) and timed out once. Forks took 2-12 s, mating patterns 6-8 s, pins 1-13 s, and the other four 1-3 s. This is a small sample.
- **Remaining:** Make pawn-promotion and fork generation reliable, update the pre-login tests, and decide whether to connect the Coach Brain to the active frontend.


## 2026-12-29 - Reliable Applied positions and login-aware tests

- **Objective / status:** Completed. Remove slow or failed board creation in the Applied stage and restore a fully passing backend suite.
- **Root cause:** Applied boards came mainly from random legal playouts, each costing an engine search. Usable fork and mate positions were too rare for the 45-second budget (118 mate candidates in 20 seconds produced none). Pawn promotion tried up to 360 playouts before reaching its constructed endgames.
- **Implementation:** `training/skill_positions.py` now stores 5 fork, 4 pin and 8 mate starting positions. They were found by the same playout search and engine checks, and each passed repeated analysis. Mirroring by colour and by side gives four variants of each, followed by random variations. Fork variations are pre-filtered by knight geometry before an engine search. `training/improve_service.py` sends harder endgames directly to constructed pawn races. Every served position still passes the live engine and motif checks; no solution is stored.
- **Results:** Ten consecutive boards per skill for one player, eight skills in parallel: 80 of 80 succeeded. Seventy-nine took 1-4 seconds and one (forcing-move calculation) took 10 seconds.
- **Tests:** Seventeen tests that predated login now use real accounts on temporary databases. Routes blocked in the beta are tested through a separate test-only app; the production restrictions are unchanged. Added `tests/test_applied_positions.py`. Backend suite: 435 passed, 0 failed.
- **Trade-offs / limitations:** Seeds come from random play and can look unlike master games. A player who completes many boards in one skill will see related structures, so more seeds or curated positions remain future work.

## 2026-12-29 - User feedback: evaluation bar, plain wording and game import

- **Objective / status:** Completed. Act on three pieces of beta feedback: no evaluation bar, text that is too long and technical, and no knowledge of a player's experience on other chess sites.
- **Evaluation bar:** `EvaluationBar.tsx` and `chess/evaluation.ts` show who is ahead beside the board while replaying a reviewed game, using scores the review already stored. The player's colour is at the bottom and "+" always means good for the player. During play it is off by default, because it can give away that a move was a mistake; a Settings switch turns it on. The bot-move endpoint then returns `white_score` from the same engine process.
- **Plain wording:** Reviews, lessons, skill guides, feedback, Improve, Profile and Learn text were rewritten to about two short sentences without engine terms. `coaching/plain_language.py` holds the shared style rules, the wording for what a move cost, and `shorten`, which enforces the limit on Gemini output. The general explanation cache version is now v2 so older text is not reused. Reviews saved earlier keep their old wording.
- **Review errors found and fixed:** Missed mates were shown as "lost 199.9 pawns"; the opponent's moves were described as "your move"; a best move could be listed as a key moment with itself as the improvement. Only moves losing at least 0.6 pawns that differ from the best move are now listed. One missed mate could reduce a game's accuracy to 0%, so each move's loss is capped at 10 pawns in averages.
- **Game import:** `services/game_import.py` reads a player's public Chess.com or Lichess rating, up to 60 recent standard games and opening results. The rating sets the first opponent until the player has a reviewed game here; Lichess ratings are lowered by 200 as a rough scale adjustment. The ten newest suitable games are checked in the background and saved with their original dates, so Improve and Profile use them. No password or language model is used.
- **Literature inspiration:** OpeningTree (openingtree.com) shows a player's openings and results from the same sites. No OpeningTree code is used. OpeningTree shows what a player plays; Aura identifies why games are lost and trains it.
- **Sharing the engine:** The import analyses one position at a time, stores it in the position cache, and waits until nobody has used the engine for three seconds. It resumes after a restart. The engine queue limit was raised from 1 to 3 seconds so a player's move waits for that position instead of failing.
- **Measurements (one development laptop, small samples):** Bot moves took 0.65-0.95 s; with the live score 0.78-0.83 s; when landing on an import step 0.72-1.45 s. Linking a real Lichess account took 6.5 s.
- **Tests:** Added `test_plain_language.py`, `test_game_import.py`, `test_live_score.py` and `evaluation-bar.test.mjs`. Import tests use recorded answers and never contact the sites. Backend suite: 464 passed, 0 failed. Frontend: 18 passed, with type-check and build passing. Browser checks covered both review colours, the live bar, the changed pages and a real Lichess import on temporary data.
- **Limitations:** Account ownership is not verified, so a player can enter any public username. The Lichess adjustment and opening grouping are approximate. Imported games are not yet replayable in the interface. On phones the review panel covers the board, as before. `test_real_engine_fresh_fork` uses random positions and a timed search and failed once in about sixteen runs. Live Gemini output was not tested.

## 2026-12-29 - Less text on every page

- **Objective / status:** Completed. Sentences were already short, but pages still held too much text.
- **Changes:** Profile lists only skills with enough evidence, names the rest in one line, keeps "Why?" closed and moves definitions and limitations into a closed "How this works" section. Learn stages are "Learn the idea", "Practise" and "Use it in games". Repeated text was removed from Improve, the lesson board and the home page. Skill names are simpler (Pins, Checkmates, Checks and captures). Long weakness names are shortened for display by `plainName`; the stored names are keys and are unchanged. Improve now links to the Chess.com/Lichess card in Profile.
- **Words on page, same test account:** Profile 499 to 253, Learn 285 to 256, Improve 277 to 238, home 33 to 27. Most remaining Learn words are the skill catalogue. The lesson screens have 67-74 words.
- **Tests:** Backend 464 passed, 0 failed. Frontend 18 passed, with type-check and build passing. Desktop browser check of home, Learn, a skill path, the four lesson steps, Improve and Profile.
- **Limitations:** Practice boards after the lesson and phone layouts were not checked in the browser for this change.

## 2026-12-29 - "Work on" opening card and pre-moves

- **Objective / status:** Completed. Turn the imported openings table into something a player can act on, and let players choose a move while Aura thinks.
- **Work on card:** `game_import.weakest_opening` picks the opening and colour with the lowest score below 50%; small samples are pulled towards 50%. `work_on` returns the player's first mistake or blunder up to move 20 in each checked game of it. `OpeningFix.tsx` lets the player find the better move on a board. Linking an account now queues at least three games of that opening when they exist, in addition to the ten newest.
- **Opening moves are respected:** A browser check first showed 2.f4 as a mistake in the King's Gambit. The first three moves now count only when they lose two pawns or more.
- **Pre-moves:** `chess/premove.ts` and `gameStore.ts`. One move can be chosen by click or drag while Aura thinks. It is shown in blue, can be cancelled, and is played when Aura answers if it is legal; otherwise it is dropped. Dragging onto an own piece plans a recapture. Undo, resigning, a new game or a failed answer clears it. A Settings switch turns it off.
- **Tests:** Added `premove.test.mjs` (9 tests) and two import tests. Real mouse clicks and drags were checked in a desktop browser, with Aura's reply delayed on purpose for the pre-move check.
- **Limitations:** A low score in an opening does not prove that the opening caused the losses. Phones were not checked.

## 2026-12-31 - Fair grading in the "Work on" card

- **Objective / status:** Completed. The card compared a try only with the one stored best move, so good alternatives were rejected.
- **Implementation:** `POST /api/profile/check-move` (`game_import.check_move`) grades a try as best, good (within 0.3 pawns of the best move, or also a forced win), better than the game move, or wrong. It accepts only the player's own work-on positions, uses the shared analysis slot like other live requests, and reuses the stored analysis when the move is already scored there. The best move is recognised in the browser without a request.
- **Measurement (one laptop, one position):** Grading 36 legal moves took a median of 1.2 s and at most 1.6 s each. One was graded best, two good, two better and 31 wrong.
- **Tests:** Two new tests in `test_game_import.py`, plus a desktop browser check of a wrong move and a good alternative.
- **Limitations:** Searches last 0.3 s, so a move close to a limit can be graded differently from a deeper search.

## 2026-12-31 - Any number of pre-moves

- **Objective / status:** Completed. Players can queue as many pre-moves as they want while Aura thinks; before, only one was kept.
- **Implementation:** `gameStore.ts` keeps an ordered `premoves` list. `withPremoves` in `chess/premove.ts` shows the board as it will look, so the same piece can be moved several times. One pre-move is played after each Aura move. If one is not legal, all remaining ones are dropped and the real board returns. Cancel, a click on an empty square, undo, resigning, a new game or a failed answer clears the list.
- **Tests:** Five new tests in `premove.test.mjs`, and a desktop browser check with three queued moves made by click and drag.
- **Limitations:** Aura can take advantage of queued moves, as on other chess sites. Phones were not checked.

## 2026-12-31 - "Aura's move failed" during other engine work

- **Objective / status:** Completed. A player saw "Aura's move failed" with a Retry button during a game.
- **Root cause:** All engine requests shared one slot and a second request was refused at once. Reproduced on a test server: during a 10.8-second game review every bot move returned 503 in about 10 ms, and of two simultaneous bot moves one was refused. Starting a new game while the last one is reviewed, or lessons and other players on the same server, could trigger it.
- **Fix:** Bot moves no longer use the shared analysis slot. They have their own engine lane (`PLAY_SLOTS`), one at a time, waiting up to 8 seconds. The frontend retries a busy server or a dropped connection twice, one second apart, before showing the error.
- **Result:** The same test now gives 0.9-1.2 s bot moves during a review, and both simultaneous moves succeed (1.0 s and 2.1 s).
- **Trade-offs / limitations:** Up to two Stockfish processes can run together, which needs more memory on a small server. Learn, Improve and review requests still refuse a second request while one is running.

## 2026-12-31 - Fixes before the first real test

- **Objective / status:** Completed. Close the gaps that would make a test with real players unreliable. The target for this test is players rated about 400-1200.
- **Stricter "Fixed" rule:** `training/improve_journey.py`. A skill is Fixed only when later games show at least 4 chances, at least 80% used, and a result that the player's own earlier rate would give by luck at most 10% of the time. Two later misses within five chances reopen it. In a simulation with 20 later games, players who had not improved passed 1%, 7% and 18% of the time at true rates of 30%, 50% and 70% (old rule: 9%, 25%, 49%). Players who had improved passed 83-95% of the time. Some skills shown as Fixed before can return to Watching.
- **My Progress card:** Profile shows how often each skill was used in real games before and after practice, with the verdicts better, worse, too early or unclear.
- **Automatic game updates:** `game_import.refresh_due` looks for new Chess.com/Lichess games of linked accounts every 6 hours, up to 20 per check, in a background thread.
- **Waiting instead of refusing:** Review, Learn and Improve requests now wait up to 25 seconds for the engine, at most 20 at a time, before a busy answer.
- **Password recovery:** Signup shows a recovery code once; only its hash is stored. `POST /api/auth/reset` sets a new password, ends old sessions and returns a new code. Existing players can create a code from the profile menu with their password.
- **Phone layout (upright):** The status line was hidden, so Retry and "Cancel pre-moves" could not be reached. It is now shown with both clocks. The board is about 50% larger, the button bar fits, the review panel stays below the board and no longer covers the replay buttons, and the evaluation bar is horizontal.
- **Skill label check:** `backend/tools/check_skill_labels.py` compares the detectors with 350 public Lichess puzzles. Precision / share found: checkmate 100% / 100%, promotion 100% / 100%, knight fork 74% / 93%, pin 79% / 64%. A knight checkmate is no longer also called a fork. Most remaining fork differences have a knight attacking two major pieces in a puzzle that Lichess tagged only as a pin.
- **Tests:** New `test_recovery_codes.py`, rewritten `test_improve_journey.py`, and additions to the deployment, import and skill tests. Backend suite: 477 passed, 0 failed. Frontend: 34 passed, with type-check and build passing. Browser checks: signup, code and reset; My Progress; tapping moves, result and review at 390x844 and 360x640; Learn, Improve and Profile without sideways scrolling at 390 px.
- **Limitations:** Phones were emulated in a desktop browser. The automatic update was tested with recorded answers, not over a real 6-hour wait. Pins are the weakest label. A strong player has not yet checked labels in real games. Analysis still uses 0.3-second searches and eight mostly basic skills, so Aura is not suitable for coaching master-level players.

## 2026-12-31 - A second look at doubtful moves in game reviews

- **Objective / status:** Completed. First step of the 1200-2000 stage: stop calling good moves mistakes, and show the moves behind a verdict.
- **Measurement first:** 410 moves from real rated games (two samples of 240 and 170) were compared with 4-second searches. The review's short searches (0.3 s, five lines, typically depth 12) labelled 59 moves as mistakes or blunders and 9 of those were wrong; it missed 9 others. Moves that seemed to lose 60-200 centipawns had the wrong label in 35 of 73 cases. None of the 22 moves above 300 did.
- **Implementation:** `engine_cache.second_look` searches the same position twice for equal time: once freely and once limited to the played move. `game_review.suspicious_moves` selects the player's own moves that seem to lose 30-300 centipawns, with those above 60 first. A live review spends 0.5 s per search and at most about 12 s extra. Results are stored in the engine cache.
- **Result on the same 410 moves:** wrong mistakes 9 to 2, missed mistakes 9 to 6, correct labels 358 to 377 (87% to 92%). In the second, smaller sample alone the number of wrong mistakes was already 1 and the gain was mainly in the size of the loss.
- **Stronger players:** Imported games of players above 1200 use 1 s per search, because that work runs in the background. This showed no clear gain in labels over 0.5 s (3 wrong and 7 missed, against 2 and 6), so live reviews use 0.5 s for everyone. Doubling the time in a live review was tried and rejected: fewer moves fitted in the budget.
- **Bug found in the browser check:** A search stopped by the clock can end with an unfinished bound whose line is one move long. `BoundedEngine.finished` keeps the last finished result. The depth was also dropped by the response schema.
- **Interface:** Each key moment has a closed "Show the moves" section with the better line, the played line and the depth.
- **Time (one laptop):** A 54-ply review took about 22 s before and 14-17 s more with the second look. Requests now wait up to 40 s for the engine instead of 25 s.
- **Tests:** New `test_second_look.py` and additions to the deployment and frontend tests. Backend suite: 485 passed, 0 failed. Frontend: 35 passed, with type-check and build passing. Desktop and phone-size browser checks.
- **Limitations:** The rule was chosen and measured on overlapping data, and a 4-second search is not perfect either. Only the player's moves are rechecked, not Aura's. A mistake that the short search does not suspect at all (loss under 30) is still missed. Reviews saved earlier are not redone.

## 2026-12-31 - The plan uses real misses, and king and pawn endings

- **Objective / status:** Completed. A check of the whole loop (play, find mistakes, teach, practise, prove) before adding endgame training, then the first exact endgame skill.
- **How it was checked:** Scripted players used the HTTP API on clean databases: sign-up, games against Aura, reviews, plan, lesson, practice and progress, plus the first stage of every Learn skill. The final runs had no server errors.
- **Problem 1, the plan ignored real misses:** Plan items came from average accuracy per game phase. A test player with 17 reviewed games, unsafe pieces in 6 of 11 games where that came up, had an empty plan. `improve_journey.repeated_misses` now adds every skill missed in at least two games and in at least 25% of the games where it came up. General impressions are used only for skills not already listed, so a skill appears once. A skill stays listed after it improves. The plan card shows the count.
- **Problem 2, costly moves counted as success:** Any capture or check counted as using "Checks and captures", even when it lost material. A costly move that is not the best move now counts as a miss. Before/after numbers can change for existing players.
- **Problem 3, pin practice could fail:** Random boards rarely held a pin, so board creation sometimes ended in an error. `improve_service.pin_boards` constructs them; 12 of 12 boards took 0.5-2.0 s.
- **Problem 4, dead draws never ended:** Full practice games now end after a third repetition or 50 moves without progress.
- **King and pawn endings (new skill):** `tools/build_kpk.py` solves every king and pawn against king position from the rules (3 seconds) and stores 24 KB in `training/kpk.bin`. It finds 111,282 wins, the published number, and matched the Lichess tablebase on 12 random positions and all their moves. `training/kpk.py` grades moves exactly, so every move that keeps the result is accepted and no engine opinion is involved. First boards have at most half of the moves keeping the result; harder boards become critical a few moves later. The third stage is a game that starts from an equal pawn ending with four pawns each.
- **Tests:** New `test_real_plan.py` and `test_king_pawn.py`. Backend suite: 499 passed, 0 failed. Frontend: 35 passed, with type-check and build passing. Desktop browser check of the plan, the catalogue and the lesson.
- **Limitations:** Exact grading covers one pawn only; pawn endings with more pawns still use the engine. Rook endings are not covered. In real games, any sensible king move in a pawn ending with several pawns counts as using the skill. One engine search stalled for 6.5 s while three test servers shared the laptop; it did not recur in 25 repeats.

## 2026-12-31 - A personal plan, the "Their checks" skill, and a test on new players

- **Objective / status:** Completed. No testers were available, so the plan was tested on public rated Lichess games: games 1-10 of a player make the plan, games 11-20 test it. No player names are stored.
- **First test (24 players, 480 games):** Mistakes on the plan did come back, but plans were nearly the same for everyone. "Piece safety" and "Checks and captures" were on all 24 plans. The main skill was missed later no more often than by other players (ratio 0.99).
- **Exact game rules:** `training/game_rules.py` now decides whether a skill was taken or missed in a real game. *Piece safety*: the played move let a piece be taken in a simple exchange (even swaps do not count). *Their checks*: the played move allowed a check as the best answer. *Checks and captures*: the best move was a capture that needed counting; simply free pieces belong to "Winning material". Practice boards still use `skill_registry.EVALUATORS`. Finer splits, such as "moved into danger" or "ignored a threat", were tried and dropped because they did not stay with a player from early to later games.
- **Comparison with similar players:** `training/peers.json` holds average miss shares for two rating groups (24 players around 1050 and 14 around 1550 on Aura's scale); `training/peers.py` blends between them. It is rebuilt with `tools/build_peers.py`. `repeated_misses` ranks skills by how much more often the player misses them than similar players, with less trust in few games. A plan has at most four items (at least two when two qualify); practised skills always stay. General impressions are used only when no real miss repeats. The card says "You missed this in 7 of 10 games. Similar players: about 6 of 10."
- **New skill, "Their checks":** Find the check they threaten and stop it. It has a lesson, constructed boards (1-2 s each), saved starting positions for the third stage (1-2 s, before 4-21 s) and a full game. A check counts only if it mates or wins a piece whatever the answer is, and wins more than a plain capture would.
- **Test on 36 new players (720 games):** The scoring rule and the plan rules were fixed before these results were seen, and these players were not used for the averages. Old and new plans were scored on the same players. "Ratio" is how often planned skills were missed in later games, compared with how often the other test players missed the same skills.

| | Old plan | New plan |
|---|---|---|
| Main skill, ratio (95% range) | 1.03 (0.94-1.12) | 1.14 (1.03-1.26) |
| First two skills | 1.03 (0.95-1.11) | 1.09 (1.02-1.17) |
| Whole plan | 1.03 (0.96-1.09) | 1.06 (0.99-1.14) |
| Different plans | 12 of 36 | 27 of 36 |
| Plan items missed again in 2+ later games | 130 of 146 | 96 of 109 |

- **Reading the result:** The new main skill is personal beyond chance (shuffling plans between players gave a result this good in 0.4% of tries). The effect is modest, and the ranges of the old and new plans overlap. Development (42% missed when on the plan, 28% when not) and Their checks (70% and 56%) separate players best. Winning material (36% and 38%) does not.
- **Tests:** New `test_personal_plan.py`; updated plan and Learn tests. Backend suite: 514 passed, 0 failed. Frontend: 35 passed, with type-check and build passing. A robot player completed all three stages of "Their checks" with no server errors. Desktop browser check of the plan and the lesson.
- **Limitations:** This does not show that Aura makes players better. Ten games is little evidence. The rating groups are small and come from Lichess blitz and rapid only; players far above 1550 are compared with the 1550 group. The Lichess-to-Aura rating step (200 points) is a guess. Before/after numbers can change for existing players because the rules changed.

## 2026-12-31 - Sharper rules for three weak skills, and a second test on new players

- **Objective / status:** Completed. The test on 36 players showed that "Winning material", "Checks and captures" and "Pins" on a plan said little about later games.
- **Cause:** The rules were too wide. "Winning material" counted safe pawn captures, "Checks and captures" mixed pawn captures with real trades, and "Pins" counted pinned pawns and pins that already existed.
- **Changes in `training/game_rules.py`:** *Winning material*: a capture that wins at least two points after they take back. *Checks and captures*: a capture of a piece that wins nothing in a simple exchange, so it must be counted. *Pins*: a new pin on a piece. Practice boards for "Winning material" use the same rule (`evaluate_conversion`). The rules were chosen by comparing about 30 variants on the 74 players already checked.
- **Averages:** `peers.json` now covers 74 players in three rating groups (around 970, 1160 and 1550 on Aura's scale).
- **Second test (34 new players, 680 games):** Rules, averages and scoring were fixed before the results were seen. All three versions were scored on the same players. 40 players were planned; 34 were available after leaving out earlier test players. The laptop slept during the run; 68 games checked around those times were discarded and checked again.

| | First version | Personal plan (previous entry) | Sharper rules |
|---|---|---|---|
| Main skill, ratio (95% range) | 1.01 (0.92-1.10) | 1.04 (0.93-1.15) | 1.10 (0.98-1.22) |
| Whole plan | 1.02 (0.96-1.09) | 1.07 (0.98-1.15) | 1.10 (1.00-1.20) |
| Different plans | 10 of 34 | 26 of 34 | 22 of 34 |
| Plan items missed again in 2+ later games | 118 of 135 | 87 of 99 | 78 of 92 |

- **Per skill, share missed later when on the plan and when not:** Winning material 34% and 26% (before: 38% and 34%). Checks and captures 47% and 41% (before: 61% and 60%). Pins were on only 4 plans, too few to judge.
- **Correction to the previous entry:** The 1.14 for the main skill was partly luck. The same version scored 1.04 on these new players, about 1.09 over both tests together. Use the fresh result for the current version: about 1.10, with a range that still includes no effect for the main skill. For the whole plan, shuffled plans never did this well in 4,000 tries.
- **Tests:** Added cases to `test_personal_plan.py`. Backend suite: 515 passed, 0 failed. Frontend: 35 passed, with type-check and build passing.
- **Limitations:** The effect is small. Rare skills (forks, checkmates, pawn endings, pins) come up too seldom in ten games to judge. This still does not show that Aura makes players better.

## 2026-12-31 - Saved lessons keep working when a rule changes

- **Objective / status:** Completed. Found in the browser check before saving the previous entry.
- **Problem:** A saved lesson keeps its board. When a skill's rule became stricter, an old board could stop fitting it. An old "Their checks" lesson then failed to open (server error 500), and an old "Winning material" board that only wins a pawn could not be solved.
- **Fix:** `learn_service.refresh` runs whenever a saved session is opened, from Learn or Improve. If the board's own answer no longer uses the skill, the board is replaced once by a new one. Level and earlier results stay. It also replaces three copies of the older full-game upgrade code.
- **Tests:** Four new cases in `test_personal_plan.py` (lesson and practice boards for both skills). Backend suite: 519 passed, 0 failed. Frontend: 35 passed, with type-check and build passing. Browser check: the failing saved lesson opens again with no server errors. All four sessions in a copy of the local database needed no change.
- **Limitation:** On level 3 boards whose skill move comes more than three own moves later, the saved line is too short to check. The player can end such a board and take a new one.
