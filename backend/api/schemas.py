from pydantic import BaseModel, Field
from typing import List, Optional


class AnalyzeMoveRequest(BaseModel):
    fen: str = Field(..., description="The FEN position before the player's move.")
    move: str = Field(..., description="The player's move in SAN notation (e.g., 'a3').")
    difficulty: str = Field("intermediate", description="The coaching profile/style (beginner, intermediate, advanced).")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized coaching.")


class AnalysisDetail(BaseModel):
    fen_before: str
    fen_after: str
    player_color: str
    player_move: str
    best_move: str
    evaluation_before_cp: int
    evaluation_after_cp: int
    centipawn_loss: int
    classification: str
    best_line: List[str]
    played_move_line: List[str]


class CoachingDetail(BaseModel):
    move_assessment: str
    summary: str
    why_played_move_is_weaker: str
    why_best_move_is_better: str
    key_concept: str
    practical_advice: str
    confidence_note: str
    validation_passed: bool = Field(default=True, description="Indicates whether the explanation passed grounding validation.")
    validation_attempts: int = Field(default=1, description="Number of attempts taken to generate a valid explanation.")
    validation_issues: List[str] = Field(default=[], description="List of issues identified during validation if it failed.")


class AnalyzeMoveResponse(BaseModel):
    analysis: AnalysisDetail
    coaching: CoachingDetail


class GameReviewRequest(BaseModel):
    pgn: str = Field(None, description="The raw PGN game string to analyze.")
    moves: List[str] = Field(None, description="Alternatively, a list of moves in SAN format.")
    difficulty: str = Field("intermediate", description="The coaching profile/style (beginner, intermediate, advanced).")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized coaching.")


class GameReviewMoveDetail(BaseModel):
    move_number: int
    player_color: str
    player_move: str
    best_move: str
    evaluation_before_cp: int
    evaluation_after_cp: int
    centipawn_loss: int
    classification: str
    best_line: List[str]
    played_move_line: List[str]
    fen_before: str
    fen_after: str


class GameReviewSummaryDetail(BaseModel):
    move_number: int
    player_color: str
    played_move: str
    best_move: str
    centipawn_loss: int
    classification: str


class TurningPointDetail(BaseModel):
    move_number: int
    played_move: str
    best_move: str
    evaluation_before: int
    evaluation_after: int
    centipawn_loss: int
    why_it_changed_the_game: str
    better_continuation: str
    practical_lesson: str


class GameReviewResponse(BaseModel):
    opening_summary: str
    middlegame_summary: str
    endgame_summary: str
    overall_accuracy: float
    average_centipawn_loss: float
    best_move: GameReviewSummaryDetail = None
    worst_move: GameReviewSummaryDetail = None
    overall_advice: str
    moves_analysis: List[GameReviewMoveDetail]
    turning_points: List[TurningPointDetail]


class ChatMessage(BaseModel):
    role: str = Field(..., description="The role of the message sender ('user' or 'assistant').")
    content: str = Field(..., description="The message content.")


class TrainingChatRequest(BaseModel):
    fen: str = Field(..., description="The current board FEN position in Training Mode.")
    message: str = Field(..., description="The user's latest follow-up question.")
    history: List[ChatMessage] = Field(default=[], description="The list of previous messages in this session.")
    difficulty: str = Field("intermediate", description="The active coaching profile/style.")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized coaching.")


class TrainingChatResponseSchema(BaseModel):
    answer: str
    confidence_note: str
    what_if_move: Optional[str] = None
    what_if_analysis: Optional[dict] = None
    coach_move: Optional[str] = None
    validation_passed: bool
    validation_attempts: int


class LearningExplainRequest(BaseModel):
    fen: str = Field(..., description="The current board FEN position to explain all legal moves.")
    difficulty: str = Field("intermediate", description="The active coaching profile/style.")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized learning context.")


class CandidateMoveExplanation(BaseModel):
    rank: int
    move_san: str
    evaluation_cp: int
    classification: str
    strategic_objective: str
    pros: List[str]
    cons: List[str]
    pv_san: List[str]


class LearningExplainResponse(BaseModel):
    fen: str
    player_color: str
    best_move: str
    candidate_moves: List[CandidateMoveExplanation]
    overall_position_summary: str
    coaching_tip: str

from coaching.demonstration_models import DemonstrationStatus

