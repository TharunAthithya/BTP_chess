"""Adaptive curriculum sessions. Engine-selected moves; no scripted solutions."""
import json
import re
import time
import uuid
from itertools import chain
import chess
import chess.engine
import database
from training import improve_service as base
from training import skill_mastery as mastery
from training import learn_curriculum as curriculum
from training import tier_progress

from training.skill_registry import PACKS as SKILLS
from services.lab_trace import record_decision

def catalog(user):
    base.setup()
    output=[]
    for key, definition in SKILLS.items():
        row=database.query_one('SELECT id, state, updated_at FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1', (user, 'curriculum:2:'+key))
        state=json.loads(row['state']) if row else None
        level=state['level'] if state else 1
        ex=(state or {}).get('exercise', {})
        output.append(dict(definition, tiers=tier_progress.summary(user,key), key=key, level=level, session_id=row['id'] if row else None,
                           updated_at=row['updated_at'] if row else None,
                           idea=base.CONCEPT_GUIDES[key]['meaning'], habit=base.CONCEPT_GUIDES[key]['habit'],
                           lesson_passed=bool(state) and (level > 1 or bool(ex.get('lesson_passed'))),
                           mastery=mastery.estimate(user,key,max(2,level))))
    return output


def line_opportunity(board, pv, kind, player, horizon=10):
    """Validate an opportunity along an engine line; never assert all replies force it."""
    b=board.copy(); count=0
    for move in pv[:horizon*2]:
        if move not in b.legal_moves: break
        if b.turn==player:
            count+=1
            if base.theme_matches(b,move,kind): return count
        b.push(move)
    return None


def analyze(engine, board, multipv=1):
    result = engine.analyse(board, chess.engine.Limit(time=.15, depth=20), multipv=multipv)
    return result if isinstance(result, list) else [result]


def board_checked_advice(state):
    """Only suggest a move the current exercise would accept as skill relevant."""
    board = chess.Board(state['exercise']['fen'])
    if board.is_game_over():
        return 'This position is over. Finish the attempt to see the result.'
    kind = state['skill']
    player = board.turn
    with base.managed_engine() as engine:
        infos = analyze(engine, board, 5)
        if not infos or not infos[0].get('pv'):
            return 'I could not verify a skill-related move on this board. Try a fresh position.'
        best = infos[0]['score'].pov(player).score(mate_score=100000)
        candidates = []
        for info in infos:
            pv = info.get('pv', [])
            if pv and pv[0] in board.legal_moves:
                candidates.append(pv[0])
        # The motif may be absent from the engine's top five, so check legal
        # skill moves separately. Never fall back to an unrelated engine move.
        candidates.extend(m for m in board.legal_moves if base.theme_matches(board, m, kind) and m not in candidates)
        move = None
        for candidate in candidates:
            after = board.copy(); after.push(candidate)
            analysis = analyze(engine, after)[0] if not after.is_game_over() else None
            score = analysis['score'].pov(player).score(mate_score=100000) if analysis else (100000 if after.is_checkmate() and after.outcome().winner == player else 0)
            if best - score > 100:
                continue
            target = base.theme_matches(board, candidate, kind)
            future = line_opportunity(after, analysis.get('pv', []), kind, player, 12) if analysis else None
            if target or state['exercise'].get('achieved') or (state['level'] == 3 and future is not None):
                # Reuse the practice evaluator's relevance and score threshold.
                move = candidate
                break
    if move is None:
        return 'I cannot verify a sound move that advances this skill from this board. Review the skill goal or try a fresh position; I will not suggest an unrelated move.'
    piece = board.piece_at(move.from_square)
    name = chess.piece_name(piece.piece_type).capitalize()
    san = board.san(move)
    origin = chess.square_name(move.from_square)
    destination = chess.square_name(move.to_square)
    response = f'For {state["skill"]} practice on the current board, move your {name} from {origin} to {destination} ({san}). This is a verified skill-related move here.'
    if state['skill'] == 'mate':
        response += ' Check which squares the opposing king can escape to after the move.'
    progress = curriculum.progress(state)
    if progress and not progress['ready']:
        response += ' ' + progress['detail']
    return response


def requests_move_help(message):
    """Distinguish a request for an actionable move from a concept question."""
    text = message.lower().strip()
    return bool(re.search(r'\b(hint|clue|suggest|recommend|best move|next move|which move|what move|where (?:should|can) i move|what (?:should|do) i (?:play|move|do)|what now|help me (?:move|play|find)|show (?:me )?(?:the )?move|give (?:me )?(?:the )?answer)\b', text))


