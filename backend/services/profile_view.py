"""Player profile built only from stored evidence.

Every value names its source and sample size. Thresholds are explicit; below them the profile says
"Not enough evidence yet" instead of estimating. Heuristic scores are never presented as mastery.
"""
import json
import math
import statistics
import time
from datetime import datetime, timezone

import database

MIN_OBSERVATIONS = 3          # per source, before any skill status is given
DEMONSTRATED, ATTENTION = .7, .4
GROWTH_WINDOW = 5             # games per window; growth needs two full windows
SOUND = ('best', 'excellent', 'good')
ERRORS = ('mistake', 'blunder')
AREA_OF_CATEGORY = {'TACTICS': 'Tactics', 'PIECE_SAFETY': 'Fundamentals', 'CALCULATION': 'Middlegame', 'OPENING': 'Opening', 'ENDGAME': 'Endgame'}

DEFINITIONS = {
    'independent': 'Solved with no wrong moves and no help.',
    'self_corrected': 'You made a mistake, then fixed it yourself.',
    'assisted': 'Solved on a warm-up board.',
    'solution_reviewed': 'You asked Aura to show the move.',
    'not_solved': 'The board ended before you solved it.',
}


def epoch(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00').replace(' ', 'T'))
    except ValueError:
        return None
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)).timestamp()


def _table(name):
    return bool(database.query_one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)))


# ── Games ─────────────────────────────────────────────────────────────────────────────────────

def analysed_games(user):
    rows = database.query_all('SELECT id, played_at, review_response FROM game_history WHERE user_id=? AND review_response IS NOT NULL '
                              'ORDER BY played_at, id', (user,))
    games = []
    for row in rows:
        try:
            review = json.loads(row['review_response'] or '{}')
        except ValueError:
            continue
        color = review.get('player_color')
        side = 'white' if color in ('white', 'w') else 'black' if color in ('black', 'b') else None
        moves = [m for m in review.get('moves_analysis', []) if side and m.get('player_color', side) == side]
        if not moves:
            continue
        counts = {c: sum(m.get('classification') == c for m in moves) for c in ('best', 'excellent', 'good', 'inaccuracy', 'mistake', 'blunder')}
        games.append({'id': row['id'], 'played_at': row['played_at'], 'at': epoch(row['played_at']), 'color': side, 'moves': len(moves),
                      'sound_move_rate': round(100 * sum(counts[c] for c in SOUND) / len(moves), 1),
                      'errors': counts['mistake'] + counts['blunder'], 'blunders': counts['blunder'], 'mistakes': counts['mistake'],
                      'inaccuracies': counts['inaccuracy']})
    return games


def growth(games):
    """Compare the last window of games with the one before. A change is reported only when the difference
    exceeds twice its standard error (roughly a 95% band); otherwise it is called no clear change."""
    need = 2 * GROWTH_WINDOW
    if len(games) < need:
        return {'available': False, 'reason': f'Play {need} games to see your growth. You have {len(games)}.', 'metrics': []}
    earlier, recent = games[-need:-GROWTH_WINDOW], games[-GROWTH_WINDOW:]
    out = []
    for key, label, better in (('sound_move_rate', 'Good moves', 'higher'), ('errors', 'Mistakes and blunders per game', 'lower')):
        a, b = [g[key] for g in earlier], [g[key] for g in recent]
        diff = statistics.mean(b) - statistics.mean(a)
        se = math.sqrt(statistics.variance(a) / len(a) + statistics.variance(b) / len(b))
        clear = se > 0 and abs(diff) > 2 * se
        improved = (diff > 0) == (better == 'higher')
        out.append({'metric': key, 'label': label, 'earlier': round(statistics.mean(a), 2), 'recent': round(statistics.mean(b), 2),
                    'n_each': GROWTH_WINDOW, 'difference': round(diff, 2), 'clear': clear,
                    'statement': (f"{'Improved' if improved else 'Worse'}: {label.lower()} {'rose' if diff > 0 else 'fell'} from "
                                  f"{round(statistics.mean(a), 1)} to {round(statistics.mean(b), 1)}. This is a real change."
                                  if clear else f'{label}: no clear change yet.')})
    return {'available': True, 'reason': f'Your last {GROWTH_WINDOW} games against the {GROWTH_WINDOW} before.', 'metrics': out}


