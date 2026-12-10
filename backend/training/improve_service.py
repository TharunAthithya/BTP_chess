"""Live Improve sessions. Game evidence and practice results remain separate."""
import hashlib
import json
import random
import threading
import time
import uuid
from datetime import datetime, timezone

import chess
import chess.engine
import database
from services.engine_cache import managed_engine

LOCK = threading.RLock()
STAGES = ['LEARN', 'RECOGNIZE', 'CALCULATE', 'APPLY', 'PROVE']

CONCEPT_GUIDES = {
    'fork': {
        'meaning': 'A knight fork attacks two valuable pieces at the same time. The weakness is not the fork itself; it is missing the landing square or failing to check whether the knight can safely use it.',
        'impact': 'You miss chances to win material even when the position already contains the tactical opportunity.',
        'steps': ['Scan every legal knight jump before choosing a move.', 'Look for two valuable targets: king, queen, rook, or an undefended piece.', 'Check that the landing square is safe or that the fork wins more than the knight costs.'],
        'habit': 'Before moving, ask: “Does either knight have a safe double attack?”',
    },
    'fork_defense': {
        'meaning': 'An enemy knight can sometimes jump to one square and attack two of your important pieces. This weakness means the danger is noticed only after the fork lands.',
        'impact': 'One ordinary-looking knight move can force you to lose material because both targets cannot be saved.',
        'steps': ['Map the opponent knight’s legal landing squares.', 'Notice when your king and a major piece can be attacked together.', 'Move a target, defend the landing square, or remove the knight before the fork arrives.'],
        'habit': 'After every opponent move, ask: “What can their knights attack next?”',
    },
    'pin': {
        'meaning': 'A pinned piece cannot move freely because something more valuable behind it would be exposed. This weakness means the restriction is not being recognized or increased.',
        'impact': 'You overlook pieces that are effectively immobile and miss chances to add pressure or win material.',
        'steps': ['Trace rook, bishop, and queen lines toward the king or a valuable piece.', 'Identify the piece standing in the line.', 'Add pressure only after checking captures, defenders, and tactical counterplay.'],
        'habit': 'Scan every open file, rank, and diagonal for a valuable piece hidden behind another piece.',
    },
    'mate': {
        'meaning': 'Back-rank and king-safety patterns appear when the king has too few escape squares and forcing checks become decisive.',
        'impact': 'A winning or equal position can end immediately when the king’s escape squares and defensive resources are not counted.',
        'steps': ['Count the king’s legal escape squares.', 'List forcing checks before quieter moves.', 'Check whether a defender can capture, block, or create an escape square.'],
        'habit': 'Before every move, check both kings for forcing checks and escape squares.',
    },
    'safety': {
        'meaning': 'Piece safety is the habit of noticing attacked, loose, or insufficiently defended pieces before committing a move.',
        'impact': 'Material is lost in one move because the opponent’s checks, captures, and threats were not fully scanned.',
        'steps': ['Identify every attacked piece on your side.', 'Compare attackers and defenders on the destination square.', 'After choosing a move, perform one final checks–captures–threats scan for the opponent.'],
        'habit': 'Use a final blunder check: “What can my opponent capture after this move?”',
    },
    'development': {
        'meaning': 'Development means bringing minor pieces into useful play while controlling the center and preparing king safety.',
        'impact': 'Repeated moves or early attacks can leave pieces inactive and the king exposed while the opponent completes development.',
        'steps': ['Develop knights and bishops toward active squares.', 'Avoid moving the same piece repeatedly without a concrete reason.', 'Connect development to central control and castling.'],
        'habit': 'In the opening, ask which undeveloped piece can improve safely with tempo.',
    },
    'endgame': {
        'meaning': 'Endgames reward accurate king activity, pawn calculation, and careful exchanges more than short-term threats.',
        'impact': 'Small inaccuracies become decisive because there are fewer pieces available to repair the position.',
        'steps': ['Activate the king when it is safe.', 'Calculate pawn races square by square.', 'Before trading, compare the resulting king and pawn activity.'],
        'habit': 'Before an endgame trade, visualize the position after the exchange and compare king activity.',
    },
    'tactics': {
        'meaning': 'Tactical oversight means choosing a move before fully checking forcing moves and the opponent’s strongest response.',
        'impact': 'Good strategic plans are spoiled by a short sequence of checks, captures, or threats.',
        'steps': ['List checks, captures, and direct threats for both sides.', 'Calculate the opponent’s strongest reply, not the reply you hope for.', 'Recheck the final square before committing the move.'],
        'habit': 'Use the same order every turn: checks, captures, threats, then quiet moves.',
    },
}


CONCEPT_GUIDES['conversion'] = {
    'meaning': 'Capture exposed material without allowing a stronger reply.',
    'impact': 'A sound capture turns a temporary opportunity into a lasting advantage.',
    'steps': ['Find loose targets.', 'Check possible recaptures.', 'Check forcing replies before capturing.'],
    'habit': 'Look one reply beyond the capture.',
}


def concept_guide(name):
    kind = family(name) or 'tactics'
    guide = CONCEPT_GUIDES.get(kind, CONCEPT_GUIDES['tactics'])
    return {**guide, 'practice_family': kind}