def select_reply(engine, board, kind, horizon=10, challenge=0.):
    """Sound candidate filter followed by concept relevance; no illegal fallback."""
    if board.is_game_over(): return None
    infos=analyze(engine,board,5)
    best=infos[0]['score'].pov(board.turn).score(mate_score=100000)
    pool=[]
    for info in infos:
        pv=info.get('pv', [])
        if not pv or pv[0] not in board.legal_moves: continue
        loss=best-info['score'].pov(board.turn).score(mate_score=100000)
        if loss > max(10,60-50*challenge): continue
        opportunity=line_opportunity(board,pv,kind,not board.turn,horizon)
        pool.append((100 if opportunity else 0, -loss, pv[0]))
    if not pool: raise ValueError('A legal opponent reply could not be verified. Please retry.')
    return max(pool,key=lambda item:item[:2])[2]


def configure_opponent_strength(engine, user_id):
    """Apply the saved Play strength to a Learn full-game opponent when supported."""
    from services.adaptive_strength import get_strength_profile
    rating=int(get_strength_profile(user_id)['bot_target_rating'])
    options=getattr(engine,'options',{})
    try:
        if 'UCI_LimitStrength' in options and 'UCI_Elo' in options:
            elo=options['UCI_Elo']; minimum=int(elo.min or rating); maximum=int(elo.max or rating)
            if rating>=minimum:
                engine.configure({'UCI_LimitStrength':True,'UCI_Elo':min(maximum,rating)})
            elif 'Skill Level' in options:
                skill=round((max(600,min(minimum,rating))-600)/max(1,(minimum-600)/6))
                engine.configure({'UCI_LimitStrength':False,'Skill Level':max(0,min(6,skill))})
        elif 'Skill Level' in options:
            engine.configure({'Skill Level':max(0,min(20,round((rating-600)/110)))})
    except (chess.engine.EngineError, ValueError, TypeError):
        # A playable engine is more important than strength limiting. Candidate
        # filtering below still keeps replies sound and skill-relevant.
        pass
    return rating


def generate_full_game(state):
    """Level 4 starts a real game; only the opponent policy is skill-focused."""
    board=chess.Board()
    from services.adaptive_strength import get_strength_profile
    rating=int(get_strength_profile(state['user_id'])['bot_target_rating'])
    state['exercise']={
        'id':str(uuid.uuid4()),'fen':board.fen(),'initial_fen':board.fen(),
        'player_color':'w','attempts':0,'hints':0,'revealed':False,'plies':0,
        'complete':False,'feedback':'Play a complete game. Aura will favour sound lines that test this skill.',
        'messages':[],'responses':{},'started_at':time.time(),'achieved':False,
        'opportunities':0,'skill_successes':0,'missed_opportunities':0,'mistakes':0,
        'demo_index':-1,'family':'full-game:'+state['skill'],'phase':'practice',
        'mode':'full_game','bot_rating':rating,'move_history':[],'game_result':None,
    }


