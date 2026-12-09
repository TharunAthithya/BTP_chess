"""Developer Lab read models (testing phase). Every number is read from a stored record or a recorded
measurement; when something was never recorded the view says so instead of estimating it."""
import hashlib
import json
import math
import os
import secrets
import statistics
from datetime import datetime, timezone

import chess
import database
from services import mentor_lab
from services.profile_view import _table, analysed_games, epoch
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')  # never overrides variables already set

CACHES = mentor_lab.CACHES


# ── Access ────────────────────────────────────────────────────────────────────────────────────

def admin_token():
    return os.getenv('AURA_ADMIN_TOKEN') or os.getenv('MENTOR_ADMIN_TOKEN') or ''


def enabled():
    return len(admin_token()) >= 32


def authorised(token):
    return enabled() and secrets.compare_digest(token or '', admin_token())


# ── Helpers ───────────────────────────────────────────────────────────────────────────────────

def _json(text, default=None):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


def _percentile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    k = (len(ordered) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo), 1)


def _decisions(user, where='', params=()):
    if not _table('lab_decisions'):
        return []
    rows = database.query_all(f'SELECT id, at, session_id, exercise_id, step, data FROM lab_decisions WHERE user_id=? {where} ORDER BY id', (user, *params))
    return [{**{k: r[k] for k in ('id', 'at', 'session_id', 'exercise_id', 'step')}, 'data': _json(r['data'], {})} for r in rows]


def _sessions(user):
    if not _table('improve_sessions'):
        return []
    out = []
    for r in database.query_all('SELECT id, weakness_key, state, updated_at FROM improve_sessions WHERE user_id=?', (user,)):
        state = _json(r['state'])
        if state:
            out.append(state)
    return out


# ── Players and decision roots ────────────────────────────────────────────────────────────────

def players():
    rows = {}
    for r in database.query_all('SELECT user_id, COUNT(*) n, MAX(played_at) last FROM game_history WHERE review_response IS NOT NULL GROUP BY user_id'):
        rows.setdefault(r['user_id'], {'id': r['user_id']}).update(games=r['n'], last_game=r['last'])
    if _table('improve_sessions'):
        for r in database.query_all('SELECT user_id, COUNT(*) n, MAX(updated_at) last FROM improve_sessions GROUP BY user_id'):
            rows.setdefault(r['user_id'], {'id': r['user_id']}).update(sessions=r['n'], last_session=r['last'])
    if _table('lab_decisions'):
        for r in database.query_all('SELECT user_id, COUNT(*) n FROM lab_decisions GROUP BY user_id'):
            rows.setdefault(r['user_id'], {'id': r['user_id']}).update(traced_decisions=r['n'])
    return sorted(rows.values(), key=lambda p: (-(p.get('traced_decisions') or 0), -(p.get('games') or 0), p['id']))


def roots(user):
    """Things that can be traced for a player: analysed games, practice boards and coach answers."""
    games = [{'type': 'game', 'id': g['id'], 'at': g['played_at'], 'label': f"Game {g['id']} · {g['moves']} moves as {g['color']} · {g['errors']} mistakes/blunders"}
             for g in reversed(analysed_games(user))]
    boards, seen = [], set()
    for d in reversed(_decisions(user, "AND step='exercise_selected'")):
        seen.add(d['exercise_id'])
        boards.append({'type': 'exercise', 'id': d['exercise_id'], 'at': d['at'], 'traced': True,
                       'label': f"{d['data'].get('skill')} level {d['data'].get('level')} board · selected in {d['data'].get('search_seconds')}s"})
    for state in _sessions(user):
        for r in reversed(state.get('results', [])):
            if r.get('exercise_id') and r['exercise_id'] not in seen:
                seen.add(r['exercise_id'])
                boards.append({'type': 'exercise', 'id': r['exercise_id'], 'at': epoch(r.get('completed_at')), 'traced': False,
                               'label': f"{state.get('skill') or state.get('weakness', {}).get('name', '?')} board · {r.get('outcome')} (stored result only)"})
    answers = [{'type': 'tutor', 'id': d['id'], 'at': d['at'], 'label': f"Coach: {d['data'].get('intent')} question"} for d in reversed(_decisions(user, "AND step='tutor_answer'"))]
    return {'games': games[:40], 'exercises': boards[:60], 'tutor': answers[:40]}


