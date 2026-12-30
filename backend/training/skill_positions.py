"""Position seeds discovered by legal playout search, never scripted solutions.

Seeds shorten cold-start search. Every use (including a mirrored or perturbed
position) must pass the same current-engine evaluation and motif validation.
They are starting positions, not a curriculum or a quota of matches.
"""
import random
import chess

SEEDS = {
    'checks': ['1n2k2r/2p3p1/b3pp1p/7P/1b1q1P1P/4P2R/R1P1NK2/1NB5 w k - 0 19',
               '1n2kbnr/3rpp1p/6p1/pB6/4PP1N/NQP5/PB1P1K2/R6b w k - 0 17',
               '1nb1k2r/2pp1pp1/B7/7p/N7/2B1P1K1/2P5/7R b k - 0 20',
               '1nb1k2r/rpBp1p1p/4p1pn/3P4/pb5N/2P2PP1/PP2P2P/RN1QKB1R w KQk - 0 11',
               '1nbk1b1r/r3p2p/pp1Pqn1p/5p2/2PP1P2/P5PP/R3P2R/1N1QKBN1 b - - 0 14',
               '1r6/r2nkppp/p6n/1p1Pp3/1P5P/6R1/PP1N1P2/R1BK1BN1 w - - 1 20',
               '1rbk3r/2npnp1p/4p3/Bpp5/2P4p/N3P3/6PP/R6K b - - 0 22',
               '1rq1kbr1/1pp2p1p/5n2/p2ppP1P/P3P3/R1N2Qp1/1PPP4/2BK1B2 b - - 0 19',
               'r1b1kb1r/pp1p3p/n2p1n2/5p2/P4p2/2qP4/3KP1PP/R1BQ1BNR w kq - 3 12',
               'r1b1qb1r/p1pk2pp/3p1p2/RP2p3/3nP3/5PPP/1PP1Q1B1/1NB1K1NR w - - 1 14'],
    'fork': ['rnb2b2/p1pkp1p1/1p5n/8/6r1/3B2PQ/PPPP1PqP/RNB1K1R1 b Q - 1 14',
             'rn1qk1nr/p1pp2pp/8/1N6/5p1N/3P1Q2/PbP2PPP/R1BK3R w kq - 0 11',
             'rnbq1k1r/p3pp2/2pN2pb/1p5p/6nP/1P1PPP2/P1P3Q1/R1B1KBNR b KQ - 4 12',
             'rnb3nr/5p2/1p2k2P/p1pq4/P7/2NR4/1PPbPPP1/R2K1BN1 w - - 4 20',
             'r1b1k1nr/q2p2BQ/n7/1pp1p3/p1P3p1/2NP1P1P/4P3/R3KB1R w KQkq - 0 16'],
    'mate': ['r1bqk1nr/8/2ppP1p1/p6Q/2B2p2/1P1P4/PBP3P1/RN2K1NR w KQkq - 0 15',
             '2bq2nr/1Bp1p2p/np2kb2/pP5Q/6p1/4P1PN/P1PP1P1P/RNB1KR2 w Q - 4 14',
             'rn2nb1r/p1pqpp2/3k2pp/p6Q/3B3P/3p4/RP3PP1/1N2KBNR w - - 0 19',
             '4kbnr/4pppp/8/2PQ4/1p6/5PKR/2r1P1P1/1R3BN1 w k - 0 16',
             'rnbqk3/2pp1p2/pp3n2/4p1Q1/1P6/B1P4R/P1P1PPP1/R3KB2 w Qq - 0 11',
             'r2q1k1r/p3p2p/3p3n/2n3P1/2PK1p2/B1N5/P2PP1BP/3R2NR b - - 1 19',
             'rn5r/p1p2k1p/4ppp1/1ppQ1B2/8/NPK1BP2/P3P2P/R3N2R w - - 2 17',
             'r1bq4/p1p1nrpN/8/4pP2/1n5k/P7/P1Q1PP2/2B1KBR1 w - - 2 20'],
    'pin': ['r1b1kb1r/pP1p1pp1/4pn2/q7/1pP4p/P6N/3PPPPP/1NBQKBR1 b q - 0 13',
            '1nbq1bnr/1ppkppp1/8/1pp4p/4PP2/1Q6/RP1P2PP/1NB2KNR w - - 4 10',
            '2b1k1r1/1Qpp1pp1/4p2p/8/3P3q/pP2PP2/P2K3P/R4BNR w - - 0 17',
            '1rbk1r2/3p1ppB/1qn5/p3p3/2P5/P7/3PPP1N/R1BQKR2 w Q - 1 15'],
}


VALUABLE = (chess.KING, chess.QUEEN, chess.ROOK)


def knight_near_fork(board):
    """Cheap geometry check: can a knight reach a square hitting two valuable targets in two jumps?"""
    targets=chess.SquareSet(s for s,p in board.piece_map().items() if p.color!=board.turn and p.piece_type in VALUABLE)
    for knight in board.pieces(chess.KNIGHT,board.turn):
        for first in chess.SquareSet(chess.BB_KNIGHT_ATTACKS[knight]):
            if board.color_at(first)==board.turn: continue
            if any(len(targets & chess.SquareSet(chess.BB_KNIGHT_ATTACKS[second]))>=2
                   for second in chess.SquareSet(chess.BB_KNIGHT_ATTACKS[first])): return True
    return False


def variants(fen):
    """The seed for both colours, and each reflected left to right (a reflected king cannot castle)."""
    board=chess.Board(fen); flipped=board.transform(chess.flip_horizontal)
    flipped.castling_rights=chess.BB_EMPTY
    return [board,board.mirror(),flipped,flipped.mirror()]


def candidates(kind):
    rng=random.SystemRandom()
    roots=[board for fen in SEEDS.get(kind,[]) for board in variants(fen)]
    rng.shuffle(roots)
    for root in roots:
        yield root.copy()
    for _ in range(120):
        if not roots: return
        board=rng.choice(roots).copy()
        for _ in range(rng.choice([2,4,6])):
            moves=list(board.legal_moves)
            if not moves: break
            board.push(rng.choice(moves))
        # Skip boards without the geometry before paying for an engine search.
        if kind=='fork' and not knight_near_fork(board): continue
        if board.is_valid() and not board.is_game_over(): yield board