def generate(state):
    level=state['level']; kind=state['skill']; used=set(state.get('seen', []))
    challenge=state.get('challenge',0.)
    if level==4:
        generate_full_game(state)
        return
    for row in database.query_all('SELECT state FROM improve_sessions WHERE user_id=?',(state['user_id'],)):
        used.update(json.loads(row['state']).get('seen',[]))
    deadline=time.monotonic()+45
    search_started=time.monotonic(); checked=0
    with base.managed_engine() as engine:
        # Basic examples use the existing legal constructor. Rich positions come
        # from legal history, then must pass a concrete engine-line motif test.
        from training.skill_positions import candidates as seeded_candidates
        varied_mates = state.get('version') != 2 and state.get('source') == 'learn' and kind == 'mate' and level in (2, 3)
        source = (curriculum.mate_candidates(state) if varied_mates else
                  ((b, None) for b in (base.candidates(kind,1) if level<=2 else chain(seeded_candidates(kind),base.candidates(kind,3)))))
        minimum_pieces = 3 if varied_mates or kind == "endgame" else 12 + int(challenge*3)
        for board, curriculum_key in source:
            if time.monotonic()>deadline: break
            checked+=1
            if base.canonical(board) in used: continue
            if level>=3 and len(board.piece_map()) < minimum_pieces: continue
            if level<=2 and not any(base.theme_matches(board,m,kind) for m in board.legal_moves): continue
            info=analyze(engine,board)[0]; pv=info.get('pv',[])
            if not pv or info['score'].pov(board.turn).score(mate_score=100000)<-100: continue
            distance=line_opportunity(board,pv,kind,board.turn,12)
            if distance is None: continue
            # Mine later starting points from a verified engine line, so a
            # long plan also supplies a short preparation exercise.
            if level == 3 and distance > 4:
                offset = (distance-4)*2
                for m in pv[:offset]: board.push(m)
                pv = pv[offset:]
                info = analyze(engine,board)[0]
                pv = info.get('pv', [])
                distance=line_opportunity(board,pv,kind,board.turn,12)
                if distance is None or len(board.piece_map()) < minimum_pieces: continue
            if base.canonical(board) in used: continue
            if level<=2 and distance!=1: continue
            if level==3 and not 2<=distance<=5: continue
            family = mastery.structural_family(board)
            if curriculum.needs_new_family(state, family): continue
            state['seen']=(state.get('seen',[])+[base.canonical(board)])[-400:]
            demo=[]; b=board.copy()
            for m in pv[:min(6,len(pv))]:
                if m not in b.legal_moves: break
                label=b.san(m); before=b.copy(); b.push(m)
                rings=[chess.square_name(s) for s in b.attacks(m.to_square) if b.color_at(s)==b.turn]
                demo.append({'fen':b.fen(),'text':label+' · '+('Notice the targets.' if base.theme_matches(before,m,kind) else 'Watch the reply.'),
                             'move':{'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square),'uci':m.uci()},'rings':rings})
            applied_intro = state.get('version') == 2 and level == 3 and not state.get('applied_intro_done') and not state.get('review_mode')
            state['exercise']={'id':str(uuid.uuid4()),'fen':board.fen(),'initial_fen':board.fen(),
                'player_color':'w' if board.turn else 'b','attempts':0,'hints':0,'revealed':False,'plies':0,
                'complete':False,'feedback':'','messages':[],'responses':{},'started_at':time.time(),
                'distance':distance,'achieved':False,'opportunities':0,'mistakes':0,'demo_frames':demo,
                'demo_index':-1,'family':family,'phase':'demo' if level==1 or applied_intro else 'practice'}
            if applied_intro:
                state['exercise']['applied_intro'] = True
            if not applied_intro and state.get('version') == 2 and level in (2, 3) and state.get('review_mode') not in ('quick', 'remediation') and not any(r.get('level') == level for r in state['results']):
                exercise = state['exercise']
                exercise['guided_start'] = True
                exercise['rings'] = [chess.square_name(pv[0].from_square)]
                exercise['feedback'] = 'Guided example. This board helps you learn the idea; independent tier credit begins on the next fresh board. '+base.CONCEPT_GUIDES[kind]['steps'][0]
            if curriculum_key: state['exercise']['curriculum_key'] = curriculum_key
            first=pv[0]; shown=board.copy(); shown.push(first)
            answers=[chess.square_name(s) for s in shown.attacks(first.to_square) if shown.color_at(s)==shown.turn and shown.piece_type_at(s) in [chess.KING,chess.QUEEN,chess.ROOK]] if kind=='fork' else [chess.square_name(first.to_square)]
            state['exercise']['checkpoint']={'answers':answers,'found':[], 'passed':False,
                'question':'Select two valuable pieces the knight attacks.' if kind=='fork' else 'Select the square where the first teaching move lands.'}
            line=[]; replay=board.copy()
            for m in pv[:6]:
                if m not in replay.legal_moves: break
                line.append(replay.san(m)); replay.push(m)
            record_decision(state['user_id'], 'exercise_selected', {
                'skill': kind, 'level': level, 'fen': board.fen(), 'family': family, 'review_mode': state.get('review_mode'),
                'engine_line': line, 'skill_move_at_ply': distance, 'guided_example': bool(state['exercise'].get('guided_start')),
                'lesson_first': state['exercise']['phase'] == 'demo', 'positions_checked': checked,
                'search_seconds': round(time.monotonic()-search_started, 2),
                'why': (f'Engine line plays the {SKILLS[kind]["name"].lower()} idea at your move {distance}; position not seen before by this player; '
                        f'structure family {family}' + (' (a new structure was required for stage variety)' if level in (2, 3) else '') + '.')},
                session_id=state['id'], exercise_id=state['exercise']['id'])
            return
    raise ValueError('No fresh position meeting this level’s skill and complexity checks was found. Retry to search again; your progress is saved.')


def public(state):
    tier_progress.reconcile(state)
    tiers = tier_progress.summary(state['user_id'], state['skill'])
    result={k:v for k,v in state.items() if k not in ['user_id','seen']}
    result['mastery']=mastery.estimate(state['user_id'],state['skill'],max(2,state['level']))
    ex=dict(state['exercise']); ex.pop('responses',None)
    if state['skill'] == 'mate' and state['level'] == 2 and ex['phase'] == 'practice':
        ex['pattern'] = curriculum.MATE_PATTERNS[curriculum.mate_key(ex)]
    ex.pop('bot_rating',None)
    ex.pop('distance',None)
    ex.pop('curriculum_key',None)
    if 'checkpoint' in ex: ex['checkpoint']={k:v for k,v in ex['checkpoint'].items() if k!='answers'}
    # Solutions are withheld from practice clients until explicitly requested.
    if ex['phase']!='demo': ex.pop('demo_frames',None)
    if (state.get('source') == 'learn' or ex.get('applied_intro')) and ex['phase'] == 'demo':
        from training.learn_lessons import lesson
        teaching = lesson(state)
        if teaching:
            ex['lesson'] = {k: v for k, v in teaching.items() if k != 'correct'}
    result['exercise']=ex
    result['definition']=SKILLS[state['skill']]
    result['habit']=base.CONCEPT_GUIDES[state['skill']]['habit']
    result['stage_progress'] = curriculum.progress(state)
    if state.get('version') == 2 and state['level'] in (2, 3):
        tier = state['level'] - 1
        required = 3 if tier == 1 else 4
        with database.get_connection() as conn:
            count = conn.execute('SELECT COUNT(DISTINCT family) FROM learning_tier_evidence WHERE user_id=? AND skill=? AND tier=? AND independent=1', (state['user_id'], state['skill'], tier)).fetchone()[0]
        count = min(required, count)
        result['stage_progress'] = dict(ready=tiers[tier-1]['completed'], percent=round(100*count/required),
            summary=f'{count} of {required} different positions solved independently.',
            detail=('Guided examples and boards where Aura showed the move are practice. Questions and clues are free.' if ex.get('guided_start') or ex.get('hints') else 'Self-correction after a wrong move can still earn credit. Solve distinct positions without move help.'), items=[dict(key='structures',label='Position structures',completed=count,required=required)])
    result['tiers'] = tiers
    result['tier'] = max(1, state['level'] - 1)
    return result


def start_beginner(user, skill):
    """Open Foundation without replacing an advanced curriculum session."""
    import copy
    current = start(user, skill)
    if current['level'] <= 2:
        return current
    row = database.query_one(
        'SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1',
        (user, 'beginner:' + skill))
    if row:
        state = json.loads(row['state'])
        if state['level'] <= 2:
            return public(state)
    state = copy.deepcopy(load(current['id'], user))
    state.update(id=str(uuid.uuid4()), level=1, results=[], review_mode='remediation')
    state['weakness'] = {**state['weakness'], 'key': 'beginner:' + skill}
    generate(state)
    base.save(state)
    return public(state)


def start(user,skill):
    if skill not in SKILLS: raise ValueError('This concept is not available.')
    base.setup()
    row=database.query_one('SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1',(user,'curriculum:2:'+skill))
    if row:
        state=json.loads(row['state'])
        if state.get('level')==4 and state.get('exercise',{}).get('mode')!='full_game' and not state.get('exercise',{}).get('complete'):
            generate_full_game(state); base.save(state)
        return public(state)
    state={'id':str(uuid.uuid4()),'user_id':user,'source':'learn','version':2,'skill':skill,'level':1,
           'weakness':{'key':'curriculum:2:'+skill,'name':SKILLS[skill]['name']},'results':[],'seen':[]}
    generate(state); base.save(state)
    return public(state)


def load(sid,user):
    base.setup()
    row=database.query_one('SELECT state FROM improve_sessions WHERE id=? AND user_id=?',(sid,user))
    if not row: raise ValueError('Learning session not found for this player.')
    state=json.loads(row['state'])
    if state.get('source') not in ['learn', 'improve_adaptive']: raise ValueError('This is not an adaptive learning session.')
    if state.get('level')==4 and state.get('exercise',{}).get('mode')!='full_game' and not state.get('exercise',{}).get('complete'):
        generate_full_game(state); base.save(state)
    return state


def finish(state,success):
    ex=state['exercise']
    if ex['complete']: return
    ex['complete']=True
    full_game=ex.get('mode')=='full_game'
    independent=success and not ex['hints'] and not ex['revealed'] and not ex.get('guided_start') and (
        ex.get('missed_opportunities',0)==0 if full_game else True)
    # One observation per exercise, not one per correlated ply/retry.
    if ex['opportunities']:
        recognized=(ex.get('skill_successes',0)/ex['opportunities']) if full_game else float(ex['achieved'] and not ex['hints'])
        mastery.record(state['user_id'],state['skill'],state['level'],ex['id'],
            {'recognition':recognized, 'execution':float(success),
             'planning':recognized if full_game else max(0,1-ex['mistakes']/max(1,ex['attempts'])) if state['level']>=3 else None,
             'conversion':float(success) if ex['achieved'] else None,'independence':float(independent)},
            independent,ex['family'],ex.get('recognition_seconds'))
    result='no_opportunity' if full_game and not ex['opportunities'] else 'self_corrected' if independent and ex['mistakes'] else 'independent' if independent else 'assisted' if success else 'needs_review'
    if state.get('version') == 2 and (ex['opportunities'] or independent):
        tier_progress.record(state, independent)
    before_progress = curriculum.progress(state) if state.get('version') != 2 else None
    support = 'move_shown' if (ex['hints'] or ex['revealed']) else 'guided_example' if ex.get('guided_start') else 'none'
    record = {'outcome':result,'level':state['level'],'game_result':ex.get('game_result'),
              'exercise_id':ex['id'], 'position_key':base.canonical(chess.Board(ex['initial_fen'])), 'family':ex['family'],
              'support':support, 'mistakes':ex.get('mistakes',0), 'completed_at':time.time()}
    record_decision(state['user_id'], 'exercise_finished', {
        'outcome': result, 'support': support, 'success': bool(success), 'independent': bool(independent), 'attempts': ex.get('attempts', 0),
        'mistakes': ex.get('mistakes', 0), 'move_shown': bool(ex['hints'] or ex['revealed']), 'clues': ex.get('nudges', 0),
        'tier': max(1, state['level']-1), 'tier_evidence_recorded': bool(state.get('version') == 2 and (ex['opportunities'] or independent)),
        'mastery_observation_recorded': bool(ex['opportunities'])}, session_id=state['id'], exercise_id=ex['id'])
    if state['skill'] == 'mate' and state['level'] == 2:
        record['curriculum_key'] = curriculum.mate_key(ex)
    state['results'].append(record)
    state['challenge']=round(max(0.,min(1.,state.get('challenge',0.)+(.12 if independent else -.15))),2)
    if full_game:
        ex['feedback']='Full game complete. Skill-transfer evidence has been saved.' if ex['opportunities'] else 'Full game complete. No verified skill opportunity appeared, so your skill score was not changed.'
    else:
        ex['feedback']='Idea demonstrated. Your next position will adapt to this evidence.' if success else 'Let’s revisit this idea in a fresh position. This attempt needed support.'
        if state.get('version') == 2:
            if independent:
                ex['feedback'] = ('Self-corrected solve credited. You recovered without a move hint. ' if ex['mistakes'] else 'Independent solve credited for this tier. ') + 'Try a fresh position to build the required variety.'
            elif success and ex.get('guided_start'):
                ex['feedback'] = 'Guided example complete. This board was marked as guided from the start; the next fresh board can earn independent credit.'
            elif success:
                ex['feedback'] = 'Board completed after Aura showed the move. Try a fresh board and find the move yourself to earn credit; questions and clues stay free.'
            elif ex['opportunities']:
                ex['feedback'] = 'This board did not meet the skill goal. No independent credit was earned; try a fresh position.'
            if state['level'] in (2, 3):
                evidence = public(state)['stage_progress']
                ex['feedback'] += ' ' + evidence['summary']
                if evidence['ready']:
                    ex['feedback'] += ' Tier complete; continue to the next step.'
        progress = curriculum.progress(state)
        if before_progress and progress:
            stage_mate = state.get('source') == 'learn' and state['skill'] == 'mate' and state['level'] == 2
            if success and (independent or stage_mate):
                added = sum(item['completed'] for item in progress['items']) > sum(item['completed'] for item in before_progress['items'])
                ex['feedback'] = ('Checkmate completed and counted.' if added and stage_mate else
                                  'Correct. This example counts toward your stage.' if added else
                                  'Checkmate completed, but this position or pattern was already counted.' if stage_mate else
                                  'Correct. This pattern is already credited; your next example will cover a remaining requirement.')
            elif success:
                ex['feedback'] = 'Correct with support. Because a hint or retry was used, this is practice; solve a fresh example independently to earn stage credit.'
            else:
                ex['feedback'] = ('No checkmate was completed, so this position did not add a credit. Your earlier credits are saved.' if stage_mate else
                                  'This attempt is not complete independently yet. Your earlier stage credit is kept; try a fresh example.')
            ex['feedback'] += ' ' + progress['summary']
            if progress['ready']: ex['feedback'] += ' Stage complete — you can continue.'


def finish_full_game(state, board, player):
    ex=state['exercise']; outcome=board.outcome()
    if outcome is None:
        ex['game_result']='ended'
    elif outcome.winner is None:
        ex['game_result']='draw'
    else:
        ex['game_result']='win' if outcome.winner==player else 'loss'
    finish(state,ex.get('skill_successes',0)>0)


def move_full_game(state, uci, fen, rid, active_seconds=None):
    ex=state['exercise']
    if rid in ex['responses']: return public(state)
    if ex['complete'] or ex.get('reflection') or fen!=ex['fen']:
        raise ValueError('The game changed or coaching is active. Refresh before moving.')
    board=chess.Board(fen); move=chess.Move.from_uci(uci); player=ex['player_color']=='w'
    if board.turn!=player or move not in board.legal_moves: raise ValueError('Choose a legal move for your side.')
    kind=state['skill']
    with base.managed_engine() as engine:
        before=analyze(engine,board)[0]
        available=line_opportunity(board,before.get('pv',[]),kind,player,1)==1
        after=board.copy(); notation=after.san(move); after.push(move)
        infos=analyze(engine,after) if not after.is_game_over() else []
        value=lambda info:info['score'].pov(player).score(mate_score=100000)
        final_value=100000 if after.is_checkmate() and after.outcome().winner==player else -100000 if after.is_checkmate() else 0
        loss=max(0,value(before)-(value(infos[0]) if infos else final_value))
        target=base.theme_matches(board,move,kind)
        ex['attempts']+=1
        if available:
            ex['opportunities']+=1
            if active_seconds is not None and 'recognition_seconds' not in ex:
                ex['recognition_seconds']=min(600.,max(0.,active_seconds))
        if loss>150:
            ex['mistakes']+=1
            ex['reflection']={'san':notation,'preview_fen':after.fen(),'from':chess.square_name(move.from_square),
                'to':chess.square_name(move.to_square),'reason':'The engine found a substantially stronger continuation. Explain your plan or retry the move.'}
            ex['feedback']='Aura has paused while you reconsider this move.'
        else:
            ex['plies']+=1; ex['move_history'].append(notation)
            ex['last_move']={'from':chess.square_name(move.from_square),'to':chess.square_name(move.to_square)}
            if target:
                ex['skill_successes']+=1; ex['achieved']=True
                if not available: ex['opportunities']+=1
            elif available:
                ex['missed_opportunities']+=1
            if after.is_game_over():
                ex['fen']=after.fen(); finish_full_game(state,after,player)
            else:
                configure_opponent_strength(engine,state['user_id'])
                reply=select_reply(engine,after,kind,horizon=12,challenge=state.get('challenge',0.))
                if reply is None or reply not in after.legal_moves: raise ValueError('Aura could not verify a legal reply. Retry your move.')
                response=after.san(reply); after.push(reply); ex['move_history'].append(response)
                ex['fen']=after.fen(); ex['last_move']={'from':chess.square_name(reply.from_square),'to':chess.square_name(reply.to_square)}
                ex['feedback']=f'{notation}. Aura replies {response}. Continue the full game and watch for {SKILLS[kind]["name"].lower()}.'
                if after.is_game_over(): finish_full_game(state,after,player)
        ex['responses'][rid]=True
    base.save(state); return public(state)


def move(state,uci,fen,rid,active_seconds=None):
    ex=state['exercise']
    if ex.get('mode')=='full_game':
        return move_full_game(state,uci,fen,rid,active_seconds)
    if rid in ex['responses']: return public(state)
    if ex['complete'] or ex['phase']!='practice' or ex.get('reflection') or fen!=ex['fen']: raise ValueError('The position changed or coaching is active. Refresh before moving.')
    b=chess.Board(fen); m=chess.Move.from_uci(uci)
    player=ex['player_color']=='w'
    if b.turn!=player or m not in b.legal_moves: raise ValueError('Choose a legal move for your side.')
    kind=state['skill']
    with base.managed_engine() as engine:
        before=analyze(engine,b)[0]; after=b.copy(); notation=after.san(m); after.push(m)
        infos=analyze(engine,after) if not after.is_game_over() else []
        value=lambda info:info['score'].pov(player).score(mate_score=100000)
        loss=max(0,value(before)-(value(infos[0]) if infos else (100000 if after.is_checkmate() else 0)))
        target=base.theme_matches(b,m,kind)
        available=line_opportunity(b,before.get('pv',[]),kind,player,1)==1
        future=line_opportunity(after,infos[0].get('pv',[]),kind,player,12) if infos else None
        if state['level'] == 3 and not target and not ex['achieved'] and future is None and infos:
            alternatives=analyze(engine,after,3)
            future=next((distance for info in alternatives
                         if (distance := line_opportunity(after,info.get('pv',[]),kind,player,12)) is not None),None)
        ex['attempts']+=1
        if available:
            ex['opportunities']+=1
            if active_seconds is not None and 'recognition_seconds' not in ex:
                ex['recognition_seconds']=min(600.,max(0.,active_seconds))
        relevant=target or ex['achieved'] or future is not None
        if loss>100 or not relevant:
            ex['mistakes']+=1
            ex['reflection']={'san':notation,'preview_fen':after.fen(),'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square),
                'reason':'The engine found a stronger reply.' if loss>100 else 'The checked continuation no longer contains the skill. Describe your plan or try another move.'}
            ex['feedback']='What is the idea of this move?'
        else:
            from training.learn_explain import describe
            ex.setdefault('line',[]).append(describe(b.copy(),m,player,SKILLS[kind]['name'] if target else None))
            previously=ex['achieved']; ex['achieved'] |= target; ex['plies']+=1
            if target and not available: ex['opportunities']+=1
            ex['last_move']={'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square)}
            if after.is_game_over() or (ex['achieved'] and (previously or kind=='mate')):
                ex['fen']=after.fen()
                outcome=after.outcome()
                # Winning material can leave a bare king and minor piece: a technical draw, but the idea succeeded.
                finish(state,ex['achieved'] and (outcome is None or outcome.winner==player or outcome.termination==chess.Termination.INSUFFICIENT_MATERIAL))
            else:
                reply=infos[0]['pv'][0] if ex['achieved'] else select_reply(engine,after,kind,challenge=state.get('challenge',0.))
                ex['line'].append(describe(after.copy(),reply,player))
                response=after.san(reply); after.push(reply); ex['fen']=after.fen()
                ex['last_move']={'from':chess.square_name(reply.from_square),'to':chess.square_name(reply.to_square)}
                ex['feedback']=f'{notation}. Aura replies {response}. '+('Now secure the result.' if target else f'That sound move keeps a {SKILLS[kind]["name"].lower()} opportunity in reach. Reassess the board and continue your plan.')
                if after.is_game_over(): finish(state,False)
                elif ex['plies']>=20: finish(state,False)
        record_decision(state['user_id'], 'player_move', {
            'move': notation, 'fen_before': fen, 'evaluation_loss_cp': loss, 'used_skill': bool(target), 'opportunity_available': bool(available),
            'skill_still_reachable_in_plies': future, 'accepted': not ex.get('reflection'), 'reflection_reason': (ex.get('reflection') or {}).get('reason'),
            'reply': ex.get('last_move') if not ex.get('reflection') else None, 'board_finished': ex['complete']},
            session_id=state['id'], exercise_id=ex['id'])
        if ex['complete'] and ex['achieved']:
            # Show the player why the idea works: their move, then the engine's best line.
            from training.learn_explain import explain
            ex['explain']=explain(engine,analyze,ex['initial_fen'],ex.get('line',[]),ex['fen'],player)
        ex['responses'][rid]=True
    base.save(state); return public(state)


def tutor(state, question):
    """Ask the board-grounded tutor. Returns (answer, effects); the caller applies hint/reveal effects."""
    from training.skill_tutor import respond
    tier = max(1, state['level'] - 1)
    standing = tier_progress.summary(state['user_id'], state['skill'])[tier - 1]
    state['_progress'] = {'stage': ['Learn the idea', 'Practise with guidance', 'Apply independently'][tier - 1],
                          'summary': f"{standing['solved']} of {standing['required']} {'games' if tier == 3 else 'positions'} credited in this stage.",
                          'clues_given_on_this_board': state['exercise'].get('nudges', 0),
                          'move_shown_on_this_board': bool(state['exercise'].get('hints')),
                          'rule': 'Questions, clues and checking your own ideas are free. A board only stops earning credit if Aura shows you the move.'}
    try:
        with base.managed_engine() as engine:
            answer, effects, understood = respond(state, question, engine, analyze)
    finally:
        state.pop('_progress', None)
    record_decision(state['user_id'], 'tutor_answer', {
        'question': question, 'intent': understood['intent'], 'restated': understood['restated'], 'understood_by': understood.get('source'),
        'moves_named': understood['moves'], 'answer_by': understood.get('answer_by'), 'rejected_drafts': understood.get('rejections', []),
        'facts_used': understood.get('facts_keys', []), 'effects': effects, 'answer': answer},
        session_id=state['id'], exercise_id=state['exercise']['id'])
    return answer, effects


def action(state,action,exercise_id,answer=''):
    ex=state['exercise']
    if exercise_id!=ex['id']: raise ValueError('The exercise changed. Reload before continuing.')
    if action in ('review', 'quick_review'):
        try:
            tier = int(answer)
        except ValueError:
            raise ValueError('Choose a valid tier.')
        return public(tier_progress.review(state, tier, generate, base.save, action=='quick_review'))
    if action in ['lesson_next', 'lesson_back', 'lesson_reset', 'lesson_answer', 'lesson_chat']:
        if (state.get('source') != 'learn' and not ex.get('applied_intro')) or ex['phase'] != 'demo':
            raise ValueError('No guided lesson is active.')
        from training.learn_lessons import lesson
        teaching = lesson(state)
        if not teaching: raise ValueError('This lesson could not be prepared. Please choose another skill.')
        index = teaching['index']
        if action == 'lesson_next': ex['lesson_index'] = min(3, index + 1)
        elif action == 'lesson_back': ex['lesson_index'] = max(0, index - 1)
        elif action == 'lesson_reset':
            ex.update(lesson_index=0, lesson_passed=False, lesson_feedback='')
        elif action == 'lesson_answer':
            if index != 3: raise ValueError('Read the explanation before answering.')
            if answer not in [c['id'] for c in teaching['choices']]: raise ValueError('Choose one of the lesson answers.')
            ex['lesson_passed'] = answer == teaching['correct']
            ex['lesson_feedback'] = ('Exactly. Let’s find this idea on a fresh board.' if ex['lesson_passed'] else 'Let’s look at why: ' + teaching['steps'][2]['text'])
        else:
            if not answer.strip(): raise ValueError('Ask a question about this position.')
            text, _ = tutor(state, answer)
            ex['messages'] += [{'role':'user','content':answer}, {'role':'assistant','content':text}]
    elif action=='demo_next':
        if ex['phase']!='demo': raise ValueError('No demonstration is active.')
        ex['demo_index']=min(len(ex['demo_frames'])-1,ex['demo_index']+1)
    elif action=='demo_reset':
        if ex['phase']!='demo': raise ValueError('No demonstration is active.')
        ex['demo_index']=-1
    elif action=='demo_check':
        if ex['phase']!='demo': raise ValueError('No demonstration is active.')
        ex['demo_index']=0
    elif action=='practice':
        if ex['phase']!='demo': raise ValueError('Watch the demonstration first.')
        if state.get('source') == 'learn' or ex.get('applied_intro'):
            if not ex.get('lesson_passed'): raise ValueError('Finish the lesson check first.')
        elif not ex.get('checkpoint',{}).get('passed'): raise ValueError('Complete the visual check first.')
        if ex.get('applied_intro'):
            state['applied_intro_done'] = True
            generate(state)
        else:
            state['level']=max(2,state['level']); generate(state)
    elif action=='recognize':
        if ex['phase']!='demo' or ex['demo_index']!=0: raise ValueError('Return to the first demonstration move for this check.')
        check=ex['checkpoint']
        if answer in check['answers']:
            check['found']=list(dict.fromkeys(check['found']+[answer]))
            check['passed']=len(check['found'])>=min(2,len(check['answers']))
            ex['feedback']='Yes. '+('Now try the idea in a fresh position.' if check['passed'] else 'Find the other target.')
        else: ex['feedback']='Look again at the first move and its attacks.'
    elif action=='next':
        if state.get('review_mode') == 'quick' and ex['complete']:
            raise ValueError('Quick refresh complete. Return to your skills.')
        if not ex['complete']: raise ValueError('Complete or end this exercise first.')
        evidence=curriculum.progress(state) or mastery.estimate(state['user_id'],state['skill'],state['level'])
        if state.get('version') == 2:
            tier = max(1, state['level'] - 1)
            earned = tier_progress.summary(state['user_id'], state['skill'])[tier-1]['completed']
            if earned and state['level'] < 4 and not state.get('review_mode'):
                state['level'] += 1
        elif evidence['ready'] and state['level']<4:
            state['level']+=1
            state['challenge']=0.
        elif state.get('source') != 'learn' and len(state['results'])>=3 and all(r['outcome']=='needs_review' for r in state['results'][-3:]): state['level']=max(2,state['level']-1)
        generate(state)
    elif action=='retry':
        if not ex.get('reflection'): raise ValueError('No move is awaiting reflection.')
        ex.pop('reflection'); ex['feedback']='Position restored. Reconsider your plan.'
    elif action=='reflect':
        if not ex.get('reflection'): raise ValueError('No move is awaiting reflection.')
        if ex['reflection'].get('response'): return public(state)
        from training.improve_coaching import facts
        b=chess.Board(ex['fen']); pending=ex['reflection']
        # The pending FEN is authoritative for promotion as well as ordinary moves.
        m=next((m for m in b.legal_moves if chess.square_name(m.from_square)==pending['from'] and chess.square_name(m.to_square)==pending['to'] and b.san(m)==pending['san']),None)
        detail=facts(b,m)[3] if m else ''
        from training.reflection_tutor import respond
        fallback=detail+' '+pending['reason']+' '+base.CONCEPT_GUIDES[state['skill']]['habit']
        ex['reflection']['response']=respond(b,m,answer,state['skill'],pending['reason'],base.CONCEPT_GUIDES[state['skill']]['habit'],fallback=fallback) if m else fallback
        ex['reflection']['explained'] = True
        ex['messages'] += [{'role':'user','content':answer},{'role':'assistant','content':ex['reflection']['response']}]
    elif action=='end':
        if ex['complete'] or ex['phase']!='practice': raise ValueError('No practice is active.')
        ex.pop('reflection',None)
        if ex.get('mode')=='full_game':
            ex['game_result']='ended'; finish(state,ex.get('skill_successes',0)>0)
        else: finish(state,False)
    elif action == 'chat':
        if ex['complete'] or ex['phase']!='practice' or ex.get('reflection'): raise ValueError('Finish the current coaching step first.')
        if not answer.strip(): raise ValueError('Ask a question about this position.')
        text, effects = tutor(state, answer)
        if effects['hint']: ex['hints'] += 1
        if effects.get('nudge'): ex['nudges'] = ex.get('nudges', 0) + 1
        if effects['revealed']: ex['revealed'] = True
        if effects['rings']: ex['rings'] = effects['rings']
        ex['messages'] += [{'role':'user','content':answer},{'role':'assistant','content':text}]
    elif action == 'hint':
        if ex['complete'] or ex['phase']!='practice' or ex.get('reflection'): raise ValueError('Finish the current coaching step first.')
        # Clues are free: they nudge toward the idea but never show the move, so credit is unaffected.
        ex['nudges'] = ex.get('nudges', 0) + 1
        text = base.CONCEPT_GUIDES[state['skill']]['steps'][min(ex['nudges']-1,2)]
        if ex['nudges'] >= 3:
            with base.managed_engine() as engine:
                board = chess.Board(ex['fen'])
                move = analyze(engine,board)[0]['pv'][0]
                ex['rings'] = [chess.square_name(move.from_square)]
                text += ' Compare the legal moves of the highlighted piece.'
        ex['messages'] += [{'role':'user','content':answer or 'A clue, please.'},{'role':'assistant','content':text}]
        ex['feedback']=text
    else: raise ValueError('Unknown learning action.')
    base.save(state);return public(state)