# ── Decision explorer ─────────────────────────────────────────────────────────────────────────

def trace_game(user, game_id):
    from training.improve_service import theme_matches, profile as weaknesses_for
    from training.skill_registry import PACKS
    row = database.query_one('SELECT id, played_at, review_response FROM game_history WHERE id=? AND user_id=?', (game_id, user))
    if not row:
        return None
    review = _json(row['review_response'], {})
    side = 'white' if review.get('player_color') in ('white', 'w') else 'black'
    moves = [m for m in review.get('moves_analysis', []) if m.get('player_color', side) == side]
    analysis = [{'move_number': m.get('move_number'), 'played': m.get('player_move'), 'best': m.get('best_move'), 'classification': m.get('classification'),
                 'centipawn_loss': m.get('centipawn_loss'), 'eval_before_cp': m.get('evaluation_before_cp'), 'eval_after_cp': m.get('evaluation_after_cp'),
                 'best_line': m.get('best_line')} for m in moves]
    detections = []
    for m in moves:
        try:
            board = chess.Board(m['fen_before']); best = board.parse_san(m['best_move']); played = board.parse_san(m['player_move'])
        except (KeyError, ValueError, TypeError):
            continue
        for key, pack in PACKS.items():
            if theme_matches(board, best, key):
                taken = played == best or theme_matches(board, played, key)
                detections.append({'skill': key, 'name': pack['name'], 'move_number': m.get('move_number'), 'best': m['best_move'], 'played': m['player_move'],
                                   'result': 'taken' if taken else 'missed' if m.get('classification') in ('mistake', 'blunder') else 'not costly',
                                   'fen': m['fen_before']})
    skills = sorted({d['skill'] for d in detections})
    linked = []
    for w in weaknesses_for(user):
        j = w.get('journey') or {}
        if any(e['game_id'] == game_id for e in j.get('recent_games', [])) or (w.get('evidence') or {}).get('game_id') == game_id:
            linked.append({'key': w['key'], 'name': w['name'], 'status': j.get('status'), 'priority': w['priority'], 'skill': j.get('skill')})
    played_at = epoch(row['played_at']) or 0
    recs = [d for d in _decisions(user, "AND step='recommendation'") if (epoch(d['at']) or 0) >= played_at][:3]
    selected = [d for d in _decisions(user, "AND step='exercise_selected'") if (epoch(d['at']) or 0) >= played_at and d['data'].get('skill') in skills][:5]
    responses = []
    for d in selected:
        responses += _decisions(user, "AND exercise_id=? AND step IN ('player_move','exercise_finished')", (d['exercise_id'],))
    evidence = []
    if _table('learning_tier_evidence') and skills:
        marks = ','.join('?' * len(skills))
        evidence = database.query_all(f'SELECT attempt_id, skill, tier, independent, family, created FROM learning_tier_evidence WHERE user_id=? AND skill IN ({marks}) AND created>=? ORDER BY created',
                                      (user, *skills, played_at))
    steps = [
        {'step': 'Engine analysis', 'source': 'game_history.review_response', 'summary': f"{len(analysis)} of your moves analysed; "
         f"{sum(a['classification'] in ('mistake', 'blunder') for a in analysis)} mistakes or blunders.", 'items': analysis},
        {'step': 'Skill detection', 'source': 'skill evaluators (skill_registry.EVALUATORS) on each position', 'summary':
         f"{len(detections)} positions where the engine's best move used a Learn skill: "
         f"{sum(d['result'] == 'taken' for d in detections)} taken, {sum(d['result'] == 'missed' for d in detections)} missed." if detections else
         'No position in this game had a best move that uses one of the Learn skills.', 'items': detections},
        {'step': 'Weaknesses and recommendation', 'source': 'improve_journey + lab_decisions(recommendation)', 'summary':
         (f"Linked to {len(linked)} Improve pattern(s). " if linked else 'Not linked to any Improve pattern. ') +
         (f"{len(recs)} recommendation(s) recorded after this game." if recs else 'No recommendation has been recorded since this game.'), 'items': linked + recs},
        {'step': 'Exercise selection', 'source': 'lab_decisions(exercise_selected)', 'summary':
         f"{len(selected)} practice board(s) selected for the detected skills after this game." if selected else
         'No practice board has been selected for these skills since this game (or it was selected before tracing was added).', 'items': selected},
        {'step': 'Player response', 'source': 'lab_decisions(player_move, exercise_finished)', 'summary':
         f"{len(responses)} recorded move/result step(s)." if responses else 'No recorded moves on those boards yet.', 'items': responses},
        {'step': 'Updated evidence', 'source': 'learning_tier_evidence', 'summary':
         f"{len(evidence)} practice evidence row(s) for these skills since this game; {sum(e['independent'] for e in evidence)} independent." if evidence else
         'No new practice evidence for these skills since this game.', 'items': evidence},
    ]
    return {'kind': 'game', 'id': game_id, 'played_at': row['played_at'], 'color': side, 'steps': steps}


