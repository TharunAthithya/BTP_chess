"""Board-grounded instruction and reflection; previews never advance live play."""
import time
import re
import chess
import chess.engine

MISSIONS = {
    'fork': 'Find a knight move that attacks two valuable enemy pieces. Check the reply before committing.',
    'fork_defense': 'Protect a piece from the enemy knight and check its next threats.',
    'pin': 'Use a rook, bishop or queen to restrict a piece shielding its king.',
    'mate': 'Find a check that leaves the enemy king no legal escape.',
    'safety': 'Save an attacked piece without leaving it vulnerable on its new square.',
    'development': 'Bring an undeveloped knight or bishop into useful, safe play.',
    'endgame': 'Compare active king and rook moves, then check the strongest reply.',
    'tactics': 'Look at checks and captures, then calculate the opponent’s strongest reply.',
}
MOVEMENT = {
    chess.KNIGHT: 'A knight moves two squares in one direction and one sideways. It can jump over pieces.',
    chess.BISHOP: 'A bishop moves diagonally. It cannot jump over pieces.',
    chess.ROOK: 'A rook moves along a rank or file. It cannot jump over pieces.',
    chess.QUEEN: 'A queen moves along ranks, files and diagonals. It cannot jump over pieces.',
    chess.KING: 'A king moves one square and must never move into check.',
    chess.PAWN: 'A pawn moves forward into an empty square but captures one square diagonally forward.',
}


def initialize(state):
    ex = state['exercise']
    if 'coaching' not in ex:
        unfamiliar = not state['results'] and not ex['plies'] and ex.get('requires_target_skill', False)
        ex['coaching'] = {'phase': 'intro' if unfamiliar else 'practice',
                          'level': 0, 'rings': [], 'arrows': [], 'text': '',
                          'needs_demo': unfamiliar, 'started_at': time.time()}
        recent = state.get('learning_events', [])[-3:]
        if recent and not unfamiliar:
            topic = recent[-1].get('diagnosis')
            ex['coaching']['suggested_lesson'] = 'basics' if topic == 'needs_starting_help' else 'safety' if topic == 'destination_safety' else 'hint'
            ex['coaching']['text'] = 'Last time, this step needed support. You can try independently or use the recommended help below.'
    return ex['coaching']


def learning(state):
    results = state['results'][-6:]
    independent = sum(r['outcome'] == 'independent' for r in results)
    status = ('Transfer-ready' if state['stage'] == 'PROVE' else
              'Independent' if state['stage'] == 'APPLY' else
              'Developing' if independent >= 2 else
              'Guided' if results else 'Needs teaching')
    recent = state.get('learning_events', [])[-2:]
    if recent and all(e.get('diagnosis') == 'needs_starting_help' or e.get('correct') is False for e in recent):
        status = 'Needs teaching'
    return {'status': status, 'independent': independent,
            'message': 'Practice evidence only. Mastery in real games still needs confirmation.'}


def best_move(board, kind=None):
    from training.improve_service import managed_engine, theme_matches
    with managed_engine() as engine:
        info = engine.analyse(board, chess.engine.Limit(time=.4, depth=16))
        if kind and (not info.get('pv') or not theme_matches(board, info['pv'][0], kind)):
            candidates = [move for move in board.legal_moves if theme_matches(board, move, kind)]
            if not candidates: raise ValueError('This position no longer contains the intended teaching idea. Please return to your plan.')
            targeted = engine.analyse(board, chess.engine.Limit(time=.4, depth=16), root_moves=candidates)
            if (not targeted.get('pv') or targeted['pv'][0] not in candidates or
                info['score'].pov(board.turn).score(mate_score=100000) - targeted['score'].pov(board.turn).score(mate_score=100000) > 100):
                raise ValueError('A sound teaching move could not be verified. Please retry.')
            info = targeted
    if not info.get('pv'): raise ValueError('No continuation is available in this position.')
    return info['pv']


