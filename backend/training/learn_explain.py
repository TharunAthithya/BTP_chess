"""Explain a completed Learn board: replay every move played on it, then the engine's best follow-up.

Each frame is a legal position reached from the real board; notes describe only facts that can be
checked on that board (captures, checks, forced replies, the skill move itself, material, engine score).
"""
import chess

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def material(board, color):
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1) for p in board.piece_map().values())


def describe(board, move, player, skill_name=None):
    """Play `move` on `board` (mutating it) and return a replay frame for it."""
    mover = board.turn
    you = mover == player
    san = board.san(move)
    captured = board.piece_at(move.to_square) or (chess.Piece(chess.PAWN, not mover) if board.is_en_passant(move) else None)
    check = board.gives_check(move)
    forced = board.legal_moves.count() == 1
    board.push(move)
    note = f'You play {san}' if you else f'Your opponent replies {san}'
    if forced and not you:
        note += ', the only legal move'
    if captured:
        note += f'{" and" if forced and not you else ","} capturing the {chess.piece_name(captured.piece_type)}'
    note += '. Checkmate.' if board.is_checkmate() else ' with check.' if check else '.'
    if skill_name:
        note += f' This is the {skill_name.lower()} idea.'
    return {'san': san, 'from': chess.square_name(move.from_square), 'to': chess.square_name(move.to_square),
            'fen': board.fen(), 'by': 'you' if you else 'opponent', 'note': note, 'key': bool(skill_name)}


def explain(engine, analyze, initial_fen, played, final_fen, player, tail=4):
    """Frames for the moves already played on the board, then up to `tail` engine plies, and a verdict."""
    b = chess.Board(final_fen)
    frames = list(played)
    if not b.is_game_over():
        for m in analyze(engine, b)[0].get('pv', [])[:tail]:
            if m not in b.legal_moves:
                break
            frames.append(describe(b, m, player))
            if b.is_game_over():
                break
    gain = material(b, player) - material(chess.Board(initial_fen), player)
    if b.is_checkmate():
        summary = 'The line ends in checkmate.' if b.turn != player else 'This line ends in checkmate against you.'
    else:
        summary = ''
        if gain > 0:
            summary = f'From the starting position you end up {gain} point{"s" if gain != 1 else ""} of material ahead.'
        elif gain < 0:
            summary = f'You give up {-gain} point{"s" if gain != -1 else ""} of material for the position you reach.'
        if not b.is_game_over():
            score = analyze(engine, b)[0]['score'].pov(player)
            if score.is_mate():
                summary += f' The engine sees a forced mate in {abs(score.mate())} {"for you" if score.mate() > 0 else "against you"}.'
            else:
                value = score.score() / 100
                summary += (' The engine rates the final position as level.' if abs(value) < .05
                            else f' The engine rates the final position {value:+.1f} for you.')
    return {'start_fen': initial_fen, 'frames': frames, 'summary': summary.strip()}
