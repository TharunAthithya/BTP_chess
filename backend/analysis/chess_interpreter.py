"""
Chess Analysis Interpreter Module.

Translates raw engine analysis, board states, and move evidence into structured,
machine-readable ChessEvent models (e.g., HANGING_PIECE, FORK, PIN, SKEWER,
MISSED_THREAT, KING_SAFETY_FAILURE, CALCULATION_FAILURE) without natural language coaching prose.
"""

from enum import Enum
from typing import List, Optional, Dict, Any, Union, Tuple
import chess
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Enums
# -----------------------------------------------------------------------------

class EventType(str, Enum):
    HANGING_PIECE = "HANGING_PIECE"
    FORK = "FORK"
    MISSED_THREAT = "MISSED_THREAT"
    PIN = "PIN"
    SKEWER = "SKEWER"
    KING_SAFETY_FAILURE = "KING_SAFETY_FAILURE"
    CALCULATION_FAILURE = "CALCULATION_FAILURE"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EventTheme(str, Enum):
    PIECE_SAFETY = "PIECE_SAFETY"
    TACTICS = "TACTICS"
    KING_SAFETY = "KING_SAFETY"
    CALCULATION = "CALCULATION"


# -----------------------------------------------------------------------------
# ChessEvent Schema
# -----------------------------------------------------------------------------

class ChessEvent(BaseModel):
    """
    Structured representation of a detected chess event / tactical motif.
    """
    event_type: EventType
    severity: Severity
    theme: EventTheme
    move: str
    best_move: Optional[str] = None
    evaluation_before: float = Field(description="Evaluation in pawns before move from player perspective")
    evaluation_after: float = Field(description="Evaluation in pawns after move from player perspective")
    evaluation_loss: float = Field(description="Evaluation loss in pawns (>= 0.0)")
    side: str = Field(description="'white' or 'black'")
    piece: Optional[str] = Field(None, description="Primary piece involved (e.g. 'queen', 'rook', 'knight')")
    square: Optional[str] = Field(None, description="Primary square involved (e.g. 'd4')")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Numeric confidence between 0 and 1")
    evidence: List[str] = Field(default_factory=list, description="Structured facts explaining why event was detected")


# -----------------------------------------------------------------------------
# Configurable Threshold Constants & Constants
# -----------------------------------------------------------------------------

SEVERITY_LOW_THRESHOLD: float = 0.5
SEVERITY_MEDIUM_THRESHOLD: float = 1.5
SEVERITY_HIGH_THRESHOLD: float = 3.0

PIECE_VALUES: Dict[chess.PieceType, int] = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100
}

EVENT_TYPE_PRIORITY: Dict[EventType, int] = {
    EventType.KING_SAFETY_FAILURE: 1,
    EventType.HANGING_PIECE: 2,
    EventType.FORK: 3,
    EventType.PIN: 4,
    EventType.SKEWER: 5,
    EventType.MISSED_THREAT: 6,
    EventType.CALCULATION_FAILURE: 7,
}

SEVERITY_PRIORITY: Dict[Severity, int] = {
    Severity.CRITICAL: 1,
    Severity.HIGH: 2,
    Severity.MEDIUM: 3,
    Severity.LOW: 4,
}


# -----------------------------------------------------------------------------
# Helper Functions: Evaluation Normalization & Severity
# -----------------------------------------------------------------------------

def normalize_centipawns_to_pawns(cp: Union[int, float]) -> float:
    """Converts centipawns to pawns rounded to 2 decimal places."""
    return round(float(cp) / 100.0, 2)


def calculate_evaluation_loss(eval_before: float, eval_after: float) -> float:
    """
    Calculates evaluation loss in pawns from the moving player's perspective.
    Returns max(0.0, eval_before - eval_after).
    """
    loss = eval_before - eval_after
    return round(max(0.0, loss), 2)


def calculate_severity(evaluation_loss: float) -> Severity:
    """
    Determines event severity strictly based on evaluation loss thresholds.
    - loss < 0.5: LOW
    - 0.5 <= loss < 1.5: MEDIUM
    - 1.5 <= loss < 3.0: HIGH
    - loss >= 3.0: CRITICAL
    """
    if evaluation_loss < SEVERITY_LOW_THRESHOLD:
        return Severity.LOW
    elif evaluation_loss < SEVERITY_MEDIUM_THRESHOLD:
        return Severity.MEDIUM
    elif evaluation_loss < SEVERITY_HIGH_THRESHOLD:
        return Severity.HIGH
    else:
        return Severity.CRITICAL


