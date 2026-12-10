import chess
import logging
from typing import Set

logger = logging.getLogger("simplifier")

def generate_simplified_fen(fen: str, pv_moves: list) -> str:
    """
    Given a FEN and a list of PV moves (e.g. from Stockfish), 
    strips away irrelevant pieces to isolate the tactical idea.
    """
    try:
        board = chess.Board(fen)
        essential_squares: Set[chess.Square] = set()

        # 1. Both kings are always essential
        if board.king(chess.WHITE) is not None:
            essential_squares.add(board.king(chess.WHITE))
        if board.king(chess.BLACK) is not None:
            essential_squares.add(board.king(chess.BLACK))

        # 2. Extract squares involved in the PV
        temp_board = board.copy()
        for idx, move_str in enumerate(pv_moves):
            if idx >= 4: # Only consider first few plies
                break
            try:
                move = temp_board.parse_san(move_str) if 'x' in move_str or move_str.isalpha() else chess.Move.from_uci(move_str)
            except ValueError:
                try:
                    move = temp_board.push_san(move_str).move
                    temp_board.pop()
                except:
                    continue
            
            essential_squares.add(move.from_square)
            essential_squares.add(move.to_square)
            
            # If the move is a capture, add the captured square (which is usually to_square, but en-passant is different)
            if temp_board.is_en_passant(move):
                ep_square = move.to_square + (8 if temp_board.turn == chess.BLACK else -8)
                essential_squares.add(ep_square)

            temp_board.push(move)
            
            # Identify pieces attacked by the moved piece after the first move (the fork/tactic target)
            if idx == 0:
                attacked = temp_board.attacks(move.to_square)
                for sq in attacked:
                    if temp_board.piece_at(sq) and temp_board.color_at(sq) != temp_board.turn:
                        essential_squares.add(sq)

        # 3. Add supporting pieces (pieces defending the important squares)
        supporting_squares: Set[chess.Square] = set()
        for sq in essential_squares:
            # Add attackers and defenders of essential squares
            attackers = board.attackers(chess.WHITE, sq) | board.attackers(chess.BLACK, sq)
            supporting_squares.update(attackers)
            
        # Also keep pawns that act as shields directly in front of the King
        for color in [chess.WHITE, chess.BLACK]:
            king_sq = board.king(color)
            if king_sq is not None:
                rank = chess.square_rank(king_sq)
                file = chess.square_file(king_sq)
                pawn_rank = rank + 1 if color == chess.WHITE else rank - 1
                if 0 <= pawn_rank <= 7:
                    for f in [file-1, file, file+1]:
                        if 0 <= f <= 7:
                            sq = chess.square(f, pawn_rank)
                            if board.piece_at(sq) and board.piece_type_at(sq) == chess.PAWN:
                                supporting_squares.add(sq)

        keep_squares = essential_squares | supporting_squares

        # 4. Remove everything else
        for sq in chess.SQUARES:
            if sq not in keep_squares and board.piece_at(sq):
                board.remove_piece_at(sq)

        return board.fen()

    except Exception as e:
        logger.error(f"Simplification error: {e}")
        return fen  # Fallback to original
