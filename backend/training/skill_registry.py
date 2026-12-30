import chess
from training import kpk

PACKS = {
    'fork': {'name': 'Knight forks', 'category': 'Tactics', 'tagline': 'One knight. Two targets.'},
    'pin': {'name': 'Pins', 'category': 'Tactics', 'tagline': 'See the piece that cannot move.'},
    'mate': {'name': 'Checkmates', 'category': 'Tactics', 'tagline': 'Count the escapes. Find the finish.'},
    'safety': {'name': 'Piece safety', 'category': 'Foundations', 'tagline': 'Spot the danger before you move.'},
    'development': {'name': 'Development', 'category': 'Foundations', 'tagline': 'Give your pieces a purpose.'},
}



PACKS['endgame'] = dict(name='Pawn promotion', tagline='Walk your pawn home safely.')
PACKS['tactics'] = dict(name='Checks and captures', tagline='Look at checks and captures first.')
PACKS['conversion'] = dict(name='Winning material', tagline='Win a piece and keep it.')
PACKS['kingpawn'] = dict(name='King and pawn endings', tagline='One king step wins or draws.')
AREAS = {
    'kingpawn': ('Endgame Technique', ['Endgame']),
    'tactics': ('Calculation & Decision-Making', ['Universal']),
    'conversion': ('Practical Play & Conversion', ['Universal', 'Conversion']),
    'endgame': ('Endgame Technique', ['Endgame', 'Conversion']),
    'fork': ('Tactical Patterns', ['Middlegame', 'Endgame']),
    'pin': ('Positional Strategy', ['Opening', 'Middlegame']),
    'mate': ('Attack, Defence & King Safety', ['Middlegame', 'Endgame']),
    'safety': ('Fundamentals & Board Awareness', ['Universal', 'Beginner Essential']),
    'development': ('Opening Foundations', ['Opening', 'Beginner Essential']),
}
for key, (area, tags) in AREAS.items():
    PACKS[key].update(category=area, tags=tags)

# Catalogue presentation: the five browse groups players see, a 1-3 difficulty,
# the piece that best represents the idea, and a short motif phrase for the card.
# `starter` marks the recommended first skill for each self-reported level.
PRESENTATION = {
    'safety': ('Fundamentals', 1, 'r', 'Guard every piece', 'new'),
    'development': ('Opening', 1, 'n', 'Pieces out first', 'rules'),
    'fork': ('Tactics', 2, 'n', 'Double attack', 'regular'),
    'pin': ('Tactics', 2, 'b', 'Line pressure', None),
    'mate': ('Tactics', 2, 'k', 'The final net', None),
    'endgame': ('Endgame', 2, 'p', 'Race to the last rank', None),
    'kingpawn': ('Endgame', 3, 'k', 'Lead with the king', None),
    'conversion': ('Middlegame', 2, 'r', 'Win it and keep it', None),
    'tactics': ('Middlegame', 3, 'q', 'Force the issue', None),
}
GROUPS = ('Fundamentals', 'Opening', 'Middlegame', 'Tactics', 'Endgame')
for key, (group, difficulty, piece, motif, starter) in PRESENTATION.items():
    PACKS[key].update(group=group, difficulty=difficulty, piece=piece, motif=motif, starter=starter)


def evaluate_fork(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    if after.is_checkmate():
        return False   # that is the checkmate skill
    return piece.piece_type == chess.KNIGHT and sum((after.piece_at(s) is not None and after.piece_at(s).color != piece.color and (after.piece_at(s).piece_type in [chess.KING, chess.QUEEN, chess.ROOK]) for s in after.attacks(move.to_square))) >= 2

def evaluate_mate(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    return after.is_checkmate()

def evaluate_pin(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    return any((after.is_pinned(after.turn, s) and (not board.is_pinned(after.turn, s) or len(after.attackers(piece.color, s)) > len(board.attackers(piece.color, s))) for s in after.piece_map() if after.color_at(s) == after.turn and after.piece_type_at(s) != chess.KING))

def evaluate_safety(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    threatened = [s for s, p in board.piece_map().items() if p.color == board.turn and p.piece_type != chess.KING and board.is_attacked_by(not board.turn, s)]
    if kind == 'fork_defense':
        threatened = [s for s in threatened if any((board.piece_type_at(a) == chess.KNIGHT for a in board.attackers(not board.turn, s)))]
    return bool(threatened) and (move.from_square in threatened or board.is_capture(move)) and (not after.is_attacked_by(after.turn, move.to_square))

def evaluate_development(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    return piece.piece_type in [chess.KNIGHT, chess.BISHOP] and chess.square_rank(move.from_square) in [0, 7] and (chess.square_rank(move.to_square) not in [0, 7])

def evaluate_conversion(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    victim = board.piece_at(move.to_square)
    return bool(victim and victim.color != piece.color and board.is_capture(move) and (not after.is_attacked_by(after.turn, move.to_square)))

def evaluate_endgame(board, move, kind):
    piece = board.piece_at(move.from_square)
    after = board.copy()
    after.push(move)
    return bool(move.promotion)

def evaluate_kingpawn(board, move, kind):
    """A king move in a pawn ending. With one pawn left it must keep the exact result where another move would not."""
    if board.occupied != board.kings | board.pawns or not board.pawns or board.piece_type_at(move.from_square) != chess.KING:
        return False
    if kpk.pawn_side(board) is None:
        return True
    keep, total = kpk.only_moves(board)
    return move in keep and len(keep) < total

def evaluate_forcing(board, move, kind):
    return board.is_capture(move) or board.gives_check(move)

EVALUATORS = {
    'fork': evaluate_fork,
    'mate': evaluate_mate,
    'pin': evaluate_pin,
    'safety': evaluate_safety,
    'fork_defense': evaluate_safety,
    'development': evaluate_development,
    'conversion': evaluate_conversion,
    'endgame': evaluate_endgame,
    'kingpawn': evaluate_kingpawn,
    'tactics': evaluate_forcing,
}