# ── Practice ──────────────────────────────────────────────────────────────────────────────────

def sessions(user):
    if not _table('improve_sessions'):
        return []
    out = []
    for row in database.query_all('SELECT id, weakness_key, state, updated_at FROM improve_sessions WHERE user_id=?', (user,)):
        try:
            out.append({**json.loads(row['state']), '_updated_at': row['updated_at'], '_key': row['weakness_key']})
        except ValueError:
            continue
    return out


def classify(result):
    outcome, support = result.get('outcome'), result.get('support')
    if outcome in ('no_opportunity', None):
        return None
    if support == 'move_shown' or outcome == 'reviewed':
        return 'solution_reviewed'
    if outcome == 'independent':
        return 'independent'
    if outcome == 'self_corrected':
        return 'self_corrected'
    if outcome == 'assisted':
        return 'assisted' if support == 'guided_example' else 'assisted_legacy'
    if outcome == 'needs_review':
        return 'not_solved'
    return None


def practice_record(all_sessions):
    counts = {k: 0 for k in DEFINITIONS}
    legacy, last = 0, None
    by_skill = {}
    for state in all_sessions:
        skill = state.get('skill')
        for result in state.get('results', []):
            kind = classify(result)
            if not kind:
                continue
            if kind == 'assisted_legacy':
                legacy += 1
                kind = 'assisted'
            counts[kind] += 1
            finished = epoch(result.get('completed_at'))
            if skill:
                entry = by_skill.setdefault(skill, {**{k: 0 for k in DEFINITIONS}, 'last_at': None})
                entry[kind] += 1
                if finished:
                    entry['last_at'] = max(entry['last_at'] or 0, finished)
            if finished:
                last = max(last or 0, finished)
    return {'counts': counts, 'total': sum(counts.values()), 'definitions': DEFINITIONS, 'legacy_assisted': legacy, 'last_at': last}, by_skill


# ── Skill map ─────────────────────────────────────────────────────────────────────────────────

def _rate_status(good, total):
    if total < MIN_OBSERVATIONS:
        return 'insufficient'
    rate = good / total
    return 'demonstrated' if rate >= DEMONSTRATED else 'attention' if rate <= ATTENTION else 'mixed'