def facts(board, move):
    piece = board.piece_at(move.from_square)
    after = board.copy(); after.push(move)
    targets = [s for s in after.attacks(move.to_square)
               if after.piece_at(s) and after.color_at(s) != piece.color]
    attackers = list(after.attackers(not piece.color, move.to_square))
    describe = lambda s: chess.piece_name(after.piece_type_at(s)) + ' on ' + chess.square_name(s)
    return after, targets, attackers, (
        f'From {chess.square_name(move.to_square)}, your {chess.piece_name(piece.piece_type)} attacks '
        + (', '.join(describe(s) for s in targets) if targets else 'no enemy pieces') + '. '
        + ('Enemy pieces attacking that square: ' + ', '.join(describe(s) for s in attackers) + '. '
           if attackers else 'No enemy piece currently attacks that square. '))


def guide(state, action, answer=''):
    from training.improve_service import family, concept_guide, save, public
    ex = state['exercise']; coach = initialize(state)
    if ex['complete']: raise ValueError('Continue to a new position first.')
    if ex.get('reflection'): raise ValueError('Finish or undo your reflection first.')
    board = chess.Board(ex['fen'])
    kind = family(state['weakness']['name']) or 'tactics'
    if action == 'simpler':
        from training.improve_service import new_exercise
        state['difficulty'] = max(1, state['difficulty']-1)
        state.setdefault('learning_events', []).append({'type': 'simplify', 'diagnosis': 'needs_starting_help'})
        new_exercise(state)
        initialize(state)
        state['exercise']['coaching']['text'] = 'A fresh, simpler exercise. Start with a clue or revisit a basic lesson; your previous attempt did not count as a solve.'
    elif action == 'illegal':
        ex['illegal_attempts'] = ex.get('illegal_attempts', 0) + 1
        coach['text'] = 'That move is not legal. Select your piece and choose a highlighted destination, or open the movement lesson.'
    elif action == 'demo_next':
        if coach['phase'] != 'demo': raise ValueError('Open the demonstration first.')
        index = coach.get('demo_index', 0) + 1
        if index >= len(coach.get('demo_frames', [])): raise ValueError('The demonstration is complete. Replay it yourself.')
        frame = coach['demo_frames'][index]
        coach.update(demo_index=index, preview_fen=frame['fen'], text=frame['text'], rings=[frame['move']['to']], arrows=[])
    elif action == 'replay':
        if coach['phase'] != 'demo': raise ValueError('Watch the demonstration first.')
        coach.update(phase='practice', preview_fen=None, rings=[], arrows=[], needs_demo=False,
                     text='Your turn: repeat the idea. Afterwards, try a fresh position without help.')
    elif action == 'ready':
        if coach.get('needs_demo'): raise ValueError('Watch the example first, then replay it yourself.')
        coach.update(phase='practice', preview_fen=None, rings=[], arrows=[], lesson=None, text='Select one of your pieces. Its legal destinations will light up.')
    elif action == 'answer':
        lesson = coach.get('lesson')
        if not lesson: raise ValueError('Open a basic lesson first.')
        correct = answer in lesson['answers']
        coach['text'] = ('Yes. ' if correct else 'Look again. ') + lesson['explanation']
        if lesson['topic'] == 'targets':
            if correct and answer not in lesson['found']: lesson['found'].append(answer)
            lesson['passed'] = len(lesson['found']) >= lesson['required']
            coach['text'] += f" You have found {len(lesson['found'])} of {lesson['required']} targets."
        else:
            lesson['passed'] = correct
        if not correct and lesson['topic'] == 'movement':
            coach['rings'] = list(dict.fromkeys(coach['rings'] + lesson['answers']))
            coach['text'] += ' The gold rings now show the squares this piece attacks. Choose one.'
        state.setdefault('learning_events', []).append({'type': 'prerequisite', 'topic': lesson['topic'], 'correct': correct})
        state['learning_events'] = state['learning_events'][-100:]
    elif action in ['basics', 'values', 'safety', 'targets']:
        pv = best_move(board, kind if not ex['plies'] else None); move = pv[0]; piece = board.piece_at(move.from_square)
        source = chess.square_name(move.from_square)
        coach.update(phase='basics', preview_fen=None, rings=[source], arrows=[])
        if action == 'targets':
            after, targets, _, detail = facts(board, move)
            if kind != 'fork': raise ValueError('This target lesson is for knight forks.')
            valuable = [chess.square_name(s) for s in targets if after.piece_type_at(s) in [chess.KING, chess.QUEEN, chess.ROOK]]
            coach.update(preview_fen=after.fen(), demo_move={'from': source, 'to': chess.square_name(move.to_square)}, rings=[chess.square_name(move.to_square)])
            coach['lesson'] = {'topic': 'targets', 'answers': valuable, 'found': [], 'required': min(2, len(valuable)), 'passed': False,
                'question': 'The example move is on the board. Click two valuable enemy pieces the knight now attacks.',
                'explanation': 'A fork creates two threats at once. Trace the knight’s L-shaped attacks from its new square.'}
            ex['revealed'] = True
        elif action == 'basics':
            attacks = [chess.square_name(s) for s in board.attacks(move.from_square)]
            coach['lesson'] = {'topic': 'movement', 'answers': attacks, 'passed': False,
                'question': f'Which square does the {chess.piece_name(piece.piece_type)} on {source} attack? Click a square on the board.',
                'explanation': MOVEMENT[piece.piece_type] + ' Attack squares and legal moves differ: your king must remain safe.'}
        elif action == 'values':
            coach['lesson'] = {'topic': 'values', 'answers': ['queen'], 'passed': False,
                'question': 'Which usually has greater material value: a knight, rook or queen?',
                'explanation': 'Pawn ≈ 1, knight or bishop ≈ 3, rook ≈ 5, queen ≈ 9. King safety comes first; these values are guides.'}
        else:
            attacked = board.is_attacked_by(not piece.color, move.from_square)
            coach['lesson'] = {'topic': 'safety', 'answers': ['yes' if attacked else 'no'], 'passed': False,
                'question': f'Does an enemy piece attack your {chess.piece_name(piece.piece_type)} on {source}?',
                'explanation': 'Trace enemy attacks to the highlighted square. An attacked piece is not automatically lost: defenders and forcing replies matter.'}
            coach['arrows'] = [[chess.square_name(s), source] for s in board.attackers(not piece.color, move.from_square)]
        coach['text'] = coach['lesson']['explanation']
        ex['hints'] += 1
    elif action in ['hint', 'demo']:
        level = 6 if action == 'demo' else min(6, coach['level'] + 1)
        if action == 'demo' and not coach.get('needs_demo') and coach['level'] < 5:
            raise ValueError('Use the earlier clues before revealing this practice solution.')
        coach.update(level=level, phase='practice', rings=[], arrows=[], lesson=None)
        ex['hints'] += 1
        coach['text'] = MISSIONS[kind]
        if level >= 2:
            pv = best_move(board, kind if not ex['plies'] else None); move = pv[0]
            source, destination = chess.square_name(move.from_square), chess.square_name(move.to_square)
            coach['rings'] = [source]
            coach['text'] = f'Start with your {chess.piece_name(board.piece_type_at(move.from_square))} on {source}. Click it to see legal moves.'
        if level >= 3:
            alternatives = sorted({chess.square_name(m.to_square) for m in board.legal_moves if m.from_square == move.from_square and m != move})[:2]
            coach['rings'] += sorted(alternatives + [destination])
            coach['text'] = 'Compare the ringed destinations. Which one meets your mission? The rings are candidates, not all correct moves.'
        if level >= 4:
            after, targets, attackers, explanation = facts(board, move)
            coach['rings'] += [chess.square_name(s) for s in targets]
            coach['text'] = 'Look at the marked enemy targets. Compare which candidate reaches them. ' + concept_guide(state['weakness']['name'])['habit']
        if level >= 5:
            # This clue names the move; it is a solution exposure, not an independent solve.
            ex['revealed'] = True
            coach['arrows'] = [[destination, chess.square_name(s)] for s in targets] + [[chess.square_name(s), destination] for s in attackers]
            coach['text'] = f'Consider {board.san(move)}. ' + explanation
            if len(pv) > 1:
                coach['text'] += 'The engine’s reply is ' + after.san(pv[1]) + '. Check what changes after that reply.'
        if level == 6:
            ex['revealed'] = True
            coach.update(phase='demo', preview_fen=after.fen(), demo_move={'from': source, 'to': destination},
                         text=f'Watch {board.san(move)}. ' + explanation + ' ' + concept_guide(state['weakness']['name'])['habit'])
            frames = [{'fen': after.fen(), 'text': coach['text'], 'move': coach['demo_move']}]
            demo_board = after.copy()
            for index, next_move in enumerate(pv[1:3]):
                if next_move not in demo_board.legal_moves: break
                notation = demo_board.san(next_move)
                _, _, _, detail = facts(demo_board, next_move)
                demo_board.push(next_move)
                frames.append({'fen': demo_board.fen(), 'move': {'from': chess.square_name(next_move.from_square), 'to': chess.square_name(next_move.to_square)},
                    'text': ('The opponent’s best reply: ' if index == 0 else 'Your follow-up: ') + notation + '. ' + (detail.replace('your ', 'the opponent’s ') if index == 0 else detail)})
            coach.update(demo_frames=frames, demo_index=0)
    else: raise ValueError('Unknown coaching action.')
    save(state)
    return public(state)