def setup():
    with database.get_connection() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS improve_sessions (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, weakness_key TEXT NOT NULL, state TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')


def load(session_id, user_id):
    setup()
    row = database.query_one('SELECT * FROM improve_sessions WHERE id=? AND user_id=?', (session_id, user_id))
    if not row:
        raise ValueError('Training session not found for this player.')
    state = json.loads(row['state'])
    if state.get('source') == 'improve_adaptive':
        if state.get('level')==4 and state.get('exercise',{}).get('mode')!='full_game' and not state.get('exercise',{}).get('complete'):
            from training.learn_service import generate_full_game
            generate_full_game(state); save(state)
        return state
    if state.get('source') == 'learn': raise ValueError('Use Learn to resume this session.')
    from training.improve_coaching import initialize
    initialize(state)
    return state


def save(state):
    database.insert('improve_sessions', {'id': state['id'], 'user_id': state['user_id'], 'weakness_key': state['weakness']['key'], 'state': json.dumps(state)}, overwrite=True)


def family(name):
    n = name.lower()
    if 'centipawn' in n: return 'tactics'
    if 'winning material' in n: return 'conversion'
    if 'fork' in n: return 'fork_defense' if any(w in n for w in ['prevent', 'allow', 'defend']) else 'fork'
    if 'pin' in n: return 'pin'
    if 'mate' in n: return 'mate'
    if any(w in n for w in ['safety', 'hanging', 'loose', 'verification', 'threat awareness']): return 'safety'
    if any(w in n for w in ['opening', 'development']): return 'development'
    if 'endgame' in n: return 'endgame'
    if any(w in n for w in ['tactic', 'calculation', 'checks', 'oversight', 'blunder']): return 'tactics'
    return None


def profile(user_id):
    setup()
    from training.weakness_repository import get_all_weaknesses
    rows = get_all_weaknesses(user_id)
    items = [{**r, 'key': 'weakness:' + str(r['id']), 'name': r.get('sub_skill') or r['skill']} for r in rows]
    p = database.query_one('SELECT * FROM player_profiles WHERE user_id=?', (user_id,))
    if p and p.get('games_played', 0):
        for name in json.loads(p.get('weaknesses') or '[]'):
            if name not in [w['name'] for w in items]:
                items.append({'key': 'profile:' + name, 'name': name, 'skill': 'Game analysis', 'status': 'DETECTED', 'severity': None, 'description': 'Detected by your existing completed-game analysis.'})
    from skills.taxonomy import FOUNDATION_SKILLS
    for sid, definition in FOUNDATION_SKILLS.items():
        evidence = database.query_one('SELECT COUNT(*) AS total, SUM(CASE WHEN is_positive=0 THEN 1 ELSE 0 END) AS negative FROM skill_evidence WHERE player_id=? AND skill_id=?', (user_id, sid))
        if evidence and (evidence['negative'] or 0) >= 2 and not any(w['name'] == definition.name for w in items):
            items.append({'key': 'skill:' + sid, 'name': definition.name, 'skill': definition.category.value, 'status': 'DETECTED', 'severity': None, 'description': definition.description})
    histories = database.query_all('SELECT state FROM improve_sessions WHERE user_id=?', (user_id,))
    sessions = [json.loads(r['state']) for r in histories if json.loads(r['state']).get('source') != 'learn']
    games = database.query_all('SELECT id, played_at, review_response FROM game_history WHERE user_id=? ORDER BY id DESC LIMIT 30', (user_id,))
    for item in items:
        own = [s for s in sessions if s['weakness']['key'] == item['key']]
        results = [r for s in own for r in s.get('results', [])]
        evidence = []
        if item['key'].startswith('skill:'):
            evidence = database.query_all('SELECT * FROM skill_evidence WHERE player_id=? AND skill_id=? ORDER BY id DESC', (user_id, item['key'][6:]))
        negative = [e for e in evidence if not e['is_positive']]
        frequency = len(negative) / len(evidence) if evidence else 0.5
        severity = sum(min(1, e['evaluation_loss'] / 3) for e in negative) / len(negative) if negative else {'HIGH': .85, 'MEDIUM': .55, 'LOW': .25}.get(item.get('severity'), .5)
        latest = negative[0]['recorded_at'] if negative else item.get('updated_at') or (p or {}).get('last_updated')
        try:
            days = max(0, (datetime.now(timezone.utc) - datetime.fromisoformat(latest).replace(tzinfo=timezone.utc)).total_seconds() / 86400)
            recency = 2 ** (-days / 30)
        except (TypeError, ValueError): recency = .5
        independent = sum(r['outcome'] == 'independent' for r in results)
        need = 1 - independent / len(results) if results else .5
        # Legacy evidence has no game ID: don't invent cross-game consistency.
        score = (.35 * frequency + .25 * severity + .20 * recency + .10 * need) / .90
        item.update(priority_score=score, priority='High priority' if score >= .75 else 'Medium priority' if score >= .5 else 'Low priority', occurrences=len(negative) if evidence else None,
                    practice_count=len(results), independent_solves=independent, assisted_solves=sum(r['outcome']=='assisted' for r in results),
                    supported=family(item['name']) is not None, stage=own[-1].get('stage', 'LEARN') if own else 'LEARN',
                    priority_reason='Based on recorded mistake evidence, severity, recency and practice. Cross-game consistency is unavailable in legacy records.')
        item.update(concept_guide(item['name']))
        if own and own[-1].get('source') == 'improve_adaptive':
            item['stage']={1:'DEMONSTRATE',2:'RECOGNIZE',3:'CALCULATE',4:'PROVE'}[own[-1]['level']]
        item['evidence'] = linked_position(games, family(item['name']))
        from training.improve_journey import journey
        item['journey'] = journey(user_id, item)
        item['supported'] = item['journey'] is not None
        if item['journey']:
            miss = next((e for e in item['journey']['recent_games'] if e['result'] == 'missed'), None)
            if miss:
                item['evidence'] = {'game_id': miss['game_id'], 'played_at': miss['played_at'], 'fen': miss['fen'],
                                    'move_number': miss['move_number'], 'best_move': miss['best'], 'player_move': miss['played']}
    # Active work first (by priority), then patterns being watched in real games, then fixed ones.
    order = {'relapsed': 0, 'training': 0, 'detected': 0, 'watching': 1, 'fixed': 2}
    return sorted(items, key=lambda w: (order.get((w.get('journey') or {}).get('status'), 0), -w['priority_score']))


def summary(user_id):
    """Headline numbers for the Improve page, all counted from stored records."""
    items = profile(user_id)
    games = database.query_one('SELECT COUNT(*) AS n FROM game_history WHERE user_id=? AND review_response IS NOT NULL', (user_id,))
    status = [(w.get('journey') or {}).get('status') for w in items]
    return {'games_reviewed': games['n'] if games else 0, 'patterns': len(items),
            'watching': status.count('watching'), 'fixed': status.count('fixed')}


def game_recommendation(user_id, game_id):
    """Choose only an attributable missed opportunity in this player's exact game."""
    from api.auth import preferences_for
    from training.improve_journey import LEARN_SKILL
    from training.skill_registry import PACKS
    game = database.query_one(
        'SELECT id, played_at, review_response FROM game_history WHERE id=? AND user_id=?',
        (game_id, user_id))
    if not game:
        raise ValueError('This reviewed game was not found for your account.')
    goal = (preferences_for(user_id) or {}).get('goal', 'mistakes')
    preferred = {
        'fundamentals': ['safety', 'development', 'conversion'],
        'mistakes': ['safety', 'tactics', 'fork', 'pin', 'mate'],
        'strategy': ['development', 'endgame', 'conversion'],
    }[goal]
    kinds = list(dict.fromkeys(preferred + list(LEARN_SKILL)))
    for kind in kinds:
        skill = LEARN_SKILL[kind]
        evidence = linked_position([game], kind)
        if evidence and evidence.get('player_move'):
            return {'skill': skill, 'name': PACKS[skill]['name'],
                    'meaning': CONCEPT_GUIDES[kind]['meaning'], 'evidence': evidence}
    return None


def linked_position(games, kind):
    """Show only attributable, motif-matched game evidence."""
    if not kind: return None
    for game in games:
        try:
            review = json.loads(game.get('review_response') or '{}')
            color = review.get('player_color')
            if color not in ['white', 'black', 'w', 'b']: continue
            for entry in review.get('moves_analysis', []):
                if entry.get('classification') not in ['mistake', 'blunder']: continue
                board = chess.Board(entry['fen_before'])
                if board.turn != (color in ['white', 'w']): continue
                best = board.parse_san(entry['best_move'])
                if theme_matches(board, best, kind):
                    return {'game_id': game['id'], 'played_at': game['played_at'], 'fen': board.fen(), 'move_number': entry.get('move_number'), 'best_move': entry['best_move'], 'player_move': entry.get('player_move')}
        except (ValueError, KeyError, TypeError): continue
    return None


def canonical(board):
    return hashlib.sha256(' '.join(board.fen().split()[:4]).encode()).hexdigest()


def candidates(kind, difficulty):
    """Construct fresh legal scenarios, then independently engine-check their objective."""
    rng = random.SystemRandom()
    # Levels 2 and 3 begin from legal game histories. This produces denser,
    # increasingly realistic positions while the engine still decides whether
    # the requested concept is genuinely present.
    if difficulty >= 2:
        attempts = 220 if difficulty == 2 else 360
        low, high = (8, 20) if difficulty == 2 else (18, 40)
        for _ in range(attempts):
            b = chess.Board()
            for _ply in range(rng.randint(low, high)):
                legal = list(b.legal_moves)
                if not legal: break
                forcing = [move for move in legal if b.is_capture(move) or b.gives_check(move)]
                # Mostly normal legal play, with occasional forcing moves so
                # tactical teaching positions occur without becoming scripted.
                pool = forcing if forcing and rng.random() < .28 else legal
                b.push(rng.choice(pool))
            if b.is_valid() and not b.is_game_over():
                yield b
    if kind == 'pin' and difficulty == 1:
        anchor = chess.Board('8/2K5/8/2P5/8/8/2Q3r1/1k6 b - - 0 1')
        for variant in (anchor, anchor.mirror(), anchor.transform(chess.flip_horizontal), anchor.mirror().transform(chess.flip_horizontal)):
            yield variant
    for _ in range(500):
        b = chess.Board(None)
        if kind == 'endgame':
            file = rng.randrange(8)
            pawn = chess.square(file, rng.choice([4, 5, 6]) if difficulty > 1 else 6)
            kings = rng.sample([sq for sq in chess.SQUARES if sq != pawn], 2)
            b.set_piece_at(kings[0], chess.Piece(chess.KING, True))
            b.set_piece_at(kings[1], chess.Piece(chess.KING, False))
            b.set_piece_at(pawn, chess.Piece(chess.PAWN, True))
            if difficulty > 1:
                free = [sq for sq in chess.SQUARES if not b.piece_at(sq) and 0 < chess.square_rank(sq) < 7]
                for sq, color in zip(rng.sample(free, 2), (True, False)):
                    b.set_piece_at(sq, chess.Piece(chess.PAWN, color))
            if b.is_valid() and not b.is_game_over(): yield b
            continue
        if kind == 'development':
            b = chess.Board()
            for _ in range(rng.randint(4, 10)):
                legal = list(b.legal_moves)
                if not legal: break
                b.push(rng.choice(legal))
            if b.is_valid() and not b.is_game_over(): yield b
            continue
        if kind == 'mate':
            file = rng.choice([1, 2, 5, 6])
            b.set_piece_at(chess.square(file, 7), chess.Piece(chess.KING, chess.BLACK))
            for f in [file-1,file,file+1]: b.set_piece_at(chess.square(f, 6), chess.Piece(chess.PAWN, chess.BLACK))
            b.set_piece_at(chess.square(rng.choice([0,7]), rng.randint(1,5)), chess.Piece(chess.ROOK,chess.WHITE))
            b.set_piece_at(chess.square(rng.randint(1,6),0), chess.Piece(chess.KING,chess.WHITE))
        else:
            squares = rng.sample(range(64), 8)
            b.set_piece_at(squares[0], chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(squares[1], chess.Piece(chess.KING, chess.BLACK))
            types = [chess.KNIGHT,chess.ROOK] if kind in ['fork','fork_defense'] else [chess.ROOK,chess.QUEEN] if kind=='pin' else [chess.ROOK,chess.ROOK] if kind=='endgame' else [chess.QUEEN,chess.ROOK]
            b.set_piece_at(squares[2],chess.Piece(types[0],chess.WHITE))
            b.set_piece_at(squares[3],chess.Piece(types[1],chess.BLACK))
            if difficulty > 1: b.set_piece_at(squares[4],chess.Piece(chess.BISHOP,chess.BLACK))
            for sq in squares[5:5+difficulty]:
                if chess.square_rank(sq) not in [0,7]: b.set_piece_at(sq,chess.Piece(chess.PAWN,rng.choice([True,False])))
        if kind == 'fork_defense': b.turn = chess.BLACK
        if rng.choice([True,False]): b = b.mirror()
        if b.is_valid() and not b.is_game_over(): yield b


def theme_matches(board, move, kind):
    from training.skill_registry import EVALUATORS
    evaluator = EVALUATORS.get(kind)
    return bool(evaluator and evaluator(board, move, kind))


def new_exercise(state):
    kind = family(state['weakness']['name'])
    if not kind: raise ValueError('Validated practice for this skill is not available yet. Your detected weakness is preserved.')
    used = set(state.get('seen', []))
    for row in database.query_all('SELECT state FROM improve_sessions WHERE user_id=?', (state['user_id'],)):
        used.update(json.loads(row['state']).get('seen', []))
    # Never replay the player's original game positions, even if a generator coincides.
    for row in database.query_all('SELECT review_response FROM game_history WHERE user_id=?', (state['user_id'],)):
        try:
            for m in json.loads(row['review_response']).get('moves_analysis',[]):
                if m.get('fen_before'): used.add(canonical(chess.Board(m['fen_before'])))
        except (ValueError,TypeError): pass
    deadline = time.monotonic()+25
    with managed_engine() as engine:
        for board in candidates(kind,state['difficulty']):
            if time.monotonic()>deadline: break
            digest=canonical(board)
            if digest in used: continue
            if kind in ['fork','mate','pin','safety','fork_defense','development'] and not any(theme_matches(board,m,kind) for m in board.legal_moves): continue
            lines=engine.analyse(board,chess.engine.Limit(time=.18,depth=14),multipv=2)
            if not lines or not lines[0].get('pv'): continue
            best=lines[0]['pv'][0]
            if not theme_matches(board,best,kind): continue
            value=lines[0]['score'].pov(board.turn).score(mate_score=100000)
            if value < -100: continue
            if kind in ['fork','pin','mate','tactics'] and len(lines)>1:
                second=lines[1]['score'].pov(board.turn).score(mate_score=100000)
                minimum_gap={1:90,2:55,3:20}.get(state['difficulty'],55)
                if value-second<minimum_gap: continue
            state['seen']=state.get('seen',[])+[digest]
            state['exercise']={'id':str(uuid.uuid4()),'fen':board.fen(),'initial_fen':board.fen(),'player_color':'w' if board.turn else 'b','attempts':0,'hints':0,'revealed':False,'plies':0,'complete':False,'feedback':'','messages':[],'responses':{},'requires_target_skill':True}
            return
    raise ValueError('No suitable validated position was found in time. Please try again; no unrelated puzzle has been substituted.')


def new_prove_game(state):
    """Start Improve's transfer check as a real game from the initial position."""
    board = chess.Board()
    from services.adaptive_strength import get_strength_profile
    rating = int(get_strength_profile(state['user_id'])['bot_target_rating'])
    state['exercise'] = {
        'id': str(uuid.uuid4()), 'fen': board.fen(), 'initial_fen': board.fen(),
        'player_color': 'w', 'attempts': 0, 'hints': 0, 'revealed': False,
        'plies': 0, 'complete': False, 'feedback':
        'Play the complete game. Aura will favour sound lines that test this skill.',
        'messages': [], 'responses': {}, 'requires_target_skill': False,
        'mode': 'full_game', 'bot_rating': rating, 'move_history': [],
        'game_result': None, 'opportunities': 0, 'skill_successes': 0,
        'missed_opportunities': 0, 'mistakes': 0, 'achieved': False,
        'coaching': {'phase': 'practice', 'level': 0, 'rings': [], 'arrows': [],
                     'text': 'Play naturally. The opportunity will not be announced.',
                     'needs_demo': False, 'started_at': time.time()},
    }


def public(state):
    if state.get('source') == 'improve_adaptive':
        from training.learn_service import public as adaptive_public
        return adaptive_public(state)
    from training.improve_coaching import initialize, learning, MISSIONS
    initialize(state)
    weakness = {**state['weakness'], **concept_guide(state['weakness']['name'])}
    exercise = {k:v for k,v in state['exercise'].items() if k not in ['responses', 'bot_rating']}
    mission = ('Play a complete game from the normal starting position. Aura will quietly favour sound lines that test '
               + weakness['name'] + '.' if exercise.get('mode') == 'full_game'
               else MISSIONS.get(family(weakness['name']), MISSIONS['tactics']))
    return {k:v for k,v in state.items() if k not in ['seen','user_id','weakness']} | {'weakness': weakness, 'learning': learning(state), 'mission': mission, 'exercise': exercise, 'suggestions': suggestions(state)}


def start(user_id, key):
    weakness=next((w for w in profile(user_id) if w['key']==key),None)
    if not weakness: raise ValueError('This weakness was not found in your recorded game evidence.')
    setup()
    rows=database.query_all('SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC',(user_id,key))
    from training.improve_journey import LEARN_SKILL
    if LEARN_SKILL.get(family(weakness['name'])):
        # Every supported family now trains through Learn; older 7-step sessions are left untouched in storage.
        rows = []
    if rows:
        state = json.loads(rows[0]['state'])
        if state.get('source') == 'improve_adaptive':
            if state.get('level')==4 and state.get('exercise',{}).get('mode')!='full_game' and not state.get('exercise',{}).get('complete'):
                from training.learn_service import generate_full_game
                generate_full_game(state); save(state)
            return public(state)
        changed = False
        if state['stage'] == 'LEARN':
            state['stage'] = 'RECOGNIZE'
            state['difficulty'] = 1
            changed = True
        # "Continue training" should continue with something the player can do,
        # instead of reopening a completed result screen.
        if state['exercise']['complete'] and state['stage'] != 'PROVE':
            new_exercise(state)
            changed = True
        if changed: save(state)
        return public(state)
    return start_remediation(user_id, weakness)


def start_remediation(user_id, weakness):
    """Train a weakness through its Learn skill.

    Understand is skipped only when the player has already earned Learn's Foundation tier for the skill:
    they then practise fresh boards straight away in a separate remediation session. Otherwise they go
    through every Learn step (lesson, guided example, fresh boards) in the shared Learn session, so
    progress counts on both pages.
    """
    import copy
    from training import learn_service, tier_progress
    from training.improve_journey import LEARN_SKILL
    skill = LEARN_SKILL.get(family(weakness['name']))
    if skill not in learn_service.SKILLS:
        raise ValueError('Validated practice for this skill is not available yet. Your detected weakness is preserved.')
    shared = learn_service.start(user_id, skill)
    tiers = tier_progress.summary(user_id, skill)
    if not tiers[0]['completed']:
        return {**shared, 'source': 'improve_adaptive', 'weakness': weakness}
    key = 'remediation:' + weakness['key']
    row = database.query_one('SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1', (user_id, key))
    if row:
        state = json.loads(row['state'])
        if state.get('review_mode') == 'remediation':
            return {**learn_service.public(state), 'source': 'improve_adaptive', 'weakness': weakness}
    base_state = learn_service.load(shared['id'], user_id)
    state = copy.deepcopy(base_state)
    # Recognition boards for players who only hold Foundation; game-like planning boards once Applied is earned.
    state.update(id=str(uuid.uuid4()), level=3 if tiers[1]['completed'] else 2, results=[], review_mode='remediation',
                 entry_context='game_remediation', applied_intro_done=True)
    state['weakness'] = {'key': key, 'name': weakness['name'], 'source_key': weakness['key'], 'evidence': weakness.get('evidence')}
    learn_service.generate(state)
    save(state)
    return {**learn_service.public(state), 'source': 'improve_adaptive', 'weakness': weakness}


def suggestions(state):
    name=state['weakness']['name']; kind=family(name)
    specific={'fork':['How can my knight attack two targets?','How do I check that a fork wins material?'], 'fork_defense':['Which opponent knight threats should I check?','How can I avoid a double attack?'], 'safety':['How do I check whether my pieces are defended?','What should I check before moving this piece?'], 'mate':['How do I identify escape squares?','How can I recognize a back-rank weakness?'], 'pin':['How do I identify a pinned piece?','How can I increase pressure on a pin?'], 'development':['Which pieces still need development?','How do I balance development and safety?'], 'endgame':['How can I improve my king activity?','What should I calculate before trading?']}
    prompts = specific.get(kind,[f'What should I look for when practicing {name}?','How do I compare forcing moves?'])[:]
    if state.get('stage') in ['CALCULATE', 'APPLY']:
        prompts[1] = f'How should I check the opponent’s reply when practicing {name}?'
    if state.get('exercise', {}).get('attempts', 0) > state.get('exercise', {}).get('plies', 0):
        prompts.append(f'What should I reconsider about {name} after my last attempt?')
    return prompts + ['Give me a progressive hint.']


def attempt(state, move_uci, expected_fen, request_id):
    if state.get('source') == 'improve_adaptive':
        from training.learn_service import move
        return move(state,move_uci,expected_fen,request_id)
    ex=state['exercise']
    if ex.get('mode') == 'full_game':
        return attempt_prove_game(state, move_uci, expected_fen, request_id)
    if request_id in ex['responses']: return public(state)
    if ex.get('reflection'): raise ValueError('Reflect on this move or undo it before continuing.')
    if ex.get('coaching', {}).get('phase') in ['intro', 'demo', 'basics']: raise ValueError('Finish the coaching step before playing.')
    if ex['complete'] or expected_fen!=ex['fen']: raise ValueError('The position has changed. Reload the current exercise before moving.')
    board=chess.Board(ex['fen'])
    if ('w' if board.turn else 'b') != ex['player_color']: raise ValueError('Wait for your turn.')
    move=chess.Move.from_uci(move_uci)
    if move not in board.legal_moves: raise ValueError('That move is not legal.')
    with managed_engine() as engine:
        before=engine.analyse(board,chess.engine.Limit(time=.4,depth=16))
        pov=board.turn
        after=board.copy(); san=after.san(move); after.push(move)
        evaluated=engine.analyse(after,chess.engine.Limit(time=.4,depth=16))
        loss=max(0,before['score'].pov(pov).score(mate_score=100000)-evaluated['score'].pov(pov).score(mate_score=100000))
        ex['attempts']+=1
        if 'coaching' in ex:
            ex.setdefault('first_move_seconds', round(max(0, time.time()-ex['coaching']['started_at']), 1))
        kind = family(state['weakness']['name'])
        # Legacy sessions did not carry this flag. Keep them resumable; every newly
        # generated exercise explicitly requires the selected concept on move one.
        demonstrates_skill = not ex.get('requires_target_skill', False) or ex['plies'] > 0 or theme_matches(board, move, kind)
        if not demonstrates_skill:
            guide = concept_guide(state['weakness']['name'])
            ex['feedback'] = 'That move may be playable, but it does not address today’s skill. ' + guide['habit']
        elif loss>100:
            ex['feedback']='That move gives the opponent a stronger reply. The position is restored: check their checks, captures and threats, then try again.'
        else:
            ex['plies']+=1
            ex['last_move']={'from':chess.square_name(move.from_square),'to':chess.square_name(move.to_square)}
            target=2 if state['stage'] in ['CALCULATE','APPLY'] and state['difficulty']>=2 else 1
            if not after.is_game_over() and ex['plies']<target:
                from training.learn_service import select_reply
                reply=select_reply(engine,after,kind)
                if reply is None or reply not in after.legal_moves: raise ValueError('The engine could not produce a legal reply. Retry your move.')
                reply_san=after.san(reply);after.push(reply)
                ex['feedback']=f'{san} is a sound continuation. The opponent played {reply_san}. Find your follow-up.'
                ex['last_move']={'from':chess.square_name(reply.from_square),'to':chess.square_name(reply.to_square)}
            else:
                ex['complete']=True
                outcome='reviewed' if ex['revealed'] else 'independent' if ex['hints']==0 and ex['attempts']==ex['plies'] else 'assisted'
                ex['feedback']='You demonstrated the target skill and found a sound continuation against the engine’s defense. '+concept_guide(state['weakness']['name'])['habit']
                state['results'].append({'completed_at': datetime.now(timezone.utc).isoformat(), 'exercise_id':ex['id'],'outcome':outcome,'hints':ex['hints'],'attempts':ex['attempts'],'stage':state['stage'],'difficulty':state['difficulty'],
                    'first_move_seconds':ex.get('first_move_seconds'), 'illegal_attempts':ex.get('illegal_attempts',0), 'help_depth':ex.get('coaching',{}).get('level',0)})
                from training import skill_mastery
                initial_board = chess.Board(ex['initial_fen'])
                skill_mastery.record(state['user_id'], kind, state['difficulty']+1, ex['id'],
                    {'recognition': float(outcome == 'independent'), 'execution': 1.,
                     'independence': float(outcome == 'independent'),
                     'conversion': float(outcome == 'independent') if ex['plies'] > 1 else None} if ex.get('requires_target_skill') else {},
                    outcome == 'independent', skill_mastery.structural_family(initial_board), ex.get('first_move_seconds'))
                evidence = skill_mastery.estimate(state['user_id'], kind, state['difficulty']+1)
                if ex['attempts']>3: state['difficulty']=max(1,state['difficulty']-1)
                required_level={'CALCULATE':2,'APPLY':3}.get(state['stage'],1)
                if outcome=='independent' and state['difficulty']<required_level:
                    state['difficulty']+=1
                if evidence['ready'] and state['difficulty']>=required_level and state['stage']!='PROVE':
                    state['stage']=STAGES[STAGES.index(state['stage'])+1]
                    state['difficulty']={'RECOGNIZE':1,'CALCULATE':2,'APPLY':3,'PROVE':3}.get(state['stage'],1)
            ex['fen']=after.fen()
        if (not demonstrates_skill or loss > 100) and 'coaching' in ex:
            reply = evaluated.get('pv', [None])[0]
            ex['reflection'] = {'move': move.uci(), 'san': san, 'preview_fen': after.fen(),
                'from': chess.square_name(move.from_square), 'to': chess.square_name(move.to_square),
                'kind': 'off_skill' if not demonstrates_skill else 'execution',
                'reply': after.san(reply) if reply in after.legal_moves else None}
            ex['feedback'] = 'Your move is on the board. The opponent is waiting while we examine your idea.'
        elif 'coaching' in ex:
            ex['coaching'].update(level=0, rings=[], arrows=[], preview_fen=None)
    ex['responses'][request_id]=True
    save(state);return public(state)


def finish_prove_game(state, board, player):
    ex = state['exercise']
    outcome = board.outcome()
    ex['complete'] = True
    ex['game_result'] = ('ended' if outcome is None else 'draw' if outcome.winner is None
                         else 'win' if outcome.winner == player else 'loss')
    success = ex['skill_successes'] > 0
    independent = success and not ex['hints'] and not ex['revealed'] and not ex['missed_opportunities']
    result = 'no_opportunity' if not ex['opportunities'] else 'independent' if independent else 'assisted' if success else 'needs_review'
    state['results'].append({'completed_at': datetime.now(timezone.utc).isoformat(),
        'exercise_id': ex['id'], 'outcome': result, 'hints': ex['hints'],
        'attempts': ex['attempts'], 'stage': 'PROVE', 'difficulty': 3,
        'game_result': ex['game_result']})
    if ex['opportunities']:
        from training import skill_mastery
        recognition = ex['skill_successes'] / ex['opportunities']
        skill_mastery.record(state['user_id'], family(state['weakness']['name']), 4, ex['id'],
            {'recognition': recognition, 'execution': float(success),
             'planning': recognition, 'conversion': float(success),
             'independence': float(independent)}, independent,
            'full-game:' + family(state['weakness']['name']), None)
    ex['feedback'] = ('Full game complete. Skill-transfer evidence has been saved.' if ex['opportunities']
                      else 'Full game complete. No verified skill opportunity appeared, so your skill score was not changed.')


def attempt_prove_game(state, move_uci, expected_fen, request_id):
    """Run a standard game while biasing only sound opponent choices toward the skill."""
    ex = state['exercise']
    if request_id in ex['responses']: return public(state)
    if ex['complete'] or ex.get('reflection') or expected_fen != ex['fen']:
        raise ValueError('The game changed or coaching is active. Refresh before moving.')
    board = chess.Board(ex['fen']); move = chess.Move.from_uci(move_uci)
    player = ex['player_color'] == 'w'
    if board.turn != player or move not in board.legal_moves:
        raise ValueError('Choose a legal move for your side.')
    kind = family(state['weakness']['name'])
    from training.learn_service import analyze, configure_opponent_strength, line_opportunity, select_reply
    with managed_engine() as engine:
        before = analyze(engine, board)[0]
        available = line_opportunity(board, before.get('pv', []), kind, player, 1) == 1
        after = board.copy(); notation = after.san(move); after.push(move)
        infos = analyze(engine, after) if not after.is_game_over() else []
        score = lambda info: info['score'].pov(player).score(mate_score=100000)
        final_score = (100000 if after.is_checkmate() and after.outcome().winner == player
                       else -100000 if after.is_checkmate() else 0)
        loss = max(0, score(before) - (score(infos[0]) if infos else final_score))
        used_skill = theme_matches(board, move, kind)
        ex['attempts'] += 1
        if available: ex['opportunities'] += 1
        if loss > 150:
            ex['mistakes'] += 1
            ex['reflection'] = {'move': move.uci(), 'san': notation,
                'preview_fen': after.fen(), 'from': chess.square_name(move.from_square),
                'to': chess.square_name(move.to_square), 'kind': 'execution',
                'reply': after.san(infos[0]['pv'][0]) if infos and infos[0].get('pv') and infos[0]['pv'][0] in after.legal_moves else None}
            ex['feedback'] = 'Aura has paused while you reconsider this move.'
        else:
            ex['plies'] += 1; ex['move_history'].append(notation)
            ex['last_move'] = {'from': chess.square_name(move.from_square), 'to': chess.square_name(move.to_square)}
            if used_skill:
                ex['skill_successes'] += 1; ex['achieved'] = True
                if not available: ex['opportunities'] += 1
            elif available:
                ex['missed_opportunities'] += 1
            if after.is_game_over():
                ex['fen'] = after.fen(); finish_prove_game(state, after, player)
            else:
                configure_opponent_strength(engine, state['user_id'])
                reply = select_reply(engine, after, kind, horizon=12)
                if reply is None or reply not in after.legal_moves:
                    raise ValueError('Aura could not verify a legal reply. Retry your move.')
                response = after.san(reply); after.push(reply); ex['move_history'].append(response)
                ex['fen'] = after.fen()
                ex['last_move'] = {'from': chess.square_name(reply.from_square), 'to': chess.square_name(reply.to_square)}
                ex['feedback'] = f'{notation}. Aura replies {response}. Continue the full game.'
                if after.is_game_over(): finish_prove_game(state, after, player)
        ex['responses'][request_id] = True
    save(state); return public(state)


def chat(state, message, reveal=False):
    if state.get('source') == 'improve_adaptive':
        from training.learn_service import action
        return action(state,'chat',state['exercise']['id'],message)
    if state['exercise'].get('reflection'): raise ValueError('Use the move reflection panel before asking another question.')
    ex=state['exercise']; board=chess.Board(ex['fen']);kind=family(state['weakness']['name'])
    if ex['complete']: answer='This exercise is complete. Try a new position to check the skill independently. '+ex['feedback']
    elif reveal:
        with managed_engine() as engine:
            info=engine.analyse(board,chess.engine.Limit(time=.5,depth=16))
            answer='The engine recommends '+board.san(info['pv'][0])+'. Play it on the board to explore the continuation. This exercise will count as solution reviewed.'
        ex['revealed']=True;ex['hints']+=1
    else:
        ex['hints']+=1
        clues={'fork':'Look for a knight landing square that attacks two valuable targets. Check whether the knight can be captured.', 'fork_defense':'Map the opponent knight’s next landing squares, then remove or defend a target.', 'safety':'Identify your attacked pieces. Compare moving, defending, or capturing the attacker; check the destination too.', 'pin':'Look for an enemy piece shielding its king or a more valuable piece. Can a sliding piece increase pressure?', 'mate':'Count the king’s escape squares and look for a forcing check.', 'development':'Look for an undeveloped minor piece that can enter play safely.', 'endgame':'Compare king activity and forcing rook moves. Check the opponent’s reply before trading.'}
        answer=clues.get(kind,'Compare checks, captures and threats, then calculate the opponent’s strongest reply.')
        # Ground an explicit what-if move in the engine; never mutate the exercise board.
        from analysis.training_coach import extract_move_from_message
        hypothetical=extract_move_from_message(message,board)
        if hypothetical:
            from analysis.training_coach import run_what_if_analysis
            data=run_what_if_analysis(board.fen(),hypothetical)
            answer=f'{hypothetical} '+('keeps a sound continuation. ' if data['centipawn_loss']<=100 else 'allows a stronger reply from the opponent. ')+answer
        elif ex['hints']>=2:
            with managed_engine() as engine:
                info=engine.analyse(board,chess.engine.Limit(time=.3,depth=14));best=info['pv'][0]
                answer+=' Focus on your '+chess.piece_name(board.piece_type_at(best.from_square))+'.'
        # Use the existing model configuration for genuine free-text coaching, with
        # concept-only facts so unrequested solutions are not leaked to the model.
        import os
        if os.environ.get('GEMINI_API_KEY'):
            try:
                from google import genai
                client=genai.Client(api_key=os.environ['GEMINI_API_KEY'], http_options={'timeout': 20000})
                response=client.models.generate_content(model=os.environ.get('GEMINI_MODEL','gemini-2.5-flash'),contents='You are a chess tutor. Answer the student question using ONLY these verified facts: '+answer+' Skill: '+state['weakness']['name']+'. Stage: '+state['stage']+'. Do not invent moves, squares, evaluations or a solution. Keep the answer under 100 words. Student question: '+message)
                if response.text: answer=response.text
            except Exception: answer+=' (Using the verified coaching fallback; conversational service is unavailable.)'
    ex['messages'] += [{'role':'user','content':message},{'role':'assistant','content':answer}]
    save(state);return public(state)