class DemonstrationResponse(BaseModel):
    demonstration_id: str
    player_id: str
    original_fen: str
    current_fen: str
    original_move_number: Optional[int] = None
    demonstration_moves: List[str]
    current_move_index: int
    status: DemonstrationStatus
    trigger_event: Optional[str]
    trigger_skill: Optional[str]
    explanation: Optional[str]
    retry_move: Optional[str] = None
    retry_avoided_original_error: Optional[bool] = None

class DemonstrationMoveRequest(BaseModel):
    move: str = Field(..., description="The move in SAN notation to play in the demonstration.")

class DemonstrationRewindRequest(BaseModel):
    rewind_to_beginning: bool = Field(False, description="If true, rewinds to the original position. Else rewinds one move.")

class DemonstrationRetryRequest(BaseModel):
    move: str = Field(..., description="The retry move in SAN notation.")
    original_bad_move: Optional[str] = Field(None, description="The original bad move to compare against, if applicable.")


class StartMatchObservationRequest(BaseModel):
    player_id: str = Field(..., description="The player ID starting the match.")
    match_id: Optional[str] = Field(None, description="Optional custom match ID.")


class RecordMatchEventRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The type of chess event observed.")
    severity: str = Field("INFO", description="The severity level of the event.")
    move: str = Field("", description="The move played.")
    skill_id: Optional[str] = Field(None, description="The associated skill ID.")
    fen_before: Optional[str] = Field(None, description="The board FEN position before the move.")


class CreateOpportunityRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The type of chess event observed.")
    severity: str = Field("INFO", description="The severity level of the event.")
    move: str = Field("", description="The move played.")
    fen_before: Optional[str] = Field(None, description="The FEN position before move.")
    skill_id: Optional[str] = Field(None, description="The explicit skill ID if known.")
    match_id: Optional[str] = Field(None, description="Optional match ID.")
    game_id: Optional[str] = Field(None, description="Optional game ID.")
    expected_behavior: Optional[str] = Field(None, description="Description of expected behavior.")
    outcome: str = Field("UNKNOWN", description="Initial outcome: CORRECT, MISSED, PARTIAL, UNKNOWN.")
    metadata: Optional[dict] = Field(None, description="Additional context metadata.")


class ResolveOpportunityRequest(BaseModel):
    outcome: str = Field(..., description="Resolved outcome: CORRECT, MISSED, PARTIAL, UNKNOWN.")
    player_move: Optional[str] = Field(None, description="Optional updated player move.")
    expected_behavior: Optional[str] = Field(None, description="Optional expected behavior description.")


class RecordInterventionEvidenceRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The chess event type.")
    severity: str = Field("INFO", description="The severity level.")
    coach_action: str = Field(..., description="The coach action: OBSERVE, QUESTION, HINT, DEMONSTRATE, EXPLAIN.")
    intervention_reason: Optional[str] = Field(None, description="Reason for intervention.")
    intervention_occurred: bool = Field(False, description="Whether intervention occurred.")
    gemini_called: bool = Field(False, description="Whether Gemini was called.")
    demonstration_created: bool = Field(False, description="Whether demonstration was created.")
    opportunity_id: Optional[str] = Field(None, description="Associated opportunity ID.")
    skill_id: Optional[str] = Field(None, description="Associated skill ID.")
    match_id: Optional[str] = Field(None, description="Optional match ID.")
    game_id: Optional[str] = Field(None, description="Optional game ID.")
    player_response: str = Field("NO_RESPONSE", description="Player response state.")
    retry_attempted: bool = Field(False, description="Whether retry was attempted.")
    retry_successful: Optional[bool] = Field(None, description="Whether retry was successful.")
    original_error_avoided: Optional[bool] = Field(None, description="Whether original error was avoided.")
    metadata: Optional[dict] = Field(None, description="Additional context metadata.")


class AnalyzeHypothesesRequest(BaseModel):
    player_id: str = Field(..., description="The player ID to analyze hypotheses for.")


class AnalyzeAdaptationRequest(BaseModel):
    player_id: str = Field(..., description="The player ID to evaluate adaptation for.")
    coaching: CoachingDetail


class GameReviewRequest(BaseModel):
    pgn: str = Field(None, description="The raw PGN game string to analyze.")
    moves: List[str] = Field(None, description="Alternatively, a list of moves in SAN format.")
    difficulty: str = Field("intermediate", description="The coaching profile/style (beginner, intermediate, advanced).")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized coaching.")