def trace_exercise(user, exercise_id):
    rows = _decisions(user, 'AND exercise_id=?', (exercise_id,))
    stored = None
    for state in _sessions(user):
        for r in state.get('results', []):
            if r.get('exercise_id') == exercise_id:
                stored = {**r, 'session_id': state.get('id'), 'skill': state.get('skill')}
        if state.get('exercise', {}).get('id') == exercise_id and not stored:
            ex = state['exercise']
            stored = {'in_progress': True, 'session_id': state.get('id'), 'skill': state.get('skill'), 'fen': ex.get('fen'), 'attempts': ex.get('attempts'),
                      'mistakes': ex.get('mistakes'), 'move_shown': bool(ex.get('hints') or ex.get('revealed')), 'clues': ex.get('nudges', 0)}
    if not rows and not stored:
        return None
    engine = []
    if rows and _table('lab_engine_requests'):
        first, last = rows[0]['at'], rows[-1]['at']
        engine = [dict(r) for r in database.query_all(
            "SELECT id, at, caller, depth, time_limit, multipv, duration_ms, outcome FROM lab_engine_requests "
            "WHERE julianday(at) BETWEEN julianday(?) - 60.0/86400 AND julianday(?) + 5.0/86400 AND caller LIKE 'training.%' ORDER BY id", (first, last))]
    evidence = database.query_all('SELECT attempt_id, skill, tier, independent, family, created FROM learning_tier_evidence WHERE attempt_id=?', (exercise_id,)) if _table('learning_tier_evidence') else []
    return {'kind': 'exercise', 'id': exercise_id, 'stored_result': stored, 'steps': rows, 'engine_requests_in_window': engine,
            'evidence_written': evidence,
            'note': None if rows else 'This board finished before decision tracing was added; only its stored result is available.'}


def trace_tutor(user, decision_id):
    rows = _decisions(user, "AND id=? AND step='tutor_answer'", (decision_id,))
    if not rows:
        return None
    d = rows[0]
    context = _decisions(user, "AND exercise_id=? AND step='exercise_selected'", (d['exercise_id'],)) if d['exercise_id'] else []
    return {'kind': 'tutor', 'id': decision_id, 'decision': d, 'board': context[0]['data'] if context else None}


# ── Engine view ───────────────────────────────────────────────────────────────────────────────

def engine_requests(limit=100, caller=None, outcome=None, user=None):
    if not _table('lab_engine_requests'):
        return {'requests': [], 'callers': []}
    where, params = [], []
    if caller:
        where.append('caller=?'); params.append(caller)
    if outcome:
        where.append('outcome=?'); params.append(outcome)
    if user is not None:
        where.append('user_id=?'); params.append(user)
    clause = ('WHERE ' + ' AND '.join(where)) if where else ''
    rows = [dict(r) for r in database.query_all(f'SELECT id, at, kind, caller, fen, depth, time_limit, multipv, duration_ms, outcome, error FROM lab_engine_requests {clause} ORDER BY id DESC LIMIT ?', (*params, min(500, limit)))]
    caller_clause = 'WHERE user_id=?' if user is not None else ''
    callers = [dict(r) for r in database.query_all(f'SELECT caller, COUNT(*) n, SUM(outcome=\'error\') errors, AVG(duration_ms) mean_ms FROM lab_engine_requests {caller_clause} GROUP BY caller ORDER BY n DESC', (user,) if user is not None else ())]
    return {'requests': rows, 'callers': callers}