def skill_map(user, practice_by_skill, weaknesses):
    from training.improve_journey import game_events
    from training.skill_registry import PACKS, GROUPS
    on_plan = {(w.get('journey') or {}).get('skill'): w for w in weaknesses if (w.get('journey') or {}).get('status') in ('detected', 'training', 'relapsed')}
    tier_rows = {}
    if _table('learning_tier_evidence'):
        for r in database.query_all('SELECT skill, MAX(created) last FROM learning_tier_evidence WHERE user_id=? GROUP BY skill', (user,)):
            tier_rows[r['skill']] = r['last']
    areas = {g: [] for g in GROUPS}
    for key, pack in PACKS.items():
        events = game_events(user, key)
        found = sum(e['result'] == 'taken' for e in events)
        missed = len(events) - found
        practice = practice_by_skill.get(key, {**{k: 0 for k in DEFINITIONS}, 'last_at': None})
        solo = practice['independent'] + practice['self_corrected']
        # Guided examples teach by design (and older 'assisted' records cannot be told apart from them),
        # so they are listed but do not count for or against solving on your own.
        attempts = solo + practice['solution_reviewed'] + practice['not_solved']
        game_status = _rate_status(found, len(events))
        practice_status = _rate_status(solo, attempts)
        if game_status != 'insufficient':
            status, basis = game_status, 'games'
        elif practice_status != 'insufficient':
            status, basis = ('practice_only' if practice_status == 'demonstrated' else practice_status), 'practice'
        else:
            status, basis = 'insufficient', None
        last_game = max((e['at'] for e in events), default=None)
        last_practice = max([t for t in (tier_rows.get(key), practice.get('last_at')) if t], default=None)
        summary = []
        if events:
            summary.append(f'{found} of {len(events)} in games')
        if attempts:
            summary.append(f'{solo} of {attempts} in practice')
        areas[pack['group']].append({
            'key': key, 'name': pack['name'], 'status': status, 'basis': basis, 'on_improve_plan': key in on_plan,
            'games': {'opportunities': len(events), 'found': found, 'missed': missed, 'last_at': last_game},
            'practice': {**{k: practice[k] for k in DEFINITIONS}, 'solved_on_own': solo, 'attempts': attempts, 'last_at': last_practice},
            'evidence_count': len(events) + attempts, 'last_seen': max([t for t in (last_game, last_practice) if t], default=None),
            'summary': ' · '.join(summary) or 'Nothing yet'})
    # Live coaching observations use their own taxonomy; they are shown as recorded, never re-mapped.
    if _table('skill_evidence'):
        from skills.taxonomy import FOUNDATION_SKILLS
        for r in database.query_all('SELECT skill_id, SUM(is_positive) pos, COUNT(*) n, MAX(recorded_at) last FROM skill_evidence WHERE player_id=? GROUP BY skill_id', (user,)):
            definition = FOUNDATION_SKILLS.get(r['skill_id'])
            if not definition:
                continue
            area = AREA_OF_CATEGORY.get(definition.category.value, 'Fundamentals')
            status = _rate_status(r['pos'] or 0, r['n'])
            areas.setdefault(area, []).append({
                'key': 'coaching:' + r['skill_id'], 'name': definition.name, 'status': status, 'basis': 'coaching' if status != 'insufficient' else None,
                'on_improve_plan': False, 'coaching': {'positive': r['pos'] or 0, 'negative': r['n'] - (r['pos'] or 0), 'last_at': epoch(r['last'])},
                'evidence_count': r['n'], 'last_seen': epoch(r['last']),
                'summary': f"{r['pos'] or 0} positive and {r['n'] - (r['pos'] or 0)} negative during coached play."})
    return {'areas': [{'area': a, 'skills': s} for a, s in areas.items() if s],
            'rules': {'minimum_observations': MIN_OBSERVATIONS,
                      'demonstrated': f'you got it right {int(DEMONSTRATED * 100)}% of the time or more.',
                      'attention': f'you got it right {int(ATTENTION * 100)}% of the time or less.',
                      'source_order': 'Real games count first, then practice.'}}


def progress(weaknesses):
    """Real-game results before and after practice, one row per skill."""
    from training.skill_registry import PACKS
    rows = {}
    for w in weaknesses:
        j = w.get('journey')
        if j and (j['progress']['before']['chances'] or j['progress']['after']['chances']):
            rows.setdefault(j['family'], {'key': j['family'], 'name': PACKS[j['skill']]['name'], 'status': j['status'], **j['progress']})
    return sorted(rows.values(), key=lambda r: (r['practised_at'] is None, -r['after']['chances'], -r['before']['chances']))


# ── Learning journey ──────────────────────────────────────────────────────────────────────────

STAGE_TITLES = ['Learn the idea', 'Practise', 'Use it in games']


