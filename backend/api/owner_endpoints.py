"""Read-only beta overview for the named owner with a separate private code."""
import os
import secrets
from fastapi import APIRouter, Depends, Header, HTTPException
from api.auth import connect, resolve_token
import database
from services import dev_lab, lab_trace  # initialize trace schema before owner reads old engine rows

router = APIRouter(prefix='/api/owner', tags=['Owner'])


@router.get('/eligibility')
def eligibility(authorization: str = Header(default='')):
    account = resolve_token(authorization[7:]) if authorization.startswith('Bearer ') else None
    username = os.environ.get('AURA_OWNER_USERNAME', '')
    return {'owner': bool(account and username and account['username'].casefold() == username.casefold())}


def owner(authorization: str = Header(default=''), x_owner_code: str = Header(default='', alias='X-Owner-Code')):
    account = resolve_token(authorization[7:]) if authorization.startswith('Bearer ') else None
    username = os.environ.get('AURA_OWNER_USERNAME', '')
    if not account:
        raise HTTPException(401, 'Please sign in.')
    if not username or account['username'].casefold() != username.casefold():
        raise HTTPException(403, 'Owner access only.')
    expected = os.environ.get('AURA_OWNER_CODE', '')
    if len(expected) < 32 or not secrets.compare_digest(x_owner_code, expected):
        raise HTTPException(403, 'Enter the private owner code.')
    return account


def account_rows():
    with connect() as conn:
        accounts = [dict(row) for row in conn.execute('SELECT id, username, created_at FROM accounts ORDER BY created_at DESC')]
    activity = {row['id']: row for row in dev_lab.players()}
    return [{'id': a['id'], 'username': a['username'], 'created_at': a['created_at'],
             'games': activity.get(a['id'], {}).get('games', 0),
             'practice_sessions': activity.get(a['id'], {}).get('sessions', 0),
             'last_game': activity.get(a['id'], {}).get('last_game')}
            for a in accounts]


def has_table(name):
    return database.query_one("SELECT 1 present FROM sqlite_master WHERE type='table' AND name=?", (name,)) is not None


def count(table, user=None):
    if not has_table(table):
        return 0
    column = {'game_history': 'user_id', 'improve_sessions': 'user_id',
              'skill_evidence': 'player_id'}[table]
    where = f' WHERE {column}=?' if user else ''
    return database.query_one(f'SELECT COUNT(*) n FROM {table}{where}', (user,) if user else ())['n']


PRIVATE_KEYS = {'question', 'restated', 'answer', 'prompt', 'message', 'chat',
                'reply', 'text', 'content', 'response', 'response_text', 'coach_response',
                'password', 'password_hash', 'salt', 'token'}


