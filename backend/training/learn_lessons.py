"""Four self-paced teaching beats, grounded in the verified demonstration move."""
import chess

from training import kpk
from training.game_rules import passed
from training.skill_registry import strong_check


def lesson(state):
    ex = state['exercise']
    if ex.get('applied_intro'):
        return applied_lesson(state)
    first = (ex.get('demo_frames') or [{}])[0]
    if 'move' not in first:
        return None
    before = chess.Board(ex['initial_fen'])
    after = chess.Board(first['fen'])
    start, end = (chess.parse_square(first['move'][key]) for key in ('from', 'to'))
    piece = before.piece_at(start)
    if piece is None:
        return None
    kind = state['skill']
    def name(board, square):
        p = board.piece_at(square)
        return f'{chess.piece_name(p.piece_type)} on {chess.square_name(square)}' if p else chess.square_name(square)
    origin = name(before, start)
    destination = chess.square_name(end)
    rings = [destination]
    arrows = [[chess.square_name(start), destination]]
    move_text = f'The {origin} moves to {destination}.'
    if kind == 'fork':
        targets = sorted(s for s in after.attacks(end) if after.color_at(s) == after.turn and after.piece_type_at(s) in (chess.KING, chess.QUEEN, chess.ROOK))
        target_names = ' and '.join(name(after, s) for s in targets)
        intro = 'A fork is one knight attacking two big pieces at once. Find the knight and its targets.'
        effect = f'From {destination}, the knight attacks the {target_names}.'
        why = 'They can often save only one piece. If it is check, the king comes first.'
        question = 'What makes this a knight fork?'
        choices = [('double', 'The knight attacks two valuable pieces.'), ('jump', 'The knight moved over another piece.'), ('capture', 'The knight already captured both pieces.')]
        correct = 'double'
        rings += [chess.square_name(s) for s in targets]
        arrows = [[destination, chess.square_name(s)] for s in targets]
    elif kind == 'pin':
        pinned = [s for s, p in after.piece_map().items() if p.color == after.turn and p.piece_type != chess.KING and after.is_pinned(p.color, s)]
        # Prefer the pin created or strengthened by this teaching move.
        square = next((s for s in pinned if not before.is_pinned(after.turn, s) or len(after.attackers(piece.color, s)) > len(before.attackers(piece.color, s))), pinned[0])
        king = after.king(after.turn)
        intro = 'A pinned piece is stuck in front of its king. A rook, bishop or queen attacks along that line.'
        effect = f'The {name(after, square)} is stuck in front of the {name(after, king)}.'
        why = f'If the {name(after, square)} leaves the line, its king is in check. So that move is illegal.'
        question = 'Why can this pinned piece not leave the line?'
        choices = [('king', 'It would expose its own king to check.'), ('weak', 'Pinned pieces lose all their powers.'), ('turn', 'Only kings may move during a pin.')]
        correct = 'king'
        rings = [chess.square_name(square), chess.square_name(king)]
        attackers = [s for s in after.attackers(piece.color, square) if after.piece_type_at(s) in (chess.ROOK, chess.BISHOP, chess.QUEEN) and s in after.pin(after.turn, square)]
        arrows = [[chess.square_name(s), chess.square_name(king)] for s in attackers]
    elif kind == 'mate':
        intro = 'Checkmate means the king is attacked and cannot escape. Find their king first.'
        effect = f'{move_text} Their king is in check.'
        why = 'The king cannot run, and nothing can block or take. That is checkmate.'
        question = 'Why is this checkmate, not just check?'
        choices = [('escape', 'The king has no way out.'), ('edge', 'The king is near the edge.'), ('queen', 'The attacker must be a queen.')]
        correct = 'escape'
        king = after.king(after.turn)
        rings = [chess.square_name(king), destination]
        arrows = [[destination, chess.square_name(king)]]
    elif kind in ('conversion', 'tactics'):
        intro = 'Look for checks and captures first.'
        effect = move_text
        why = 'A strong move must still be good after their best reply.'
        question = 'What should you check before this move?'
        choices = [('reply', 'Their best reply.'), ('hope', 'Only the reply I hope to see.')]
        correct = 'reply'
    elif kind == 'endgame':
        intro = 'Find your free pawn. Can their king stop it?'
        effect = f'{move_text} It becomes a new piece.'
        why = 'A pawn that reaches the end becomes a stronger piece. Make sure it cannot be taken.'
        question = 'What should you check before promoting?'
        choices = [('safe', 'The new piece is safe and it is not stalemate.'), ('speed', 'Always push immediately.')]
        correct = 'safe'
    elif kind == 'kingpawn':
        mine = kpk.pawn_side(before) == piece.color
        keep, total = kpk.only_moves(before)
        kings = [after.king(chess.WHITE), after.king(chess.BLACK)]
        apart = sorted((abs(chess.square_file(kings[0]) - chess.square_file(kings[1])), abs(chess.square_rank(kings[0]) - chess.square_rank(kings[1]))))
        intro = ('You have the last pawn. One wrong king step and the win is gone.' if mine else
                 'They have the last pawn. One wrong king step and you lose. The right one draws.')
        effect = move_text + (' The kings face each other with one square between. Now their king must give way.' if apart == [0, 2] else '')
        why = f'Only {len(keep)} of your {total} moves {"keeps" if len(keep) == 1 else "keep"} the {"win" if mine else "draw"}. ' + (
            'Lead with your king. The pawn comes after.' if mine else 'Stay in front of the pawn and face their king.')
        question = 'What is your king’s job here?'
        choices = ([('lead', 'Clear the way for the pawn.'), ('rest', 'Stay safe, far from the pawn.'), ('hunt', 'Chase their king into the corner.')] if mine else
                   [('lead', 'Block the pawn’s way.'), ('rest', 'Stay safe, far from the pawn.'), ('hunt', 'Attack their king.')])
        correct = 'lead'
        rings = [chess.square_name(s) for s in (*kings, chess.msb(after.pawns))]
    elif kind == 'checks':
        other = passed(before)
        threat = next(m for m in other.legal_moves if strong_check(other, m))
        intro = f'Look at their checks before you move. The {name(before, threat.from_square)} wants to give check on {chess.square_name(threat.to_square)}.'
        effect = f'{move_text} Now that check does not work.'
        why = 'You must answer a check at once. That gives them time to take something else.'
        question = 'What should you look for before you move?'
        choices = [('checks', 'Every check they could give next.'), ('mine', 'Only my own checks.'), ('later', 'Nothing. I can react later.')]
        correct = 'checks'
        rings = [chess.square_name(threat.from_square), chess.square_name(threat.to_square)]
        arrows = [[chess.square_name(threat.from_square), chess.square_name(threat.to_square)]]
    elif kind == 'safety':
        threatened = [s for s, p in before.piece_map().items() if p.color == piece.color and p.piece_type != chess.KING and before.is_attacked_by(not piece.color, s)]
        intro = 'Look for your pieces that can be taken. Move them, guard them, or take the attacker.'
        effect = f'{move_text} Nothing attacks it here.'
        why = 'A nice-looking square can still lose a piece. Check what they can take next.'
        question = 'What should you check before every move?'
        choices = [('capture', 'What they can take next.'), ('forward', 'If the piece moved forward.'), ('speed', 'If it was the fastest move.')]
        correct = 'capture'
        rings = [chess.square_name(s) for s in threatened]
    else:
        intro = 'Development means bringing out your knights and bishops. Find one that is still at home.'
        effect = f'{move_text} Now it is in the game.'
        why = 'More pieces out means more control and a safer king. Try not to move the same piece twice.'
        question = 'Why do we develop pieces?'
        choices = [('active', 'To bring pieces into the game.'), ('queen', 'To move the queen a lot.'), ('capture', 'To capture on every move.')]
        correct = 'active'
        rings += [chess.square_name(s) for s in after.attacks(end)]
        arrows = [[destination, s] for s in rings[1:]]
    steps = [
        {'title': 'Meet the idea', 'text': intro, 'fen': before.fen(), 'rings': [chess.square_name(start)], 'arrows': []},
        {'title': 'Watch what changes', 'text': effect, 'fen': after.fen(), 'rings': rings, 'arrows': arrows, 'move': first['move']},
        {'title': 'Understand why', 'text': why, 'fen': after.fen(), 'rings': rings, 'arrows': arrows},
        {'title': 'Put it into words', 'text': question, 'fen': after.fen(), 'rings': rings, 'arrows': arrows},
    ]
    return {'steps': steps, 'choices': [{'id': k, 'text': v} for k, v in choices], 'correct': correct,
            'index': min(3, max(0, ex.get('lesson_index', 0))), 'passed': ex.get('lesson_passed', False),
            'feedback': ex.get('lesson_feedback', '')}