def engine_request(request_id, user=None):
    if not _table('lab_engine_requests'):
        return None
    row = database.query_one('SELECT * FROM lab_engine_requests WHERE id=?' + (' AND user_id=?' if user is not None else ''),
                             (request_id, user) if user is not None else (request_id,))
    if not row:
        return None
    return {**row, 'candidates': _json(row['candidates'], [])}


# ── Cache view ────────────────────────────────────────────────────────────────────────────────

def caches():
    out = []
    for table in CACHES:
        counts = database.query_one(f'SELECT COUNT(*) records, SUM(expires_at<=CURRENT_TIMESTAMP) expired, SUM(hit_count) stored_hits FROM {table}')
        ops = database.query_all('SELECT outcome, duration_ms, at FROM mentor_measurements WHERE operation=?', (table,))
        hits = sum(o['outcome'] == 'hit' for o in ops); misses = sum(o['outcome'] == 'miss' for o in ops); errors = sum(o['outcome'] == 'error' for o in ops)
        durations = [o['duration_ms'] for o in ops]
        cols = [c['name'] for c in database.query_all(f'PRAGMA table_info({table})')]
        show = [c for c in ('hash_key', 'fen', 'depth', 'multipv', 'played_move', 'best_move', 'player_style', 'learning_level', 'difficulty', 'created_at', 'expires_at', 'last_used', 'hit_count') if c in cols]
        recent = [dict(r) for r in database.query_all(f'SELECT {", ".join(show)} FROM {table} ORDER BY last_used DESC LIMIT 25')]
        for r in recent:
            r['hash_key'] = r['hash_key'][:12]
        out.append({'name': table, 'records': counts['records'], 'expired': counts['expired'] or 0, 'stored_hit_counter': counts['stored_hits'] or 0,
                    'lookups': len(ops), 'hits': hits, 'misses': misses, 'errors': errors,
                    'hit_rate': round(100 * hits / (hits + misses), 1) if hits + misses else None,
                    'lookup_ms_p50': _percentile(durations, .5), 'lookup_ms_p95': _percentile(durations, .95),
                    'last_lookup': max((o['at'] for o in ops), default=None), 'recent_entries': recent})
    return {'caches': out, 'note': 'Hits, misses, errors and lookup time come from measured lookups (last 30 days). '
                                    'The stored hit counter is the lifetime counter kept in each cache table.'}


def player_cache_usage(user):
    """Cache lookups made by one authenticated player; shared cache rows are excluded."""
    if not _table('mentor_measurements'):
        return {'caches': [], 'attribution_since': None}
    started = database.query_one("SELECT value FROM mentor_metadata WHERE key='player_cache_attribution_started_at'") if _table('mentor_metadata') else None
    rows = database.query_all('''SELECT operation, outcome, duration_ms, at FROM mentor_measurements
        WHERE user_id=? AND operation IN ('engine_cache','general_cache','personalized_cache')''', (user,))
    result = []
    for operation in CACHES:
        samples = [row for row in rows if row['operation'] == operation]
        hits = sum(row['outcome'] == 'hit' for row in samples)
        misses = sum(row['outcome'] == 'miss' for row in samples)
        times = [row['duration_ms'] for row in samples]
        result.append({'name': operation, 'lookups': len(samples), 'hits': hits, 'misses': misses,
                       'errors': sum(row['outcome'] == 'error' for row in samples),
                       'hit_rate': round(100 * hits / (hits + misses), 1) if hits + misses else None,
                       'lookup_ms_p50': _percentile(times, .5), 'lookup_ms_p95': _percentile(times, .95),
                       'last_lookup': max((row['at'] for row in samples), default=None)})
    return {'caches': result, 'attribution_since': started['value'] if started else None,
            'note': 'Only authenticated lookups recorded since per-player attribution began are counted. '
                    'Cache entries themselves are shared and have no player ownership. '
                    'The personalized response cache is bypassed by the live coaching flow for isolation.'}


