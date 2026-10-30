"""Adaptive curriculum sessions. Engine-selected moves; no scripted solutions."""
import json
import time
import uuid
from itertools import chain
import chess
import chess.engine
import database
from training import improve_service as base
from training import skill_mastery as mastery
from training import learn_curriculum as curriculum

SKILLS = {
    'fork': {'name': 'Knight forks', 'category': 'Tactics', 'tagline': 'One knight. Two targets.'},
    'pin': {'name': 'Absolute pins', 'category': 'Tactics', 'tagline': 'See the piece that cannot move.'},
    'mate': {'name': 'Mating patterns', 'category': 'Tactics', 'tagline': 'Count the escapes. Find the finish.'},
    'safety': {'name': 'Piece safety', 'category': 'Foundations', 'tagline': 'Spot the danger before you move.'},
    'development': {'name': 'Development', 'category': 'Foundations', 'tagline': 'Give your pieces a purpose.'},
}


def catalog(user):
    base.setup()
    output=[]
    for key, definition in SKILLS.items():
        row=database.query_one('SELECT id, state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1', (user, 'learn:'+key))
        state=json.loads(row['state']) if row else None
        level=state['level'] if state else 1
        output.append(dict(definition, key=key, level=level, session_id=row['id'] if row else None,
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
    """Give practice advice from the live board, never from a generated move name."""
    board = chess.Board(state['exercise']['fen'])
    if board.is_game_over():
        return 'This position is over. Finish the attempt to see the result.'
    with base.managed_engine() as engine:
        infos = analyze(engine, board, 5)
    candidates = [info['pv'][0] for info in infos
                  if info.get('pv') and info['pv'][0] in board.legal_moves]
    if not candidates:
        return 'I could not verify a move on this board right now. Please try again.'
    move = next((m for m in candidates if base.theme_matches(board, m, state['skill'])), candidates[0])
    piece = board.piece_at(move.from_square)
    name = chess.piece_name(piece.piece_type).capitalize()
    san = board.san(move)
    origin = chess.square_name(move.from_square)
    destination = chess.square_name(move.to_square)
    response = f'On the current board, move your {name} from {origin} to {destination} ({san}). This is a legal move here.'
    if state['skill'] == 'mate':
        response += ' Check which squares the opposing king can escape to after the move.'
    progress = curriculum.progress(state)
    if progress and not progress['ready']:
        response += ' ' + progress['detail']
    return response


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
    with base.managed_engine() as engine:
        # Basic examples use the existing legal constructor. Rich positions come
        # from legal history, then must pass a concrete engine-line motif test.
        from training.skill_positions import candidates as seeded_candidates
        varied_mates = state.get('source') == 'learn' and kind == 'mate' and level in (2, 3)
        source = (curriculum.mate_candidates(state) if varied_mates else
                  ((b, None) for b in (base.candidates(kind,1) if level<=2 else chain(seeded_candidates(kind),base.candidates(kind,3)))))
        minimum_pieces = 3 if varied_mates else 12 + int(challenge*3)
        for board, curriculum_key in source:
            if time.monotonic()>deadline: break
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
                             'move':{'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square)},'rings':rings})
            state['exercise']={'id':str(uuid.uuid4()),'fen':board.fen(),'initial_fen':board.fen(),
                'player_color':'w' if board.turn else 'b','attempts':0,'hints':0,'revealed':False,'plies':0,
                'complete':False,'feedback':'','messages':[],'responses':{},'started_at':time.time(),
                'distance':distance,'achieved':False,'opportunities':0,'mistakes':0,'demo_frames':demo,
                'demo_index':-1,'family':family,'phase':'demo' if level==1 else 'practice'}
            if curriculum_key: state['exercise']['curriculum_key'] = curriculum_key
            first=pv[0]; shown=board.copy(); shown.push(first)
            answers=[chess.square_name(s) for s in shown.attacks(first.to_square) if shown.color_at(s)==shown.turn and shown.piece_type_at(s) in [chess.KING,chess.QUEEN,chess.ROOK]] if kind=='fork' else [chess.square_name(first.to_square)]
            state['exercise']['checkpoint']={'answers':answers,'found':[], 'passed':False,
                'question':'Select two valuable pieces the knight attacks.' if kind=='fork' else 'Select the square where the first teaching move lands.'}
            return
    raise ValueError('No fresh position meeting this level’s skill and complexity checks was found. Retry to search again; your progress is saved.')


def public(state):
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
    if state.get('source') == 'learn' and ex['phase'] == 'demo':
        from training.learn_lessons import lesson
        teaching = lesson(state)
        if teaching:
            ex['lesson'] = {k: v for k, v in teaching.items() if k != 'correct'}
    result['exercise']=ex
    result['definition']=SKILLS[state['skill']]
    result['habit']=base.CONCEPT_GUIDES[state['skill']]['habit']
    result['stage_progress'] = curriculum.progress(state)
    return result


def start(user,skill):
    if skill not in SKILLS: raise ValueError('This concept is not available.')
    base.setup()
    row=database.query_one('SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1',(user,'learn:'+skill))
    if row:
        state=json.loads(row['state'])
        if state.get('level')==4 and state.get('exercise',{}).get('mode')!='full_game' and not state.get('exercise',{}).get('complete'):
            generate_full_game(state); base.save(state)
        return public(state)
    state={'id':str(uuid.uuid4()),'user_id':user,'source':'learn','skill':skill,'level':1,
           'weakness':{'key':'learn:'+skill,'name':SKILLS[skill]['name']},'results':[],'seen':[]}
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
    independent=success and not ex['hints'] and not ex['revealed'] and (
        ex.get('missed_opportunities',0)==0 if full_game else not ex['mistakes'])
    # One observation per exercise, not one per correlated ply/retry.
    if ex['opportunities']:
        recognized=(ex.get('skill_successes',0)/ex['opportunities']) if full_game else float(ex['achieved'] and not ex['hints'])
        mastery.record(state['user_id'],state['skill'],state['level'],ex['id'],
            {'recognition':recognized, 'execution':float(success),
             'planning':recognized if full_game else max(0,1-ex['mistakes']/max(1,ex['attempts'])) if state['level']>=3 else None,
             'conversion':float(success) if ex['achieved'] else None,'independence':float(independent)},
            independent,ex['family'],ex.get('recognition_seconds'))
    result='no_opportunity' if full_game and not ex['opportunities'] else 'independent' if independent else 'assisted' if success else 'needs_review'
    before_progress = curriculum.progress(state)
    record = {'outcome':result,'level':state['level'],'game_result':ex.get('game_result'),
              'exercise_id':ex['id'], 'position_key':base.canonical(chess.Board(ex['initial_fen'])), 'family':ex['family']}
    if state['skill'] == 'mate' and state['level'] == 2:
        record['curriculum_key'] = curriculum.mate_key(ex)
    state['results'].append(record)
    state['challenge']=round(max(0.,min(1.,state.get('challenge',0.)+(.12 if independent else -.15))),2)
    if full_game:
        ex['feedback']='Full game complete. Skill-transfer evidence has been saved.' if ex['opportunities'] else 'Full game complete. No verified skill opportunity appeared, so your skill score was not changed.'
    else:
        ex['feedback']='Idea demonstrated. Your next position will adapt to this evidence.' if success else 'Let’s revisit this idea in a fresh position. This attempt needed support.'
        progress = curriculum.progress(state)
        if progress:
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
        ex['attempts']+=1
        if available:
            ex['opportunities']+=1
            if active_seconds is not None and 'recognition_seconds' not in ex:
                ex['recognition_seconds']=min(600.,max(0.,active_seconds))
        relevant=target or ex['achieved'] or future is not None or b.is_check()
        if loss>100 or not relevant:
            ex['mistakes']+=1
            ex['reflection']={'san':notation,'preview_fen':after.fen(),'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square),
                'reason':'The engine found a stronger reply.' if loss>100 else 'The checked continuation no longer contains the skill. Describe your plan or try another move.'}
            ex['feedback']='What is the idea of this move?'
        else:
            previously=ex['achieved']; ex['achieved'] |= target; ex['plies']+=1
            if target and not available: ex['opportunities']+=1
            ex['last_move']={'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square)}
            if after.is_game_over() or (ex['achieved'] and (previously or kind=='mate')):
                ex['fen']=after.fen()
                outcome=after.outcome()
                finish(state,ex['achieved'] and (outcome is None or outcome.winner==player))
            else:
                reply=infos[0]['pv'][0] if ex['achieved'] else select_reply(engine,after,kind,challenge=state.get('challenge',0.))
                response=after.san(reply); after.push(reply); ex['fen']=after.fen()
                ex['last_move']={'from':chess.square_name(reply.from_square),'to':chess.square_name(reply.to_square)}
                ex['feedback']=f'{notation}. Aura replies {response}. '+('Now secure the result.' if target else 'Keep your plan in mind.')
                if after.is_game_over(): finish(state,False)
                elif ex['plies']>=20: finish(state,False)
        ex['responses'][rid]=True
    base.save(state); return public(state)


def action(state,action,exercise_id,answer=''):
    ex=state['exercise']
    if exercise_id!=ex['id']: raise ValueError('The exercise changed. Reload before continuing.')
    if action in ['lesson_next', 'lesson_back', 'lesson_reset', 'lesson_answer', 'lesson_chat']:
        if state.get('source') != 'learn' or ex['phase'] != 'demo':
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
            from analysis.training_coach import handle_training_chat
            step = teaching['steps'][index]
            try:
                response = handle_training_chat(step['fen'],
                    f'Explain for a beginner studying {state["skill"]}. Current explanation: {step["text"]}. Do not play moves. Question: {answer}',
                    ex['messages'][-8:], difficulty='beginner', user_id=state['user_id'])
                text = response['answer']
            except Exception:
                text = 'The conversation service is unavailable. Here is the lesson explanation: ' + step['text']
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
        if state.get('source') == 'learn':
            if not ex.get('lesson_passed'): raise ValueError('Finish the lesson check first.')
        elif not ex.get('checkpoint',{}).get('passed'): raise ValueError('Complete the visual check first.')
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
        if not ex['complete']: raise ValueError('Complete or end this exercise first.')
        evidence=curriculum.progress(state) or mastery.estimate(state['user_id'],state['skill'],state['level'])
        if evidence['ready'] and state['level']<4:
            state['level']+=1
            state['challenge']=0.
        elif state.get('source') != 'learn' and len(state['results'])>=3 and all(r['outcome']=='needs_review' for r in state['results'][-3:]): state['level']=max(2,state['level']-1)
        generate(state)
    elif action=='retry':
        if not ex.get('reflection'): raise ValueError('No move is awaiting reflection.')
        ex.pop('reflection'); ex['feedback']='Position restored. Reconsider your plan.'
    elif action=='reflect':
        if not ex.get('reflection'): raise ValueError('No move is awaiting reflection.')
        from training.improve_coaching import facts
        b=chess.Board(ex['fen']); pending=ex['reflection']
        # The pending FEN is authoritative for promotion as well as ordinary moves.
        m=next((m for m in b.legal_moves if chess.square_name(m.from_square)==pending['from'] and chess.square_name(m.to_square)==pending['to'] and b.san(m)==pending['san']),None)
        detail=facts(b,m)[3] if m else ''
        ex['reflection']['response']=detail+' '+ex['reflection']['reason']+' '+base.CONCEPT_GUIDES[state['skill']]['habit']
        ex['messages'] += [{'role':'user','content':answer},{'role':'assistant','content':ex['reflection']['response']}]
    elif action=='end':
        if ex['complete'] or ex['phase']!='practice': raise ValueError('No practice is active.')
        ex.pop('reflection',None)
        if ex.get('mode')=='full_game':
            ex['game_result']='ended'; finish(state,ex.get('skill_successes',0)>0)
        else: finish(state,False)
    elif action in ['hint','chat']:
        if ex['complete'] or ex['phase']!='practice' or ex.get('reflection'): raise ValueError('Finish the current coaching step first.')
        ex['hints']+=1
        if action == 'chat':
            text = board_checked_advice(state)
            ex['revealed'] = True
        else:
            text = base.CONCEPT_GUIDES[state['skill']]['steps'][min(ex['hints']-1,2)]
            if ex['hints'] >= 3:
                with base.managed_engine() as engine:
                    board = chess.Board(ex['fen'])
                    move = analyze(engine,board)[0]['pv'][0]
                    ex['rings'] = [chess.square_name(move.from_square)]
                    text += ' Compare the legal moves of the highlighted piece.'
        ex['messages'] += [{'role':'user','content':answer or 'A clue, please.'},{'role':'assistant','content':text}]
        ex['feedback']=text
    else: raise ValueError('Unknown learning action.')
    base.save(state);return public(state)