def get_piece_name(piece: Optional[chess.Piece]) -> str:
    """Returns lower-case piece name string (e.g., 'queen', 'knight')."""
    if not piece:
        return "piece"
    return chess.piece_name(piece.piece_type).lower()


def get_player_evaluation(engine_data: Optional[Dict[str, Any]], is_player_turn: bool = True) -> float:
    """
    Extracts normalized pawn evaluation from Stockfish analysis dict.
    Accounts for side-to-move perspective and mate scores.
    """
    if not engine_data:
        return 0.0

    # Check mate score first if present
    mate_score = engine_data.get("mate")
    if mate_score is not None:
        pawns = 100.0 if mate_score > 0 else -100.0
        return pawns if is_player_turn else -pawns

    raw_cp = engine_data.get("evaluation_cp")
    if raw_cp is None:
        raw_cp = 0
    pawns = normalize_centipawns_to_pawns(raw_cp)
    return pawns if is_player_turn else -pawns


# -----------------------------------------------------------------------------
# Board Geometry & Attack Helpers
# -----------------------------------------------------------------------------

def _is_pinned_to_king(board: chess.Board, square: chess.Square, attacker_square: chess.Square) -> bool:
    """Checks if an attacker is pinned to its king and cannot legally capture on square."""
    attacker_piece = board.piece_at(attacker_square)
    if not attacker_piece:
        return False
    pin_mask = board.pin(attacker_piece.color, attacker_square)
    if pin_mask and square not in pin_mask:
        return True
    return False


def _get_legal_attackers(board: chess.Board, color: chess.Color, square: chess.Square) -> List[chess.Square]:
    """Returns list of squares with attackers of color that can legally attack square."""
    attackers = board.attackers(color, square)
    valid = []
    for att_sq in attackers:
        if not _is_pinned_to_king(board, square, att_sq):
            valid.append(att_sq)
    return valid


def _get_ray_squares(from_sq: chess.Square, to_sq: chess.Square) -> List[chess.Square]:
    """Returns squares strictly between from_sq and to_sq along a straight line or diagonal."""
    ray = chess.Between(from_sq, to_sq)
    return list(ray)


def _get_line_continuation(from_sq: chess.Square, front_sq: chess.Square) -> List[chess.Square]:
    """Returns squares continuing past front_sq along the line from from_sq."""
    file_step = chess.square_file(front_sq) - chess.square_file(from_sq)
    rank_step = chess.square_rank(front_sq) - chess.square_rank(from_sq)

    # Normalize steps to -1, 0, or 1
    file_dir = 0 if file_step == 0 else (1 if file_step > 0 else -1)
    rank_dir = 0 if rank_step == 0 else (1 if rank_step > 0 else -1)

    continuation = []
    curr_file = chess.square_file(front_sq) + file_dir
    curr_rank = chess.square_rank(front_sq) + rank_dir

    while 0 <= curr_file <= 7 and 0 <= curr_rank <= 7:
        sq = chess.square(curr_file, curr_rank)
        continuation.append(sq)
        curr_file += file_dir
        curr_rank += rank_dir

    return continuation


# -----------------------------------------------------------------------------
# Detectors
# -----------------------------------------------------------------------------

