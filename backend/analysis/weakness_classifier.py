"""
Weakness Classifier Module for Aura Chess.

Detects and classifies concrete tactical weaknesses from Stockfish move-by-move game analysis.
Maps mistakes, blunders, and missed tactics to educational weakness categories and sub-skills
such as 'Missed Knight Fork', 'Pinned Piece Exploitation', 'Back-Rank Mate Blindness', etc.
"""

import logging
from typing import Dict, Any, List, Optional
import chess

logger = logging.getLogger("weakness_classifier")

PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}


def _is_knight_fork_opportunity(board_before: chess.Board, best_move: chess.Move) -> bool:
    """
    Checks if best_move on board_before executes a sound knight fork against 2+ opponent targets.
    """
    moving_pc = board_before.piece_at(best_move.from_square)
    if not moving_pc or moving_pc.piece_type != chess.KNIGHT:
        return False

    temp_board = board_before.copy()
    temp_board.push(best_move)

    fork_sq = best_move.to_square
    opp_color = not board_before.turn

    attacks = temp_board.attacks(fork_sq)
    targets = []
    for sq in attacks:
        pc = temp_board.piece_at(sq)
        if pc and pc.color == opp_color:
            if pc.piece_type in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP):
                targets.append(pc.piece_type)
            elif pc.piece_type == chess.PAWN:
                if len(temp_board.attackers(opp_color, sq)) == 0:
                    targets.append(pc.piece_type)

    return len(targets) >= 2


def _allows_opponent_knight_fork(board_after: chess.Board, player_color: chess.Color) -> bool:
    """
    Checks if player's move on board_after allows opponent to immediately execute a devastating knight fork.
    """
    opp_color = not player_color
    for opp_move in board_after.legal_moves:
        opp_pc = board_after.piece_at(opp_move.from_square)
        if opp_pc and opp_pc.piece_type == chess.KNIGHT:
            temp_b = board_after.copy()
            temp_b.push(opp_move)
            fork_sq = opp_move.to_square
            attacks = temp_b.attacks(fork_sq)
            targets = [
                temp_b.piece_at(sq).piece_type
                for sq in attacks
                if temp_b.piece_at(sq)
                and temp_b.piece_at(sq).color == player_color
                and temp_b.piece_at(sq).piece_type in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP)
            ]
            if len(targets) >= 2:
                return True
    return False


def _is_pin_opportunity_or_error(
    board_before: chess.Board, 
    player_move: chess.Move, 
    board_after: chess.Board, 
    best_move: Optional[chess.Move]
) -> bool:
    """
    Checks if moving piece was pinned, or if player blundered into a pin, or best_move exploited a pin.
    """
    player_color = board_before.turn
    opp_color = not player_color

    # 1. Player moved a pinned piece causing eval loss
    if board_before.is_pinned(player_color, player_move.from_square):
        return True

    # 2. Player walked into an absolute/relative pin
    to_sq = player_move.to_square
    if board_after.is_pinned(player_color, to_sq):
        return True

    # 3. Best move exploited a pin (e.g. pinned opponent piece)
    if best_move:
        best_target = best_move.to_square
        if board_before.is_pinned(opp_color, best_target):
            return True

    return False


def _is_back_rank_issue(board_before: chess.Board, player_move: chess.Move, board_after: chess.Board) -> bool:
    """
    Checks if position has back-rank vulnerability (opponent delivers or threatens back rank mate).
    """
    player_color = board_before.turn
    back_rank = 0 if player_color == chess.WHITE else 7

    # Check if opponent has an immediate back-rank mate or heavy check
    for opp_move in board_after.legal_moves:
        if opp_move.to_square // 8 == back_rank:
            temp = board_after.copy()
            temp.push(opp_move)
            if temp.is_checkmate():
                return True

    return False


def _is_hanging_piece_blunder(board_before: chess.Board, player_move: chess.Move, board_after: chess.Board) -> bool:
    """
    Checks if the player moved a piece to an undefended attacked square or hung an existing piece.
    """
    player_color = board_before.turn
    opp_color = not player_color
    to_sq = player_move.to_square
    moving_pc = board_after.piece_at(to_sq)

    if moving_pc and moving_pc.piece_type != chess.KING:
        opp_attackers = board_after.attackers(opp_color, to_sq)
        defenders = board_after.attackers(player_color, to_sq)
        if opp_attackers and len(defenders) == 0:
            return True

    return False