def journey(user):
    from training import learn_service
    catalog = learn_service.catalog(user)
    started = [s for s in catalog if s['session_id']]
    current = None
    open_skills = [s for s in started if not all(t['completed'] for t in s['tiers'])]
    if open_skills:
        s = max(open_skills, key=lambda s: epoch(s['updated_at']) or 0)
        tier = next(t for t in s['tiers'] if not t['completed'])
        current = {'skill': s['key'], 'name': s['name'], 'stage': tier['tier'], 'stage_title': STAGE_TITLES[tier['tier'] - 1],
                   'lesson_passed': s['lesson_passed'], 'solved': tier['solved'], 'required': tier['required'], 'updated_at': epoch(s['updated_at'])}
    completed, due = [], []
    achieved = {}
    if _table('learning_achievements'):
        for r in database.query_all('SELECT skill, tier, completed FROM learning_achievements WHERE user_id=?', (user,)):
            achieved[(r['skill'], r['tier'])] = r['completed']
    for s in catalog:
        for t in s['tiers']:
            if t['completed']:
                completed.append({'skill': s['key'], 'name': s['name'], 'stage': t['tier'], 'stage_title': STAGE_TITLES[t['tier'] - 1],
                                  'completed_at': achieved.get((s['key'], t['tier']))})
                if t['retention'] in ('Review due', 'Refresh recommended'):
                    due.append({'skill': s['key'], 'name': s['name'], 'stage': t['tier'], 'stage_title': STAGE_TITLES[t['tier'] - 1],
                                'reason': t['retention'], 'last_practised': t['last_practised']})
    completed.sort(key=lambda c: -(c['completed_at'] or 0))
    return {'current': current, 'completed': completed, 'reviews_due': due, 'skills_started': len(started)}, catalog


# ── Next move ─────────────────────────────────────────────────────────────────────────────────