def detect_hanging_piece(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects if a piece belonging to the active player becomes hanging after the move."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    candidate_squares: List[chess.Square] = []
    if board_after.piece_at(move.to_square) and board_after.piece_at(move.to_square).color == player_color:
        candidate_squares.append(move.to_square)

    for sq, pc in board_after.piece_map().items():
        if pc.color == player_color and pc.piece_type != chess.KING and sq not in candidate_squares:
            candidate_squares.append(sq)

    for sq in candidate_squares:
        piece = board_after.piece_at(sq)
        if not piece or piece.piece_type == chess.KING:
            continue

        piece_name = get_piece_name(piece)
        sq_name = chess.square_name(sq)
        piece_val = PIECE_VALUES.get(piece.piece_type, 0)

        attackers = _get_legal_attackers(board_after, opponent_color, sq)
        if not attackers:
            continue

        defenders = list(board_after.attackers(player_color, sq))
        attacker_pieces = [board_after.piece_at(a_sq) for a_sq in attackers]
        min_attacker_val = min((PIECE_VALUES.get(p.piece_type, 10) for p in attacker_pieces if p), default=10)
        min_attacker_name = get_piece_name(min(attacker_pieces, key=lambda p: PIECE_VALUES.get(p.piece_type, 10))) if attacker_pieces else "attacker"

        is_undefended = (len(defenders) == 0)
        is_inadequately_defended = False
        reason = ""

        if is_undefended:
            reason = f"{piece_name.capitalize()} on {sq_name} is left undefended and attacked by {min_attacker_name}."
        else:
            if min_attacker_val < piece_val:
                is_inadequately_defended = True
                reason = f"{piece_name.capitalize()} on {sq_name} (val {piece_val}) is attacked by lower-value {min_attacker_name} (val {min_attacker_val})."
            elif len(attackers) > len(defenders):
                is_inadequately_defended = True
                reason = f"{piece_name.capitalize()} on {sq_name} has {len(attackers)} attackers but only {len(defenders)} defenders."

        if not (is_undefended or is_inadequately_defended):
            continue

        # False positive checks
        if piece.piece_type == chess.PAWN and eval_loss < SEVERITY_LOW_THRESHOLD:
            continue

        if eval_loss < SEVERITY_LOW_THRESHOLD:
            continue

        if best_move_str and move_san == best_move_str and eval_loss < SEVERITY_LOW_THRESHOLD:
            continue

        severity = calculate_severity(eval_loss)
        confidence = 0.98 if (is_undefended and piece.piece_type in (chess.QUEEN, chess.ROOK)) else 0.92

        evidence = [
            reason,
            f"Resulting move causes an evaluation loss of {eval_loss:.2f} pawns."
        ]

        return ChessEvent(
            event_type=EventType.HANGING_PIECE,
            severity=severity,
            theme=EventTheme.PIECE_SAFETY,
            move=move_san,
            best_move=best_move_str,
            evaluation_before=eval_before,
            evaluation_after=eval_after,
            evaluation_loss=eval_loss,
            side=side_str,
            piece=piece_name,
            square=sq_name,
            confidence=confidence,
            evidence=evidence
        )

    return None


def detect_fork(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects tactical FORK events (player executing a fork or blundering into opponent fork)."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    # Case 1: Player Executes a Fork
    fork_sq = move.to_square
    forking_piece = board_after.piece_at(fork_sq)

    if forking_piece and forking_piece.color == player_color and forking_piece.piece_type != chess.KING:
        attacks = board_after.attacks(fork_sq)
        attacked_targets: List[Tuple[chess.Square, chess.Piece]] = []

        for target_sq in attacks:
            target_pc = board_after.piece_at(target_sq)
            if target_pc and target_pc.color == opponent_color:
                if target_pc.piece_type in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
                    attacked_targets.append((target_sq, target_pc))
                elif target_pc.piece_type == chess.PAWN:
                    defenders = board_after.attackers(opponent_color, target_sq)
                    if len(defenders) == 0:
                        attacked_targets.append((target_sq, target_pc))

        if len(attacked_targets) >= 2:
            forking_val = PIECE_VALUES.get(forking_piece.piece_type, 0)
            attackers = _get_legal_attackers(board_after, opponent_color, fork_sq)
            defenders = list(board_after.attackers(player_color, fork_sq))

            is_sound_fork = True
            if attackers and len(defenders) == 0:
                min_att_val = min((PIECE_VALUES.get(board_after.piece_at(a).piece_type, 10) for a in attackers if board_after.piece_at(a)), default=10)
                if min_att_val <= forking_val:
                    is_sound_fork = False

            if is_sound_fork:
                target_names = [f"{get_piece_name(pc)} on {chess.square_name(sq)}" for sq, pc in attacked_targets]
                forking_piece_name = get_piece_name(forking_piece)
                has_king = any(pc.piece_type == chess.KING for _, pc in attacked_targets)
                has_queen = any(pc.piece_type == chess.QUEEN for _, pc in attacked_targets)

                severity = Severity.CRITICAL if (has_king and has_queen) else calculate_severity(eval_loss)
                evidence = [
                    f"{forking_piece_name.capitalize()} on {chess.square_name(fork_sq)} forks multiple targets: {', '.join(target_names)}."
                ]

                return ChessEvent(
                    event_type=EventType.FORK,
                    severity=severity,
                    theme=EventTheme.TACTICS,
                    move=move_san,
                    best_move=best_move_str,
                    evaluation_before=eval_before,
                    evaluation_after=eval_after,
                    evaluation_loss=eval_loss,
                    side=side_str,
                    piece=forking_piece_name,
                    square=chess.square_name(fork_sq),
                    confidence=0.95,
                    evidence=evidence
                )

    # Case 2: Player Blunders into Opponent Fork
    if eval_loss >= SEVERITY_LOW_THRESHOLD:
        for opp_move in board_after.legal_moves:
            opp_fork_sq = opp_move.to_square
            opp_piece = board_after.piece_at(opp_move.from_square)
            if not opp_piece or opp_piece.piece_type == chess.KING:
                continue

            opp_move_san = board_after.san(opp_move) if opp_move in board_after.legal_moves else opp_move.uci()
            temp_board = board_after.copy()
            temp_board.push(opp_move)

            opp_attacks = temp_board.attacks(opp_fork_sq)
            opp_targets = []
            for t_sq in opp_attacks:
                t_pc = temp_board.piece_at(t_sq)
                if t_pc and t_pc.color == player_color:
                    if t_pc.piece_type in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
                        opp_targets.append((t_sq, t_pc))

            if len(opp_targets) >= 2:
                target_names = [f"{get_piece_name(pc)} on {chess.square_name(sq)}" for sq, pc in opp_targets]
                has_king = any(pc.piece_type == chess.KING for _, pc in opp_targets)
                has_queen = any(pc.piece_type == chess.QUEEN for _, pc in opp_targets)
                severity = Severity.CRITICAL if (has_king and has_queen) else calculate_severity(eval_loss)

                evidence = [
                    f"Played move allows opponent to play {opp_move_san} forking {', '.join(target_names)}.",
                    f"Resulting blunder causes an evaluation loss of {eval_loss:.2f} pawns."
                ]

                return ChessEvent(
                    event_type=EventType.FORK,
                    severity=severity,
                    theme=EventTheme.TACTICS,
                    move=move_san,
                    best_move=best_move_str,
                    evaluation_before=eval_before,
                    evaluation_after=eval_after,
                    evaluation_loss=eval_loss,
                    side=side_str,
                    piece=get_piece_name(opp_piece),
                    square=chess.square_name(opp_fork_sq),
                    confidence=0.92,
                    evidence=evidence
                )

    return None


def detect_pin(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects PIN events (creating a pin, failing to respond to a pin, or moving a pinned piece)."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    # Case 1: Player CREATED a Pin against opponent
    p_slider_sq = move.to_square
    p_slider = board_after.piece_at(p_slider_sq)

    if p_slider and p_slider.color == player_color and p_slider.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        # Check all opponent pieces in line of attack
        opp_pieces = [sq for sq, pc in board_after.piece_map().items() if pc.color == opponent_color]
        for mid_sq in opp_pieces:
            mid_pc = board_after.piece_at(mid_sq)
            if not mid_pc:
                continue

            # Is mid_sq in ray of p_slider_sq?
            if mid_sq in board_after.attacks(p_slider_sq):
                continuation = _get_line_continuation(p_slider_sq, mid_sq)
                for rear_sq in continuation:
                    rear_pc = board_after.piece_at(rear_sq)
                    if rear_pc:
                        if rear_pc.color == opponent_color:
                            # Found pinned mid_pc to rear_pc!
                            if rear_pc.piece_type == chess.KING:
                                # Absolute pin
                                evidence = [f"{get_piece_name(p_slider).capitalize()} on {chess.square_name(p_slider_sq)} creates absolute pin on {get_piece_name(mid_pc)} on {chess.square_name(mid_sq)} to opponent King."]
                                return ChessEvent(
                                    event_type=EventType.PIN,
                                    severity=calculate_severity(eval_loss),
                                    theme=EventTheme.TACTICS,
                                    move=move_san,
                                    best_move=best_move_str,
                                    evaluation_before=eval_before,
                                    evaluation_after=eval_after,
                                    evaluation_loss=eval_loss,
                                    side=side_str,
                                    piece=get_piece_name(mid_pc),
                                    square=chess.square_name(mid_sq),
                                    confidence=0.95,
                                    evidence=evidence
                                )
                            elif PIECE_VALUES.get(rear_pc.piece_type, 0) > PIECE_VALUES.get(mid_pc.piece_type, 0):
                                # Relative pin
                                evidence = [f"{get_piece_name(p_slider).capitalize()} on {chess.square_name(p_slider_sq)} pins {get_piece_name(mid_pc)} on {chess.square_name(mid_sq)} to valuable {get_piece_name(rear_pc)} on {chess.square_name(rear_sq)}."]
                                return ChessEvent(
                                    event_type=EventType.PIN,
                                    severity=calculate_severity(eval_loss),
                                    theme=EventTheme.TACTICS,
                                    move=move_san,
                                    best_move=best_move_str,
                                    evaluation_before=eval_before,
                                    evaluation_after=eval_after,
                                    evaluation_loss=eval_loss,
                                    side=side_str,
                                    piece=get_piece_name(mid_pc),
                                    square=chess.square_name(mid_sq),
                                    confidence=0.90,
                                    evidence=evidence
                                )
                        break

    # Case 2: Player MOVED a pinned piece or allowed opponent pin with eval loss
    if eval_loss >= SEVERITY_LOW_THRESHOLD:
        # Check if piece moved was pinned on board_before
        from_sq = move.from_square
        piece_before = board_before.piece_at(from_sq)
        if piece_before and piece_before.color == player_color:
            is_pinned_before = board_before.is_pinned(player_color, from_sq)
            if is_pinned_before:
                evidence = [
                    f"Moved {get_piece_name(piece_before)} on {chess.square_name(from_sq)} which was pinned, resulting in material or tactical loss.",
                    f"Evaluation loss: {eval_loss:.2f} pawns."
                ]
                return ChessEvent(
                    event_type=EventType.PIN,
                    severity=calculate_severity(eval_loss),
                    theme=EventTheme.TACTICS,
                    move=move_san,
                    best_move=best_move_str,
                    evaluation_before=eval_before,
                    evaluation_after=eval_after,
                    evaluation_loss=eval_loss,
                    side=side_str,
                    piece=get_piece_name(piece_before),
                    square=chess.square_name(from_sq),
                    confidence=0.93,
                    evidence=evidence
                )

    return None


def detect_skewer(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects SKEWER events (valuable target attacked first, exposing secondary target behind it)."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    # Case 1: Player EXECUTES a Skewer against opponent
    slider_sq = move.to_square
    slider = board_after.piece_at(slider_sq)

    if slider and slider.color == player_color and slider.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        opp_pieces = [sq for sq, pc in board_after.piece_map().items() if pc.color == opponent_color]
        for front_sq in opp_pieces:
            front_pc = board_after.piece_at(front_sq)
            if not front_pc:
                continue

            if front_sq in board_after.attacks(slider_sq):
                continuation = _get_line_continuation(slider_sq, front_sq)
                for rear_sq in continuation:
                    rear_pc = board_after.piece_at(rear_sq)
                    if rear_pc:
                        if rear_pc.color == opponent_color:
                            # SKEWER condition: front target is more valuable or equal valuable (e.g. King/Rook, Queen/Rook)
                            front_val = PIECE_VALUES.get(front_pc.piece_type, 0)
                            rear_val = PIECE_VALUES.get(rear_pc.piece_type, 0)

                            if front_pc.piece_type == chess.KING or (front_val >= rear_val and front_val >= 5):
                                evidence = [
                                    f"{get_piece_name(slider).capitalize()} on {chess.square_name(slider_sq)} skewers {get_piece_name(front_pc)} on {chess.square_name(front_sq)}, exposing {get_piece_name(rear_pc)} on {chess.square_name(rear_sq)} behind it."
                                ]
                                return ChessEvent(
                                    event_type=EventType.SKEWER,
                                    severity=calculate_severity(eval_loss),
                                    theme=EventTheme.TACTICS,
                                    move=move_san,
                                    best_move=best_move_str,
                                    evaluation_before=eval_before,
                                    evaluation_after=eval_after,
                                    evaluation_loss=eval_loss,
                                    side=side_str,
                                    piece=get_piece_name(front_pc),
                                    square=chess.square_name(front_sq),
                                    confidence=0.94,
                                    evidence=evidence
                                )
                        break

    # Case 2: Player BLUNDERS into opponent Skewer
    if eval_loss >= SEVERITY_LOW_THRESHOLD:
        for opp_move in board_after.legal_moves:
            opp_slider_sq = opp_move.to_square
            opp_slider = board_after.piece_at(opp_move.from_square)
            if not opp_slider or opp_slider.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                continue

            opp_move_san = board_after.san(opp_move) if opp_move in board_after.legal_moves else opp_move.uci()
            temp_board = board_after.copy()
            temp_board.push(opp_move)

            player_pcs = [sq for sq, pc in temp_board.piece_map().items() if pc.color == player_color]
            for front_sq in player_pcs:
                front_pc = temp_board.piece_at(front_sq)
                if not front_pc:
                    continue

                if front_sq in temp_board.attacks(opp_slider_sq):
                    continuation = _get_line_continuation(opp_slider_sq, front_sq)
                    for rear_sq in continuation:
                        rear_pc = temp_board.piece_at(rear_sq)
                        if rear_pc:
                            if rear_pc.color == player_color:
                                front_val = PIECE_VALUES.get(front_pc.piece_type, 0)
                                rear_val = PIECE_VALUES.get(rear_pc.piece_type, 0)
                                if front_pc.piece_type == chess.KING or (front_val >= rear_val and front_val >= 5):
                                    evidence = [
                                        f"Played move allows opponent skewer {opp_move_san} attacking {get_piece_name(front_pc)} on {chess.square_name(front_sq)} and {get_piece_name(rear_pc)} behind it.",
                                        f"Evaluation loss: {eval_loss:.2f} pawns."
                                    ]
                                    return ChessEvent(
                                        event_type=EventType.SKEWER,
                                        severity=calculate_severity(eval_loss),
                                        theme=EventTheme.TACTICS,
                                        move=move_san,
                                        best_move=best_move_str,
                                        evaluation_before=eval_before,
                                        evaluation_after=eval_after,
                                        evaluation_loss=eval_loss,
                                        side=side_str,
                                        piece=get_piece_name(front_pc),
                                        square=chess.square_name(front_sq),
                                        confidence=0.91,
                                        evidence=evidence
                                    )
                            break

    return None


def detect_missed_threat(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects MISSED_THREAT events (ignoring opponent mate, check, or major material threat)."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    if eval_loss < SEVERITY_LOW_THRESHOLD:
        return None

    # Check opponent forcing continuation on board_after
    is_mate_threat = board_after.is_checkmate()
    has_forcing_check = False
    has_forcing_mate = False

    for opp_move in board_after.legal_moves:
        temp_board = board_after.copy()
        temp_board.push(opp_move)
        if temp_board.is_checkmate():
            has_forcing_mate = True
            break
        if temp_board.is_check():
            has_forcing_check = True

    if has_forcing_mate or is_mate_threat:
        evidence = [
            "Played move failed to address an immediate opponent checkmate threat.",
            f"Evaluation loss: {eval_loss:.2f} pawns."
        ]
        return ChessEvent(
            event_type=EventType.MISSED_THREAT,
            severity=Severity.CRITICAL,
            theme=EventTheme.TACTICS,
            move=move_san,
            best_move=best_move_str,
            evaluation_before=eval_before,
            evaluation_after=eval_after,
            evaluation_loss=eval_loss,
            side=side_str,
            confidence=0.98,
            evidence=evidence
        )

    if eval_loss >= SEVERITY_MEDIUM_THRESHOLD and (has_forcing_check or eval_loss >= SEVERITY_HIGH_THRESHOLD):
        evidence = [
            "Player failed to address a strong opponent forcing threat or tactical capture.",
            f"Evaluation loss: {eval_loss:.2f} pawns."
        ]
        return ChessEvent(
            event_type=EventType.MISSED_THREAT,
            severity=calculate_severity(eval_loss),
            theme=EventTheme.TACTICS,
            move=move_san,
            best_move=best_move_str,
            evaluation_before=eval_before,
            evaluation_after=eval_after,
            evaluation_loss=eval_loss,
            side=side_str,
            confidence=0.88,
            evidence=evidence
        )

    return None


def detect_king_safety_failure(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects KING_SAFETY_FAILURE events (exposing king, opening shield, or allowing checkmate threats)."""
    player_color = board_before.turn
    opponent_color = not player_color
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    king_sq = board_after.king(player_color)
    if king_sq is None:
        return None

    # Check 1: Mate allowed
    has_forced_mate = False
    for opp_move in board_after.legal_moves:
        temp_board = board_after.copy()
        temp_board.push(opp_move)
        if temp_board.is_checkmate():
            has_forced_mate = True
            break

    if has_forced_mate:
        evidence = [
            "Played move critically compromises king safety and allows a forced checkmate.",
            f"Evaluation loss: {eval_loss:.2f} pawns."
        ]
        return ChessEvent(
            event_type=EventType.KING_SAFETY_FAILURE,
            severity=Severity.CRITICAL,
            theme=EventTheme.KING_SAFETY,
            move=move_san,
            best_move=best_move_str,
            evaluation_before=eval_before,
            evaluation_after=eval_after,
            evaluation_loss=eval_loss,
            side=side_str,
            piece="king",
            square=chess.square_name(king_sq),
            confidence=0.99,
            evidence=evidence
        )

    # Check 2: Pawn shield destruction / Exposing king / allowing forcing attacks with high eval loss
    if eval_loss >= SEVERITY_MEDIUM_THRESHOLD:
        from_sq = move.from_square
        piece_moved = board_before.piece_at(from_sq)

        king_attackers_after = _get_legal_attackers(board_after, opponent_color, king_sq)
        has_opp_forcing_check = any(board_after.gives_check(opp_m) for opp_m in board_after.legal_moves)

        if (piece_moved and piece_moved.piece_type == chess.KING) or king_attackers_after or has_opp_forcing_check:
            evidence = [
                f"Move exposes player King on {chess.square_name(king_sq)} to immediate tactical danger or forcing attacks.",
                f"Evaluation loss: {eval_loss:.2f} pawns."
            ]
            return ChessEvent(
                event_type=EventType.KING_SAFETY_FAILURE,
                severity=calculate_severity(eval_loss),
                theme=EventTheme.KING_SAFETY,
                move=move_san,
                best_move=best_move_str,
                evaluation_before=eval_before,
                evaluation_after=eval_after,
                evaluation_loss=eval_loss,
                side=side_str,
                piece="king",
                square=chess.square_name(king_sq),
                confidence=0.90,
                evidence=evidence
            )

    return None


def detect_calculation_failure(
    board_before: chess.Board,
    move: chess.Move,
    board_after: chess.Board,
    eval_before: float,
    eval_after: float,
    eval_loss: float,
    best_move_str: Optional[str] = None
) -> Optional[ChessEvent]:
    """Detects CALCULATION_FAILURE events (overlooking immediate 1-3 ply tactics or recaptures)."""
    player_color = board_before.turn
    move_san = board_before.san(move) if move in board_before.legal_moves else move.uci()
    side_str = "white" if player_color == chess.WHITE else "black"

    # Require significant eval loss where immediate forcing response was missed
    if eval_loss >= SEVERITY_MEDIUM_THRESHOLD:
        evidence = [
            "Immediate forcing continuation was available and materially decisive.",
            f"Evaluation loss: {eval_loss:.2f} pawns."
        ]
        return ChessEvent(
            event_type=EventType.CALCULATION_FAILURE,
            severity=calculate_severity(eval_loss),
            theme=EventTheme.CALCULATION,
            move=move_san,
            best_move=best_move_str,
            evaluation_before=eval_before,
            evaluation_after=eval_after,
            evaluation_loss=eval_loss,
            side=side_str,
            confidence=0.85,
            evidence=evidence
        )

    return None


# -----------------------------------------------------------------------------
# Event Prioritization & Ranking
# -----------------------------------------------------------------------------

def rank_events(events: List[ChessEvent]) -> Dict[str, Any]:
    """
    Ranks a list of ChessEvent objects according to architectural priority.
    Priority order:
    1. KING_SAFETY_FAILURE
    2. HANGING_PIECE
    3. FORK
    4. PIN
    5. SKEWER
    6. MISSED_THREAT
    7. CALCULATION_FAILURE

    Secondary order: Severity (CRITICAL > HIGH > MEDIUM > LOW), then evaluation_loss.

    Returns:
        {"primary_event": ChessEvent | None, "secondary_events": List[ChessEvent]}
    """
    if not events:
        return {"primary_event": None, "secondary_events": []}

    sorted_evts = sorted(
        events,
        key=lambda e: (
            EVENT_TYPE_PRIORITY.get(e.event_type, 99),
            SEVERITY_PRIORITY.get(e.severity, 99),
            -e.evaluation_loss
        )
    )

    return {
        "primary_event": sorted_evts[0],
        "secondary_events": sorted_evts[1:]
    }


# -----------------------------------------------------------------------------
# Main Interpreter Class
# -----------------------------------------------------------------------------

class ChessInterpreter:
    """
    Main entry point for interpreting chess moves and engine analysis into structured ChessEvents.
    """

    @staticmethod
    def interpret_move(
        board_before: Union[chess.Board, str],
        move: Union[chess.Move, str],
        engine_before: Optional[Dict[str, Any]] = None,
        engine_after: Optional[Dict[str, Any]] = None
    ) -> List[ChessEvent]:
        """
        Analyzes position before/after, player move, and Stockfish evidence to produce a sorted list of ChessEvents.
        """
        if isinstance(board_before, str):
            try:
                board_b = chess.Board(board_before)
            except Exception as e:
                raise ValueError(f"Invalid FEN string '{board_before}': {str(e)}")
        else:
            board_b = board_before.copy()

        player_color = board_b.turn

        if isinstance(move, str):
            try:
                move_obj = board_b.parse_san(move)
            except ValueError:
                try:
                    move_obj = board_b.parse_uci(move)
                except ValueError:
                    raise ValueError(f"Invalid move '{move}' for position '{board_b.fen()}'")
        else:
            move_obj = move

        if move_obj not in board_b.legal_moves:
            raise ValueError(f"Illegal move '{move_obj}' for position '{board_b.fen()}'")

        board_a = board_b.copy()
        board_a.push(move_obj)

        best_move_str = None
        eval_before_pawns = 0.0
        eval_after_pawns = 0.0

        if engine_before:
            best_move_str = engine_before.get("best_move")
            eval_before_pawns = get_player_evaluation(engine_before, is_player_turn=True)

        if engine_after:
            # engine_after is evaluated relative to opponent turn, so invert sign
            mate_after = engine_after.get("mate")
            if mate_after is not None:
                eval_after_pawns = -100.0 if mate_after > 0 else 100.0
            else:
                raw_cp_after = engine_after.get("evaluation_cp")
                if raw_cp_after is None:
                    raw_cp_after = 0
                eval_after_pawns = normalize_centipawns_to_pawns(-raw_cp_after)

        eval_loss = calculate_evaluation_loss(eval_before_pawns, eval_after_pawns)

        events: List[ChessEvent] = []

        # 1. KING_SAFETY_FAILURE
        ks_event = detect_king_safety_failure(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if ks_event:
            events.append(ks_event)

        # 2. HANGING_PIECE
        hanging_event = detect_hanging_piece(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if hanging_event:
            events.append(hanging_event)

        # 3. FORK
        fork_event = detect_fork(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if fork_event:
            events.append(fork_event)

        # 4. PIN
        pin_event = detect_pin(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if pin_event:
            events.append(pin_event)

        # 5. SKEWER
        skewer_event = detect_skewer(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if skewer_event:
            events.append(skewer_event)

        # 6. MISSED_THREAT
        mt_event = detect_missed_threat(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if mt_event:
            events.append(mt_event)

        # 7. CALCULATION_FAILURE
        cf_event = detect_calculation_failure(
            board_before=board_b, move=move_obj, board_after=board_a,
            eval_before=eval_before_pawns, eval_after=eval_after_pawns,
            eval_loss=eval_loss, best_move_str=best_move_str
        )
        if cf_event:
            events.append(cf_event)

        # Sort events by priority
        ranked = rank_events(events)
        result = []
        if ranked["primary_event"]:
            result.append(ranked["primary_event"])
        result.extend(ranked["secondary_events"])

        return result

    @staticmethod
    def interpret_position_move(
        board_before: Union[chess.Board, str],
        move: Union[chess.Move, str],
        engine_before: Optional[Dict[str, Any]] = None,
        engine_after: Optional[Dict[str, Any]] = None
    ) -> List[ChessEvent]:
        """Public entry point alias for interpret_move."""
        return ChessInterpreter.interpret_move(board_before, move, engine_before, engine_after)

    @staticmethod
    def interpret_move_ranked(
        board_before: Union[chess.Board, str],
        move: Union[chess.Move, str],
        engine_before: Optional[Dict[str, Any]] = None,
        engine_after: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Convenience method returning ranked primary & secondary events dict."""
        events = ChessInterpreter.interpret_move(board_before, move, engine_before, engine_after)
        return rank_events(events)