# ── Model view ────────────────────────────────────────────────────────────────────────────────

def model(user):
    from skills.state import calculate_evidence_weight
    from skills.models import SkillEvidence
    from training import skill_mastery
    from training.skill_registry import PACKS
    skills = [dict(r) for r in database.query_all('SELECT skill_id, score, confidence, mastery, evidence_count, status, last_evidence_at FROM player_skills WHERE player_id=? ORDER BY evidence_count DESC', (user,))]
    observations = []
    if _table('skill_evidence'):
        for r in database.query_all('SELECT skill_id, event_type, move, severity, confidence, evaluation_loss, is_positive, relevance, recorded_at FROM skill_evidence WHERE player_id=? ORDER BY id DESC LIMIT 60', (user,)):
            item = dict(r)
            try:
                item['computed_weight'] = calculate_evidence_weight(SkillEvidence(player_id=user, skill_id=r['skill_id'], event_type=r['event_type'] or '',
                    severity=r['severity'] or 'LOW', confidence=min(1, max(0, r['confidence'] or 0)), evaluation_loss=max(0, r['evaluation_loss'] or 0),
                    is_positive=bool(r['is_positive']), relevance=r['relevance'] or 'primary'))
            except Exception as error:
                item['computed_weight'] = None; item['weight_error'] = str(error)[:120]
            observations.append(item)
    mastery = []
    for key, pack in PACKS.items():
        for level in (2, 3):
            est = skill_mastery.estimate(user, key, level)
            if est['opportunities']:
                mastery.append({'skill': key, 'name': pack['name'], 'level': level, **{k: est.get(k) for k in ('estimate', 'lower_bound', 'target', 'confidence', 'opportunities', 'ready', 'retention_checked', 'review_due')}})
    traits = [dict(r) for r in database.query_all('SELECT trait_name, value, confidence, evidence_count, trend, last_updated FROM player_dna_traits WHERE user_id=? ORDER BY trait_name', (user,))]
    return {'skills': skills, 'observations': observations, 'practice_mastery': mastery, 'dna_traits': traits,
            'methods': {**(mentor_lab.snapshot(user, 'all')['model_method'] if _table('mentor_measurements') else {}),
                        'practice_mastery': 'Learn readiness (training/skill_mastery.py): independent solves over distinct structures per day; estimate = (successes + 2) / (n + 4); '
                                            'lower bound = one-sided 90% Wilson interval; ready needs the lower bound within 10 points of the target, recent rate at target and 3+ structures.'},
            'limitations': ['player_skills scores are heuristic moving estimates, not probabilities of success.',
                            'Many player_skills rows start at the prior (score 50, 0 observations) until coached play records evidence.',
                            'Player DNA rows cannot separate seeded priors from observations; they stay experimental and are not shown to players.',
                            'Practice mastery uses practice boards only; it does not measure transfer to games.']}


# ── System health ─────────────────────────────────────────────────────────────────────────────

