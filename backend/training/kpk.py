"""Exact results for king and pawn against king.

`kpk.bin` holds one bit per position: does the side with the pawn win with best play? It is worked out by
tools/build_kpk.py from the rules alone, so lessons built on it never depend on an engine's search.
"""
from pathlib import Path

import chess

TABLE = Path(__file__).with_name('kpk.bin')
_bits = None


def index(strong_to_move, king, enemy, pawn):
    """Squares as if the pawn is White's and stands on files a-d."""
    return ((pawn // 8 - 1) * 4 + pawn % 8) * 8192 + strong_to_move * 4096 + king * 64 + enemy


def pawn_side(board):
    """The colour with the pawn, or None when this is not king and pawn against king."""
    if chess.popcount(board.occupied) != 3 or chess.popcount(board.pawns) != 1:
        return None
    return bool(board.pawns & board.occupied_co[chess.WHITE])


def wins(board):
    """True if the side with the pawn wins with best play, False if it is a draw."""
    global _bits
    if _bits is None:
        _bits = TABLE.read_bytes()
    strong = pawn_side(board)
    pawn = chess.msb(board.pawns)
    flip = 0 if strong else 56
    if chess.square_file(pawn) > 3:
        flip ^= 7
    i = index(board.turn == strong, board.king(strong) ^ flip, board.king(not strong) ^ flip, pawn ^ flip)
    return bool(_bits[i >> 3] >> (i & 7) & 1)


def result_after(board, move):
    """Does the pawn's side win after this move? Handles promotion and the pawn being taken."""
    strong = pawn_side(board)
    after = board.copy(stack=False)
    after.push(move)
    if move.promotion:
        taken = chess.Move(after.king(after.turn), move.to_square) in after.legal_moves
        return move.promotion in (chess.QUEEN, chess.ROOK) and not taken and not after.is_stalemate()
    if pawn_side(after) != strong:
        return False
    return wins(after)


def holds(board, move):
    """Does the move keep the result: the win for the pawn's side, the draw for the other?"""
    return result_after(board, move) == (board.turn == pawn_side(board))


def only_moves(board):
    """(moves that keep the best result, number of legal moves); empty when there is nothing left to keep."""
    if wins(board) != (board.turn == pawn_side(board)):
        return [], board.legal_moves.count()
    return [m for m in board.legal_moves if holds(board, m)], board.legal_moves.count()