class GameReviewMoveDetail(BaseModel):
    move_number: int
    player_color: str
    player_move: str
    best_move: str
    evaluation_before_cp: int
    evaluation_after_cp: int
    centipawn_loss: int
    classification: str
    best_line: List[str]
    played_move_line: List[str]
    fen_before: str
    fen_after: str


class GameReviewSummaryDetail(BaseModel):
    move_number: int
    player_color: str
    played_move: str
    best_move: str
    centipawn_loss: int
    classification: str


class TurningPointDetail(BaseModel):
    move_number: int
    played_move: str
    best_move: str
    evaluation_before: int
    evaluation_after: int
    centipawn_loss: int
    why_it_changed_the_game: str
    better_continuation: str
    practical_lesson: str


class GameReviewResponse(BaseModel):
    opening_summary: str
    middlegame_summary: str
    endgame_summary: str
    overall_accuracy: float
    average_centipawn_loss: float
    best_move: GameReviewSummaryDetail = None
    worst_move: GameReviewSummaryDetail = None
    overall_advice: str
    moves_analysis: List[GameReviewMoveDetail]
    turning_points: List[TurningPointDetail]


class ChatMessage(BaseModel):
    role: str = Field(..., description="The role of the message sender ('user' or 'assistant').")
    content: str = Field(..., description="The message content.")


class TrainingChatRequest(BaseModel):
    fen: str = Field(..., description="The current board FEN position in Training Mode.")
    message: str = Field(..., description="The user's latest follow-up question.")
    history: List[ChatMessage] = Field(default=[], description="The list of previous messages in this session.")
    difficulty: str = Field("intermediate", description="The active coaching profile/style.")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized coaching.")


class TrainingChatResponseSchema(BaseModel):
    answer: str
    confidence_note: str
    what_if_move: Optional[str] = None
    what_if_analysis: Optional[dict] = None
    coach_move: Optional[str] = None
    validation_passed: bool
    validation_attempts: int


class LearningExplainRequest(BaseModel):
    fen: str = Field(..., description="The current board FEN position to explain all legal moves.")
    difficulty: str = Field("intermediate", description="The active coaching profile/style.")
    user_id: Optional[str] = Field("default_user", description="The user ID for personalized learning context.")


class CandidateMoveExplanation(BaseModel):
    rank: int
    move_san: str
    evaluation_cp: int
    classification: str
    strategic_objective: str
    pros: List[str]
    cons: List[str]
    pv_san: List[str]


class LearningExplainResponse(BaseModel):
    fen: str
    player_color: str
    best_move: str
    candidate_moves: List[CandidateMoveExplanation]
    overall_position_summary: str
    coaching_tip: str

from coaching.demonstration_models import DemonstrationStatus

class DemonstrationResponse(BaseModel):
    demonstration_id: str
    player_id: str
    original_fen: str
    current_fen: str
    original_move_number: Optional[int] = None
    demonstration_moves: List[str]
    current_move_index: int
    status: DemonstrationStatus
    trigger_event: Optional[str]
    trigger_skill: Optional[str]
    explanation: Optional[str]
    retry_move: Optional[str] = None
    retry_avoided_original_error: Optional[bool] = None

class DemonstrationMoveRequest(BaseModel):
    move: str = Field(..., description="The move in SAN notation to play in the demonstration.")

class DemonstrationRewindRequest(BaseModel):
    rewind_to_beginning: bool = Field(False, description="If true, rewinds to the original position. Else rewinds one move.")

class DemonstrationRetryRequest(BaseModel):
    move: str = Field(..., description="The retry move in SAN notation.")
    original_bad_move: Optional[str] = Field(None, description="The original bad move to compare against, if applicable.")


class StartMatchObservationRequest(BaseModel):
    player_id: str = Field(..., description="The player ID starting the match.")
    match_id: Optional[str] = Field(None, description="Optional custom match ID.")


class RecordMatchEventRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The type of chess event observed.")
    severity: str = Field("INFO", description="The severity level of the event.")
    move: str = Field("", description="The move played.")
    skill_id: Optional[str] = Field(None, description="The associated skill ID.")
    fen_before: Optional[str] = Field(None, description="The board FEN position before the move.")


class CreateOpportunityRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The type of chess event observed.")
    severity: str = Field("INFO", description="The severity level of the event.")
    move: str = Field("", description="The move played.")
    fen_before: Optional[str] = Field(None, description="The FEN position before move.")
    skill_id: Optional[str] = Field(None, description="The explicit skill ID if known.")
    match_id: Optional[str] = Field(None, description="Optional match ID.")
    game_id: Optional[str] = Field(None, description="Optional game ID.")
    expected_behavior: Optional[str] = Field(None, description="Description of expected behavior.")
    outcome: str = Field("UNKNOWN", description="Initial outcome: CORRECT, MISSED, PARTIAL, UNKNOWN.")
    metadata: Optional[dict] = Field(None, description="Additional context metadata.")


class ResolveOpportunityRequest(BaseModel):
    outcome: str = Field(..., description="Resolved outcome: CORRECT, MISSED, PARTIAL, UNKNOWN.")
    player_move: Optional[str] = Field(None, description="Optional updated player move.")
    expected_behavior: Optional[str] = Field(None, description="Optional expected behavior description.")


class RecordInterventionEvidenceRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    event_type: str = Field(..., description="The chess event type.")
    severity: str = Field("INFO", description="The severity level.")
    coach_action: str = Field(..., description="The coach action: OBSERVE, QUESTION, HINT, DEMONSTRATE, EXPLAIN.")
    intervention_reason: Optional[str] = Field(None, description="Reason for intervention.")
    intervention_occurred: bool = Field(False, description="Whether intervention occurred.")
    gemini_called: bool = Field(False, description="Whether Gemini was called.")
    demonstration_created: bool = Field(False, description="Whether demonstration was created.")
    opportunity_id: Optional[str] = Field(None, description="Associated opportunity ID.")
    skill_id: Optional[str] = Field(None, description="Associated skill ID.")
    match_id: Optional[str] = Field(None, description="Optional match ID.")
    game_id: Optional[str] = Field(None, description="Optional game ID.")
    player_response: str = Field("NO_RESPONSE", description="Player response state.")
    retry_attempted: bool = Field(False, description="Whether retry was attempted.")
    retry_successful: Optional[bool] = Field(None, description="Whether retry was successful.")
    original_error_avoided: Optional[bool] = Field(None, description="Whether original error was avoided.")
    metadata: Optional[dict] = Field(None, description="Additional context metadata.")


class AnalyzeHypothesesRequest(BaseModel):
    player_id: str = Field(..., description="The player ID to analyze hypotheses for.")


class AnalyzeAdaptationRequest(BaseModel):
    player_id: str = Field(..., description="The player ID to evaluate adaptation for.")
    skill_id: Optional[str] = Field(None, description="Optional skill ID context.")
    game_mode: str = Field("GUIDED_TRAINING", description="Game mode context.")
    current_coach_decision: Optional[dict] = Field(None, description="Current CoachBrain decision.")


class OrchestrationRequest(BaseModel):
    player_id: str = Field(..., description="The player ID.")
    session_id: Optional[str] = Field(None, description="Optional session ID.")
    game_mode: str = Field("GUIDED_TRAINING", description="The game mode.")
    current_fen: Optional[str] = Field(None, description="Current FEN position.")
    move_san: Optional[str] = Field(None, description="The move in SAN.")
    event_type: Optional[str] = Field(None, description="Chess event type.")
    severity: Optional[str] = Field(None, description="Event severity.")
    coach_decision: Optional[dict] = Field(None, description="Current CoachBrain decision.")


class ExecutionRequest(BaseModel):
    execution_id: Optional[str] = Field(None, description="Optional execution ID.")
    player_id: str = Field(..., description="Player ID.")
    session_id: str = Field(..., description="Session ID.")
    plan: dict = Field(..., description="The Phase 11 CoachingPlan.")
    current_fen: Optional[str] = Field(None, description="Current FEN position.")
    move_san: Optional[str] = Field(None, description="The move in SAN.")


class CreateSessionRequest(BaseModel):
    player_id: str = Field(..., description="Player ID.")
    session_id: Optional[str] = Field(None, description="Optional session ID.")
    game_mode: str = Field("GUIDED_TRAINING", description="Game mode.")
    initial_objective_skill: Optional[str] = Field(None, description="Optional initial objective skill.")
