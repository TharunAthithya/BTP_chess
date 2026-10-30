"""Position seeds discovered by legal playout search, never scripted solutions.

Seeds shorten cold-start search. Every use (including a mirrored or perturbed
position) must pass the same current-engine evaluation and motif validation.
They are starting positions, not a curriculum or a quota of matches.
"""
import random
import chess

SEEDS = {
    'fork': ['rnb2b2/p1pkp1p1/1p5n/8/6r1/3B2PQ/PPPP1PqP/RNB1K1R1 b Q - 1 14'],
}


def candidates(kind):
    rng=random.SystemRandom()
    roots=[chess.Board(fen) for fen in SEEDS.get(kind,[])]
    for root in roots:
        yield root
        yield root.mirror()
    for _ in range(32):
        if not roots: return
        board=rng.choice(roots).copy()
        if rng.choice([True,False]): board=board.mirror()
        for _ in range(rng.choice([2,4,6])):
            moves=list(board.legal_moves)
            if not moves: break
            board.push(rng.choice(moves))
        if board.is_valid() and not board.is_game_over(): yield board