def applied_lesson(state):
    """A verified engine example from a board distinct from the next practice board."""
    ex = state['exercise']
    frames = ex.get('demo_frames') or []
    if not frames:
        return None
    from training import improve_service as base
    board = chess.Board(ex['initial_fen'])
    player = board.turn
    skill = state['skill']
    examples = []
    for frame in frames:
        move = chess.Move.from_uci(frame['move']['uci'])
        if move not in board.legal_moves:
            break
        own = board.turn == player
        motif = own and base.theme_matches(board, move, skill)
        san = board.san(move)
        board.push(move)
        title = 'Use the skill' if motif else 'Get ready' if own else 'Notice the reply'
        text = (f'{san}: here is the idea.' if motif else
                f'{san}: a useful move that helps set it up.' if own else
                f'{san}: they reply. Look at the board again.')
        examples.append({'title': title, 'text': text, 'fen': board.fen(), 'rings': frame.get('rings', []),
                         'arrows': [[frame['move']['from'], frame['move']['to']]], 'move': frame['move']})
        if motif:
            break
    if not examples:
        return None
    steps = [{'title': 'Build the plan', 'text': f'The chance is not there yet. Use any of your pieces to set it up first.',
              'fen': ex['initial_fen'], 'rings': [], 'arrows': []}]
    preparation = next((item for item in examples if item['title'] == 'Get ready'), examples[0])
    response = next((item for item in examples if item['title'] == 'Notice the reply'), preparation)
    finish = next((item for item in examples if item['title'] == 'Use the skill'), examples[-1])
    steps.extend((preparation, response, finish))
    steps[3] = {**steps[3], 'title': 'Check the plan', 'text': 'The skill is not ready yet. What should you do?'}
    return {'steps': steps, 'choices': [
        {'id': 'prepare', 'text': 'Play good moves that set it up.'},
        {'id': 'force', 'text': 'Try it right now anyway.'},
        {'id': 'copy', 'text': 'Memorise these exact moves.'}],
        'correct': 'prepare', 'index': min(3, max(0, ex.get('lesson_index', 0))),
        'passed': ex.get('lesson_passed', False), 'feedback': ex.get('lesson_feedback', '')}