def redact(value):
    if isinstance(value, dict):
        return {key: ('[redacted]' if key.lower() in PRIVATE_KEYS else redact(item))
                for key, item in value.items() if 'tutor' not in key.lower() and 'chat' not in key.lower()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def known_player(player_id):
    if not any(a['id'] == player_id for a in account_rows()):
        raise HTTPException(404, 'Player not found.')


@router.get('/overview')
def overview(_: dict = Depends(owner)):
    accounts = account_rows()
    operations = []
    if has_table('mentor_measurements'):
        operations = database.query_all("SELECT operation, COUNT(*) calls, SUM(outcome='error') errors, ROUND(AVG(duration_ms),1) avg_ms FROM mentor_measurements GROUP BY operation")
    return {'accounts': accounts,
            'totals': {'accounts': len(accounts), 'reviewed_games': sum(a['games'] for a in accounts),
                       'practice_sessions': sum(a['practice_sessions'] for a in accounts)},
            'health': {'operations': operations, 'engine_requests': None,
                       'coverage': {'all_saved_games': count('game_history'),
                                    'practice_sessions': count('improve_sessions'),
                                    'skill_observations': count('skill_evidence')}},
            'note': 'Account cards cover registered logins. Database totals and recorded operations include legacy and test player IDs in this database. CPU, memory, disk, network and cost are shown in Railway.'}


@router.get('/combined')
def combined(_: dict = Depends(owner)):
    """Additive player measurements; existing global health/engine endpoints stay sitewide."""
    accounts = account_rows()
    ids = [account['id'] for account in accounts]
    totals = {'accounts': len(ids), 'reviewed_games': sum(a['games'] for a in accounts),
              'practice_sessions': sum(a['practice_sessions'] for a in accounts),
              'skill_observations': sum(count('skill_evidence', user) for user in ids)}
    for table, key, column in (('learning_tier_evidence', 'practice_evidence_rows', 'user_id'),):
        totals[key] = sum(database.query_one(f'SELECT COUNT(*) n FROM {table} WHERE {column}=?', (user,))['n']
                          for user in ids) if has_table(table) else 0
    if has_table('lab_decisions') and ids:
        totals['practice_decisions'] = sum(database.query_one('''SELECT COUNT(*) n FROM lab_decisions
            WHERE user_id=? AND step NOT LIKE 'tutor%' AND step NOT LIKE 'chat%' ''', (user,))['n'] for user in ids)
    else:
        totals['practice_decisions'] = 0
    totals['skill_states'] = sum(database.query_one('SELECT COUNT(*) n FROM player_skills WHERE player_id=?', (user,))['n']
                                 for user in ids) if has_table('player_skills') else 0
    totals['dna_traits'] = sum(database.query_one('SELECT COUNT(*) n FROM player_dna_traits WHERE user_id=?', (user,))['n']
                               for user in ids) if has_table('player_dna_traits') else 0
    totals['practice_readiness_rows'] = 0
    for user in ids:
        try:
            totals['practice_readiness_rows'] += len(dev_lab.model(user)['practice_mastery'])
        except (KeyError, ValueError):
            pass
    skills = []
    if has_table('player_skills') and ids:
        marks = ','.join('?' for _ in ids)
        skills = database.query_all(f'''SELECT skill_id, COUNT(*) players,
            SUM(evidence_count) observations, ROUND(AVG(score), 1) mean_score
            FROM player_skills WHERE player_id IN ({marks}) GROUP BY skill_id
            ORDER BY observations DESC''', tuple(ids))
    return {'totals': totals, 'skills': skills,
            'note': 'Combined values cover registered accounts only. Mean skill scores are descriptive averages of heuristic estimates; they are not group mastery.'}


@router.get('/players/{player_id}')
def player(player_id: str, _: dict = Depends(owner)):
    account = next((a for a in account_rows() if a['id'] == player_id), None)
    if account is None:
        raise HTTPException(404, 'Player not found.')
    skills = database.query_all('SELECT skill_id, score, confidence, evidence_count FROM player_skills WHERE player_id=? ORDER BY evidence_count DESC LIMIT 50', (player_id,)) if has_table('player_skills') else []
    return {'account': account, 'mentor': {
        'metrics': [{'key': 'games', 'label': 'Saved games', 'value': count('game_history', player_id)},
                    {'key': 'practice', 'label': 'Practice sessions', 'value': count('improve_sessions', player_id)},
                    {'key': 'evidence', 'label': 'Skill observations', 'value': count('skill_evidence', player_id)}],
        'skills': skills, 'warnings': [], 'limitations': ['Skill scores are heuristic estimates, not measured mastery.']}}


@router.get('/players/{player_id}/activity')
def player_activity(player_id: str, _: dict = Depends(owner)):
    """Only rows with an explicit player ID; no global cache or engine estimates."""
    known_player(player_id)
    def scoped(table, column, expression='COUNT(*)'):
        if not has_table(table):
            return None
        return database.query_one(f'SELECT {expression} value FROM {table} WHERE {column}=?', (player_id,))['value']

    metrics = {
        'saved_games': scoped('game_history', 'user_id'),
        'reviewed_games': scoped('game_history', 'user_id', 'COUNT(review_response)'),
        'practice_sessions': scoped('improve_sessions', 'user_id'),
        'skill_observations': scoped('skill_evidence', 'player_id'),
        'practice_evidence_rows': scoped('learning_tier_evidence', 'user_id'),
        'skill_states': scoped('player_skills', 'player_id'),
        'dna_traits': scoped('player_dna_traits', 'user_id'),
    }
    if has_table('lab_decisions'):
        metrics['practice_decisions'] = database.query_one('''SELECT COUNT(*) value FROM lab_decisions
            WHERE user_id=? AND step NOT LIKE 'tutor%' AND step NOT LIKE 'chat%' ''', (player_id,))['value']
    else:
        metrics['practice_decisions'] = None
    last_activity = {
        'game_saved': scoped('game_history', 'user_id', 'MAX(played_at)'),
        'practice_updated': scoped('improve_sessions', 'user_id', 'MAX(updated_at)'),
        'skill_observed': scoped('skill_evidence', 'player_id', 'MAX(recorded_at)'),
        'practice_evidence': scoped('learning_tier_evidence', 'user_id', 'MAX(created)'),
    }
    return {'metrics': metrics, 'last_activity': last_activity,
            'note': 'Only records explicitly linked to this account are included. New engine and cache calls are shown in their tabs; server operations remain sitewide.'}


@router.get('/engine')
def engine(_: dict = Depends(owner)):
    return engine_list()


def engine_list(user=None):
    data = dev_lab.engine_requests(limit=100, user=user)
    fields = ('id', 'at', 'kind', 'caller', 'depth', 'time_limit', 'multipv', 'duration_ms', 'outcome')
    return {'callers': data['callers'],
            'requests': [{key: row.get(key) for key in fields} for row in data['requests']]}


@router.get('/engine/{request_id}')
def engine_detail(request_id: int, _: dict = Depends(owner)):
    return engine_record(request_id)


def engine_record(request_id, user=None):
    row = dev_lab.engine_request(request_id, user=user)
    if row is None:
        raise HTTPException(404, 'Engine request not found.')
    fields = ('id', 'at', 'kind', 'caller', 'fen', 'depth', 'time_limit', 'multipv', 'duration_ms', 'outcome', 'error', 'candidates')
    return {key: row.get(key) for key in fields}


@router.get('/players/{player_id}/engine')
def player_engine(player_id: str, _: dict = Depends(owner)):
    known_player(player_id)
    return engine_list(player_id)


@router.get('/players/{player_id}/engine/{request_id}')
def player_engine_detail(player_id: str, request_id: int, _: dict = Depends(owner)):
    known_player(player_id)
    return engine_record(request_id, player_id)


@router.get('/caches')
def caches(_: dict = Depends(owner)):
    if not has_table('mentor_measurements'):
        return {'caches': [], 'note': 'No cache measurements recorded yet.'}
    data = dev_lab.caches()
    return {'caches': redact(data['caches']), 'note': data['note'] +
            ' Cache entries have no account ID. Older lookup measurements also lack account attribution.'}


@router.get('/players/{player_id}/caches')
def player_caches(player_id: str, _: dict = Depends(owner)):
    known_player(player_id)
    return dev_lab.player_cache_usage(player_id)


@router.get('/health')
def health(_: dict = Depends(owner)):
    if not has_table('mentor_measurements'):
        return {'operations': [], 'engine_requests': None, 'coverage': {}, 'last_activity': {},
                'notes': ['No operational measurements recorded yet.']}
    data = dev_lab.health()
    return {key: data[key] for key in ('operations', 'engine_requests', 'coverage', 'last_activity', 'instrumented_since', 'notes')}


@router.get('/audit')
def audit(_: dict = Depends(owner)):
    return dev_lab.audit() if has_table('mentor_audit') else []


@router.get('/players/{player_id}/model')
def model(player_id: str, _: dict = Depends(owner)):
    known_player(player_id)
    data = dev_lab.model(player_id)
    return redact({key: data[key] for key in ('skills', 'observations', 'practice_mastery',
                                              'dna_traits', 'methods', 'limitations')})


@router.get('/players/{player_id}/decisions')
def decisions(player_id: str, _: dict = Depends(owner)):
    known_player(player_id)
    data = dev_lab.roots(player_id)
    return {'games': data['games'], 'exercises': data['exercises']}


@router.get('/players/{player_id}/trace/{kind}/{item}')
def decision_trace(player_id: str, kind: str, item: str, _: dict = Depends(owner)):
    known_player(player_id)
    if kind == 'game' and item.isdigit():
        result = dev_lab.trace_game(player_id, int(item))
    elif kind == 'exercise':
        result = dev_lab.trace_exercise(player_id, item)
    else:
        raise HTTPException(404, 'Trace not found.')
    if result is None:
        raise HTTPException(404, 'Trace not found.')
    if kind == 'exercise':
        result['steps'] = [step for step in result['steps']
                           if 'tutor' not in step.get('step', '').lower()
                           and 'chat' not in step.get('step', '').lower()]
    return redact(result)