def health():
    ops = {}
    for r in database.query_all('SELECT operation, outcome, duration_ms, at FROM mentor_measurements'):
        ops.setdefault(r['operation'], []).append(r)
    operations = []
    for name, rows in sorted(ops.items()):
        durations = [r['duration_ms'] for r in rows]
        ok = [r['at'] for r in rows if r['outcome'] != 'error']
        bad = [r['at'] for r in rows if r['outcome'] == 'error']
        operations.append({'operation': name, 'calls': len(rows), 'errors': len(bad), 'error_rate': round(100 * len(bad) / len(rows), 1),
                           'p50_ms': _percentile(durations, .5), 'p95_ms': _percentile(durations, .95),
                           'last_success': max(ok, default=None), 'last_error': max(bad, default=None)})
    engine = None
    if _table('lab_engine_requests'):
        e = database.query_all('SELECT duration_ms, outcome, at FROM lab_engine_requests')
        if e:
            engine = {'requests': len(e), 'errors': sum(r['outcome'] == 'error' for r in e), 'p50_ms': _percentile([r['duration_ms'] for r in e], .5),
                      'p95_ms': _percentile([r['duration_ms'] for r in e], .95), 'last_success': max((r['at'] for r in e if r['outcome'] == 'success'), default=None)}
    games = database.query_all('SELECT review_response FROM game_history')
    reviewed = coloured = distorted = 0
    for g in games:
        review = _json(g['review_response'])
        if review:
            reviewed += 1
            coloured += review.get('player_color') in ('white', 'black', 'w', 'b')
            distorted += (review.get('average_centipawn_loss') or 0) > 500
    sessions = database.query_all('SELECT state FROM improve_sessions') if _table('improve_sessions') else []
    unreadable = sum(_json(s['state']) is None for s in sessions)
    count = lambda t: database.query_one(f'SELECT COUNT(*) n FROM {t}')['n'] if _table(t) else 0
    last = lambda sql: (database.query_one(sql) or {}).get('v')
    return {
        'operations': operations, 'engine_requests': engine,
        'coverage': {'games': len(games), 'games_with_review': reviewed, 'reviews_with_player_colour': coloured,
                     'reviews_with_distorted_accuracy': distorted, 'practice_sessions': len(sessions), 'unreadable_sessions': unreadable,
                     'practice_evidence_rows': count('learning_tier_evidence'), 'coaching_observations': count('skill_evidence'),
                     'traced_decisions': count('lab_decisions'), 'traced_engine_requests': count('lab_engine_requests')},
        'last_activity': {'game_saved': last('SELECT MAX(played_at) v FROM game_history'),
                          'practice_evidence': last('SELECT MAX(created) v FROM learning_tier_evidence') if _table('learning_tier_evidence') else None,
                          'decision_traced': last('SELECT MAX(at) v FROM lab_decisions') if _table('lab_decisions') else None,
                          'engine_request': last('SELECT MAX(at) v FROM lab_engine_requests') if _table('lab_engine_requests') else None},
        'instrumented_since': last("SELECT value v FROM mentor_metadata WHERE key='instrumented_at'"),
        'notes': ['Latency and errors come from recorded calls kept for 30 days.',
                  '“Distorted accuracy” counts reviews whose average centipawn loss exceeds 500, usually from mate scores; their stored accuracy is misleading.'],
    }


# ── Testing tools ─────────────────────────────────────────────────────────────────────────────

PRIVATE_FIELDS = ('question', 'restated', 'answer')


def _pseudonym(user):
    return 'player-' + hashlib.sha256(('aura-lab:' + user).encode()).hexdigest()[:10]


def export(user):
    """Redacted export: player id pseudonymised, free text written by the player or the coach removed."""
    decisions = []
    for d in _decisions(user):
        data = {k: ('[redacted]' if k in PRIVATE_FIELDS else v) for k, v in d['data'].items()}
        decisions.append({**{k: d[k] for k in ('at', 'step', 'session_id', 'exercise_id')}, 'data': data})
    from services import profile_view
    profile = profile_view.build(user)
    profile['player']['id'] = _pseudonym(user)
    return {'exported_at': datetime.now(timezone.utc).isoformat(), 'player': _pseudonym(user), 'redaction': list(PRIVATE_FIELDS) + ['player id'],
            'profile': profile, 'decisions': decisions, 'health': health()}


def cache_maintenance(action, confirmation):
    if action not in ('clear', 'cleanup') or confirmation != ('CLEAR ALL CACHES' if action == 'clear' else 'REMOVE EXPIRED CACHES'):
        raise ValueError('Type the exact confirmation for this action.')
    total = 0
    with database.get_connection() as c:
        for table in CACHES:
            total += c.execute(f'DELETE FROM {table}' + ('' if action == 'clear' else ' WHERE expires_at<=CURRENT_TIMESTAMP')).rowcount
        c.execute('INSERT INTO mentor_audit(at,action,affected) VALUES (?,?,?)', (datetime.now(timezone.utc).isoformat(), 'lab:' + action, total))
    return {'affected': total}


def audit():
    return [dict(r) for r in database.query_all('SELECT at, action, affected FROM mentor_audit ORDER BY id DESC LIMIT 50')]