def classify_move_weakness(
    fen_before: str,
    player_move_san: str,
    fen_after: str,
    best_move_san: str,
    centipawn_loss: float,
    classification: str,
    player_color: str,
    move_number: int
) -> Optional[Dict[str, Any]]:
    """
    Classifies a player move into a concrete weakness if a mistake/blunder occurred.
    Returns a weakness dictionary or None.
    """
    # Only classify actual mistakes, blunders, or inaccuracies with notable loss
    if classification not in ("blunder", "mistake", "inaccuracy") and centipawn_loss < 50.0:
        return None

    try:
        board_before = chess.Board(fen_before)
        board_after = chess.Board(fen_after)
        player_move = board_before.parse_san(player_move_san)
    except Exception as e:
        logger.warning(f"Failed to parse moves for weakness classification: {e}")
        return None

    best_move = None
    if best_move_san:
        try:
            best_move = board_before.parse_san(best_move_san)
        except Exception:
            try:
                best_move = board_before.parse_uci(best_move_san)
            except Exception:
                best_move = None

    p_color = chess.WHITE if player_color.lower() == "white" else chess.BLACK

    category = "Tactical Awareness"
    sub_skill = "Tactical Calculation Oversight"
    severity = "HIGH" if centipawn_loss >= 200 else ("MEDIUM" if centipawn_loss >= 100 else "LOW")

    # 1. Missed Knight Fork
    if best_move and _is_knight_fork_opportunity(board_before, best_move):
        category = "Tactical Awareness"
        sub_skill = "Missed Knight Fork"
        severity = "HIGH"
    elif _allows_opponent_knight_fork(board_after, p_color):
        category = "Tactical Awareness"
        sub_skill = "Missed Knight Fork"
        severity = "HIGH"

    # 2. Pinned Piece Exploitation
    elif _is_pin_opportunity_or_error(board_before, player_move, board_after, best_move):
        category = "Tactical Awareness"
        sub_skill = "Pinned Piece Exploitation"
        severity = "MEDIUM" if centipawn_loss < 200 else "HIGH"

    # 3. Back-Rank Mate Blindness
    elif _is_back_rank_issue(board_before, player_move, board_after):
        category = "Tactical Awareness"
        sub_skill = "Back-Rank Mate Blindness"
        severity = "CRITICAL" if centipawn_loss >= 300 else "HIGH"

    # 4. Hanging Piece Oversight
    elif _is_hanging_piece_blunder(board_before, player_move, board_after):
        category = "Piece Safety"
        sub_skill = "Hanging Piece Oversight"
        severity = "HIGH" if centipawn_loss >= 200 else "MEDIUM"

    # 5. General Tactical Blunder fallback
    elif centipawn_loss >= 150:
        category = "Tactical Awareness"
        sub_skill = "Tactical Calculation Oversight"

    else:
        # Minor inaccuracy without clear tactical motif
        return None

    return {
        "category": category,
        "skill": category,
        "sub_skill": sub_skill,
        "severity": severity,
        "move_number": move_number,
        "fen": fen_before,
        "player_move": player_move_san,
        "best_move": best_move_san,
        "centipawn_loss": float(centipawn_loss),
        "confidence": 0.95,
        "status": "DETECTED",
        "current_mastery": 0.0,
        "monitoring_state": "NONE"
    }


def detect_game_weaknesses(
    user_id: str,
    game_id: str,
    analysis_results: List[Dict[str, Any]],
    player_color: str = "white"
) -> List[Dict[str, Any]]:
    """
    Scans full game analysis results and detects all actionable tactical weaknesses
    belonging to player_color.
    """
    detected_weaknesses: List[Dict[str, Any]] = []

    for move_data in analysis_results:
        if move_data.get("player_color") != player_color:
            continue

        cp_loss = move_data.get("centipawn_loss", 0.0)
        classification = move_data.get("classification", "good")

        weakness = classify_move_weakness(
            fen_before=move_data.get("fen_before", ""),
            player_move_san=move_data.get("player_move", ""),
            fen_after=move_data.get("fen_after", ""),
            best_move_san=move_data.get("best_move", ""),
            centipawn_loss=cp_loss,
            classification=classification,
            player_color=player_color,
            move_number=move_data.get("move_number", 1)
        )

        if weakness:
            weakness["user_id"] = user_id
            weakness["game_id"] = game_id
            weakness["evaluation_before"] = round(float(move_data.get("evaluation_before_cp", 0.0)) / 100.0, 2)
            weakness["evaluation_after"] = round(float(move_data.get("evaluation_after_cp", 0.0)) / 100.0, 2)
            detected_weaknesses.append(weakness)

    return detected_weaknesses