def reflect(state, intent, explanation, exercise_id):
    from training.improve_service import concept_guide, save, public
    ex = state['exercise']
    if ex['id'] != exercise_id: raise ValueError('The exercise changed. Please reload.')
    pending = ex.get('reflection')
    if not pending: raise ValueError('There is no move waiting for reflection.')
    coach = initialize(state)
    if intent in ['undo', 'retry']:
        ex.pop('reflection')
        coach.update(phase='practice', preview_fen=None, rings=[], arrows=[])
        ex['feedback'] = 'Position restored. ' + concept_guide(state['weakness']['name'])['habit']
    else:
        valid = ['attack', 'defend', 'threat', 'improve', 'unsure', 'explain']
        if intent not in valid: raise ValueError('Choose an intention or explain in your own words.')
        if pending.get('response'): return public(state)
        board = chess.Board(ex['fen']); move = chess.Move.from_uci(pending['move'])
        after, targets, attackers, detail = facts(board, move)
        defended = [chess.square_name(s) for s in after.attacks(move.to_square) if after.color_at(s) == board.turn]
        lead = {'attack': 'Let’s check the attack you intended. ', 'defend': 'Friendly pieces covered from this square: ' + (', '.join(defended) or 'none') + '. ',
                'threat': 'A threat must work against the opponent’s best defense. ', 'improve': 'Activity is useful; this exercise also has a specific goal. ',
                'unsure': 'That is useful to know. We can work through the basics before trying again. ',
                'explain': 'Let’s compare your explanation with what this move actually changes. '}[intent]
        intended = ''
        if explanation:
            named = set(re.findall(r'\b[a-h][1-8]\b', explanation.lower()))
            for name, piece_type in [('queen', chess.QUEEN), ('rook', chess.ROOK), ('king', chess.KING), ('knight', chess.KNIGHT), ('bishop', chess.BISHOP), ('pawn', chess.PAWN)]:
                if re.search(r'\b' + name + r'\b', explanation.lower()):
                    named.update(chess.square_name(s) for s in after.pieces(piece_type, not board.turn))
            for name in sorted(named):
                sq = chess.parse_square(name)
                intended += f'The piece you moved {"does" if sq in after.attacks(move.to_square) else "does not"} attack {name}. '
            if not intended:
                intended = 'I can verify the immediate board changes below. If you had a longer plan, name the target piece or square so we can check it. '
        from training.reflection_tutor import respond
        fallback = lead + intended + detail + ("The engine's reply is " + pending['reply'] + '. ' if pending.get('reply') else '') + concept_guide(state['weakness']['name'])['habit']
        pending['response'] = respond(board, move, explanation, state['weakness']['name'],
                                      pending.get('kind', 'Reconsider the skill objective.'),
                                      concept_guide(state['weakness']['name'])['habit'], pending.get('reply') or '', fallback)
        diagnosis = 'needs_starting_help' if intent == 'unsure' else 'destination_safety' if attackers else 'single_target' if len(targets) == 1 else 'objective_mismatch'
        state.setdefault('learning_events', []).append({'type': 'reflection', 'intent': intent, 'diagnosis': diagnosis})
        state['learning_events'] = state['learning_events'][-100:]
        # Explaining a rejected move is diagnostic, not requested move help.
        # Keep free text session-local; diagnosis drives later assistance.
        ex['messages'] += [{'role': 'user', 'content': explanation or intent}, {'role': 'assistant', 'content': pending['response']}]
        pending['help'] = 'basics' if intent == 'unsure' else 'safety' if attackers else 'hint'
        coach['suggested_lesson'] = pending['help']
        state['difficulty'] = max(1, state['difficulty'] - 1) if ex['attempts'] >= 3 else state['difficulty']
    save(state)
    return public(state)