def _date(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime('%d %b %Y') if ts else 'an unknown date'


def next_move(games, journey_data, weaknesses, catalog, practice_total):
    """Ordered rules; the first that applies wins. Each returns the evidence it relied on."""
    by_status = lambda s: [w for w in weaknesses if (w.get('journey') or {}).get('status') == s and w.get('supported')]
    relapsed, watching = by_status('relapsed'), by_status('watching')
    candidates = by_status('training') + by_status('detected')
    # Only patterns actually missed in analysed games are described as costing the player; others wait.
    active = [w for w in candidates if w['journey']['games_missed'] > 0]
    unproven = [w for w in candidates if w['journey']['games_missed'] == 0]

    def weakness_evidence(w):
        j, ev = w['journey'], w.get('evidence') or {}
        lines = [f"Missed in {j['games_missed']} of {j['games_with_pattern']} games where it came up."]
        if ev.get('move_number'):
            lines.append(f"Most recent: move {ev['move_number']} on {_date(epoch(ev.get('played_at')))}, you played {ev.get('player_move') or 'another move'}; "
                         f"{ev.get('best_move')} was stronger.")
        lines.append(f"Practice since it was found: {j['practise']['solved']} of {j['practise']['required']} boards solved on your own.")
        return lines

    if relapsed:
        w = relapsed[0]
        return {'kind': 'improve', 'title': f"Sharpen {w['name']} again", 'action': {'page': 'improve', 'key': w['key']},
                'reason': 'It came back in one of your games.', 'rule': 'Mistakes that come back go first.',
                'evidence': weakness_evidence(w)}
    if journey_data['reviews_due']:
        r = journey_data['reviews_due'][0]
        return {'kind': 'review', 'title': f"Review {r['name']}", 'action': {'page': 'learn', 'key': r['skill']},
                'reason': f"You completed {r['stage_title']} a while ago. Time for a quick refresh.", 'rule': 'Refresh old skills before new ones.',
                'evidence': [f"Stage completed and marked '{r['reason']}'.",
                             f"Last practised on {_date(r['last_practised'])}; a refresh is due after 3 days."]}
    if active:
        w = active[0]
        return {'kind': 'improve', 'title': f"Fix {w['name']}", 'action': {'page': 'improve', 'key': w['key']},
                'reason': 'This costs you the most in your games.',
                'rule': 'Fix your own mistakes before new skills.',
                'evidence': weakness_evidence(w) + [f"{w['priority']}."]}
    current = journey_data['current']
    if current:
        return {'kind': 'learn', 'title': f"Continue {current['name']}", 'action': {'page': 'learn', 'key': current['skill']},
                'reason': f"You are part-way through {current['stage_title']}.", 'rule': 'Finish what you started.',
                'evidence': [f"Stage {current['stage']}: {current['solved']} of {current['required']} credited.",
                             f"Last activity on {_date(current['updated_at'])}."]}
    if unproven:
        w = unproven[0]
        return {'kind': 'improve', 'title': f"Check {w['name']}", 'action': {'page': 'improve', 'key': w['key']},
                'reason': 'Aura spotted this earlier. It is worth a check.',
                'rule': 'This comes after mistakes seen in your games.',
                'evidence': [f"On your Improve list from {w.get('skill') or 'game analysis'} ({w['priority']}).",
                             f"Came up in {w['journey']['games_with_pattern']} analysed games; missed in 0 (your analysed games)."]}
    if watching:
        w = watching[0]
        return {'kind': 'play', 'title': 'Play a game', 'action': {'page': 'play'},
                'reason': f"Your practice on {w['name']} is done; Aura now checks whether you use it in real games.",
                'rule': 'After practice, prove it in a real game.',
                'evidence': [f"{w['journey']['practise']['solved']} practice boards solved on your own since the pattern was found.",
                             f"{w['journey']['prove']['taken']} of {w['journey']['prove']['required']} real games with the chance taken so far."]}
    if not games:
        return {'kind': 'play' if practice_total else 'start', 'title': 'Play a game' if practice_total else 'Play your first game',
                'action': {'page': 'play'}, 'reason': 'Play one game so Aura can see how you play.',
                'rule': 'Aura needs at least one game.',
                'evidence': ['You have no analysed games yet.'] + ([f'{practice_total} practice boards recorded.'] if practice_total else [])}
    starter = next((s for s in catalog if not s['session_id']), None)
    if starter:
        return {'kind': 'learn', 'title': f"Start {starter['name']}", 'action': {'page': 'learn', 'key': starter['key']},
                'reason': 'Nothing to fix right now. Learn something new.',
                'rule': 'Nothing to fix, so try a new skill.',
                'evidence': [f'{len(games)} games reviewed, nothing on your Improve plan.']}
    return {'kind': 'play', 'title': 'Play a game', 'action': {'page': 'play'}, 'reason': 'You are all caught up. Play another game.',
            'rule': 'Nothing else is waiting.', 'evidence': [f'{len(games)} analysed games.']}


def _remember(user, move):
    """Record the recommendation for the Developer Lab when it changes."""
    from services.lab_trace import record_decision
    if not _table('lab_decisions'):
        record_decision(user, 'recommendation', move)
        return
    last = database.query_one("SELECT data FROM lab_decisions WHERE user_id=? AND step='recommendation' ORDER BY id DESC LIMIT 1", (user,))
    if not last or json.loads(last['data']).get('title') != move['title']:
        record_decision(user, 'recommendation', move)


def build(user):
    from training.improve_service import profile as weaknesses_for
    started = time.perf_counter()
    games = analysed_games(user)
    all_sessions = sessions(user)
    record, by_skill = practice_record(all_sessions)
    weaknesses = weaknesses_for(user)
    journey_data, catalog = journey(user)
    move = next_move(games, journey_data, weaknesses, catalog, record['total'])
    _remember(user, move)
    return {
        'player': {'id': user, 'games_analysed': len(games), 'first_game_at': games[0]['at'] if games else None,
                   'last_game_at': games[-1]['at'] if games else None, 'practice_boards': record['total'], 'last_practice_at': record['last_at']},
        'next_move': move,
        'progress': progress(weaknesses),
        'skill_map': skill_map(user, by_skill, weaknesses),
        'journey': journey_data,
        'practice_record': record,
        'games': {'recent': list(reversed(games[-8:])), 'growth': growth(games), 'total': len(games)},
        'generated_ms': round((time.perf_counter() - started) * 1000),
        'limitations': [
            'Good practice does not always mean you will spot it in a game.',
            'Aura only counts a skill when it was the best move.',
            'There is no accuracy score, because one missed checkmate would distort it.',
        ],
    }
