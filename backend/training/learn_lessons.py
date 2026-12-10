"""Four self-paced teaching beats, grounded in the verified demonstration move."""
import chess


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
        intro = 'A knight fork is one knight attacking two valuable pieces at the same time. First, find the knight and the opposing king and rook or queen.'
        effect = f'From {destination}, the knight attacks the {target_names}. Follow the two highlighted attack lines.'
        why = 'The opponent must deal with both threats. If one target is the king, check must be answered first. Then look for a safe capture of the other target.'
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
        intro = 'An absolute pin ties a piece to its king. A rook, bishop, or queen attacks along a line, with another piece blocking the way to the king.'
        effect = f'Look at the {name(after, square)} between the attacking line and the {name(after, king)}. It is pinned to its king.'
        why = f'Imagine the {name(after, square)} leaving this line. The king would be exposed to check, so that move is illegal. A pinned piece may still move along the line if its king stays safe.'
        question = 'Why can this pinned piece not leave the line?'
        choices = [('king', 'It would expose its own king to check.'), ('weak', 'Pinned pieces lose all their powers.'), ('turn', 'Only kings may move during a pin.')]
        correct = 'king'
        rings = [chess.square_name(square), chess.square_name(king)]
        attackers = [s for s in after.attackers(piece.color, square) if after.piece_type_at(s) in (chess.ROOK, chess.BISHOP, chess.QUEEN) and s in after.pin(after.turn, square)]
        arrows = [[chess.square_name(s), chess.square_name(king)] for s in attackers]
    elif kind == 'mate':
        intro = 'Checkmate means the king is attacked and there is no legal way to escape the check. Look for the opposing king and the pieces around it.'
        effect = f'{move_text} The opposing king is now in check.'
        why = 'This is checkmate: the king cannot move to safety, the checking piece cannot be captured, and the attack cannot be blocked. All three ways out fail.'
        question = 'What makes this checkmate rather than just check?'
        choices = [('escape', 'There is no legal way to escape the check.'), ('edge', 'The king is near the edge.'), ('queen', 'The attacker must be a queen.')]
        correct = 'escape'
        king = after.king(after.turn)
        rings = [chess.square_name(king), destination]
        arrows = [[destination, chess.square_name(king)]]
    elif kind in ('conversion', 'tactics'):
        intro = 'Look for checks and captures, then consider the strongest reply.'
        effect = move_text
        why = 'A forcing move is useful when the resulting position remains sound after the opponent responds.'
        question = 'What should you calculate before playing this move?'
        choices = [('reply', 'The strongest opposing reply.'), ('hope', 'Only the reply I hope to see.')]
        correct = 'reply'
    elif kind == 'endgame':
        intro = 'Find your passed pawn and check whether the opposing king can stop it.'
        effect = f'{move_text} The pawn promotes.'
        why = 'A safe promotion turns a pawn into a stronger piece. Check for an immediate capture or stalemate.'
        question = 'What should you verify before promoting?'
        choices = [('safe', 'The new piece survives and the opponent is not stalemated.'), ('speed', 'Always push immediately.')]
        correct = 'safe'
    elif kind == 'safety':
        threatened = [s for s, p in before.piece_map().items() if p.color == piece.color and p.piece_type != chess.KING and before.is_attacked_by(not piece.color, s)]
        intro = 'Before moving, look for your pieces that an opponent could capture. A piece may need to move, be defended, or have its attacker removed.'
        effect = f'{move_text} On this square, it is not attacked by an opposing piece.'
        why = 'A destination that looks active can still lose a piece. Before committing to a move, check what the opponent could capture next.'
        question = 'What should you check before committing to a move?'
        choices = [('capture', 'What the opponent can capture afterward.'), ('forward', 'Whether the piece moved forward.'), ('speed', 'Whether it was the fastest move to play.')]
        correct = 'capture'
        rings = [chess.square_name(s) for s in threatened]
    else:
        intro = 'Development means bringing knights and bishops from their starting squares into useful play. Find the minor piece that is still on its back rank.'
        effect = f'{move_text} It has left the back rank and can take part in the game.'
        why = 'Developing pieces helps control useful squares and prepares king safety. Aim to bring several pieces into play instead of moving the same one repeatedly without a reason.'
        question = 'What is the purpose of development?'
        choices = [('active', 'Bring pieces into useful play.'), ('queen', 'Move the queen as often as possible.'), ('capture', 'Capture something on every move.')]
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
    name = state['weakness']['name'].lower()
    examples = []
    for frame in frames:
        move = chess.Move.from_uci(frame['move']['uci'])
        if move not in board.legal_moves:
            break
        own = board.turn == player
        motif = own and base.theme_matches(board, move, skill)
        san = board.san(move)
        board.push(move)
        title = 'Execute the skill' if motif else 'Prepare the opportunity' if own else 'Notice the reply'
        text = (f'{san}: the {name} opportunity is now available.' if motif else
                f'{san}: a sound preparatory move can involve any piece. Keep the {name} goal in mind.' if own else
                f'{san}: the opponent responds. Reassess what is possible before choosing your next move.')
        examples.append({'title': title, 'text': text, 'fen': board.fen(), 'rings': frame.get('rings', []),
                         'arrows': [[frame['move']['from'], frame['move']['to']]], 'move': frame['move']})
        if motif:
            break
    if not examples:
        return None
    steps = [{'title': 'Build the plan', 'text': f'In Applied practice, the {name} opportunity is not immediate. Use any of your pieces to prepare it over several sound moves, then execute it when it appears. There is no required move sequence.',
              'fen': ex['initial_fen'], 'rings': [], 'arrows': []}]
    preparation = next((item for item in examples if item['title'] == 'Prepare the opportunity'), examples[0])
    response = next((item for item in examples if item['title'] == 'Notice the reply'), preparation)
    finish = next((item for item in examples if item['title'] == 'Execute the skill'), examples[-1])
    steps.extend((preparation, response, finish))
    steps[3] = {**steps[3], 'title': 'Check the plan', 'text': 'What should you do when the skill is not immediately available?'}
    return {'steps': steps, 'choices': [
        {'id': 'prepare', 'text': 'Use sound moves to create the right conditions, then execute the skill.'},
        {'id': 'force', 'text': 'Move the same piece immediately, even if the opportunity is not ready.'},
        {'id': 'copy', 'text': 'Memorise this exact sequence for the next board.'}],
        'correct': 'prepare', 'index': min(3, max(0, ex.get('lesson_index', 0))),
        'passed': ex.get('lesson_passed', False), 'feedback': ex.get('lesson_feedback', '')}
