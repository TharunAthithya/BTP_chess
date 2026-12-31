"""What counts as a skill coming up in a player's own game: taken, missed, or not there.

Practice boards ask "does this move use the skill?" (skill_registry.EVALUATORS). For four skills that question
is too wide for real games, so nearly every player seemed to have the same weakness. They are judged more exactly:
  * safety  - your move let a piece be taken in a simple exchange,
  * checks  - your move allowed a strong check,
  * tactics - the best move took a piece they could take back, so it needed counting (free pieces are "winning material"),
  * pin     - the best move put a new pin on a piece, not on a pawn.
"""
import chess

COSTLY = ('mistake', 'blunder')
VALUE = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
PIECE = 2   # points: more than a pawn


def parse(board, san):
    try:
        return board.parse_san(san)
    except (ValueError, TypeError):
        return None


def gain(board, move):
    """Points won by this capture after the best recaptures on the same square."""
    victim = board.piece_type_at(move.to_square)
    value = VALUE[victim] if victim else 1 if board.is_en_passant(move) else 0
    if move.promotion:
        value += VALUE[move.promotion] - 1
    after = board.copy(stack=False)
    after.push(move)
    back = [m for m in after.legal_moves if m.to_square == move.to_square]
    if not back:
        return value
    cheapest = min(back, key=lambda m: VALUE[after.piece_type_at(m.from_square)] or 99)
    return value - max(0, gain(after, cheapest))


def wins_piece(board):
    return any(board.is_capture(m) and gain(board, m) >= PIECE for m in board.legal_moves)


def passed(board):
    """The same board with the other side to move: what do they want to do?"""
    other = board.copy(stack=False)
    other.push(chess.Move.null())
    return other


def counted_trade(board, move):
    victim = board.piece_type_at(move.to_square)
    return bool(victim and VALUE[victim] > PIECE and gain(board, move) <= 0)


def pins_piece(board, move):
    after = board.copy(stack=False)
    after.push(move)
    return any(after.color_at(s) == after.turn and after.piece_type_at(s) not in (chess.PAWN, chess.KING)
               and after.is_pinned(after.turn, s) and not board.is_pinned(after.turn, s) for s in after.piece_map())


def reply(entry, after):
    """Their best answer to the move that was played."""
    line = entry.get('played_move_line') or []
    if len(line) > 1:
        return parse(after, line[1])
    captures = [m for m in after.legal_moves if after.is_capture(m)]
    return max(captures, key=lambda m: gain(after, m), default=None)


def outcome(entry, kind):
    """(board, 'taken' | 'missed') for one of the player's analysed moves, or None if the skill was not there."""
    from training.improve_service import theme_matches
    try:
        board = chess.Board(entry['fen_before'])
    except (KeyError, ValueError, TypeError):
        return None
    best, played = parse(board, entry.get('best_move')), parse(board, entry.get('player_move'))
    costly = entry.get('classification') in COSTLY
    if best is not None and costly and not entry.get('player_move') and kind not in ('safety', 'checks', 'tactics'):
        return (board, 'missed') if theme_matches(board, best, kind) else None   # old reviews did not save the played move
    if best is None or played is None:
        return None
    result = None
    if kind in ('safety', 'checks'):
        after = board.copy(stack=False)
        after.push(played)
        if costly:
            answer = reply(entry, after)
            if answer and kind == 'checks':
                result = 'missed' if after.gives_check(answer) else None
            elif answer and after.is_capture(answer):
                # Taking back after a swap is not a lost piece: subtract what the player's own move won there.
                swapped = VALUE.get(board.piece_type_at(played.to_square), 0) if answer.to_square == played.to_square else 0
                result = 'missed' if gain(after, answer) - swapped >= PIECE else None
        elif kind == 'checks':
            result = 'taken' if any(after.gives_check(m) for m in after.legal_moves) else None
        elif not board.is_check() and wins_piece(passed(board)):
            result = 'taken'
    else:
        uses = {'tactics': lambda move: counted_trade(board, move), 'pin': lambda move: pins_piece(board, move)}.get(
            kind, lambda move: theme_matches(board, move, kind))
        if uses(best):
            result = 'taken' if played == best or (uses(played) and not costly) else 'missed' if costly else None
    return (board, result) if result else None
