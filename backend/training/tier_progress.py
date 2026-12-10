"""Shared, additive achievements. Historical sessions remain untouched."""
import time
import database

TIERS = ('Foundation', 'Applied', 'Transfer')
REQUIRED = {1: 3, 2: 4, 3: 2}


def setup():
    with database.get_connection() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS learning_tier_evidence (attempt_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, skill TEXT NOT NULL, tier INTEGER NOT NULL, independent INTEGER NOT NULL, family TEXT NOT NULL, created REAL NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS learning_achievements (user_id TEXT NOT NULL, skill TEXT NOT NULL, tier INTEGER NOT NULL, completed REAL NOT NULL, PRIMARY KEY(user_id,skill,tier))')


def record(state, independent):
    setup()
    tier = max(1, state['level'] - 1)
    ex = state['exercise']
    with database.get_connection() as conn:
        conn.execute('INSERT OR IGNORE INTO learning_tier_evidence VALUES (?,?,?,?,?,?,?)',
                     (ex['id'], state['user_id'], state['skill'], tier, int(independent), (ex['id'] if tier == 3 else ex['family']), time.time()))
        rows = conn.execute('SELECT DISTINCT family FROM learning_tier_evidence WHERE user_id=? AND skill=? AND tier=? AND independent=1', (state['user_id'], state['skill'], tier)).fetchall()
        if len(rows) >= REQUIRED[tier]:
            conn.execute('INSERT OR IGNORE INTO learning_achievements VALUES (?,?,?,?)', (state['user_id'], state['skill'], tier, time.time()))


def reconcile(state):
    """Restore credited attempts from saved sessions when evidence writes were missed."""
    if state.get('version') != 2:
        return
    setup()
    tier = max(1, state['level'] - 1)
    with database.get_connection() as conn:
        for result in state.get('results', []):
            level = result.get('level', 0)
            if level not in (2, 3, 4) or result.get('outcome') not in ('independent', 'self_corrected') or not result.get('exercise_id'):
                continue
            result_tier = level - 1
            family = result['exercise_id'] if result_tier == 3 else result.get('family') or result['exercise_id']
            conn.execute('INSERT OR IGNORE INTO learning_tier_evidence VALUES (?,?,?,?,?,?,?)',
                         (result['exercise_id'], state['user_id'], state['skill'], result_tier, 1, family, time.time()))
        for result_tier, required in ((1, 3), (2, 4), (3, 2)):
            count = conn.execute('SELECT COUNT(DISTINCT family) FROM learning_tier_evidence WHERE user_id=? AND skill=? AND tier=? AND independent=1',
                                 (state['user_id'], state['skill'], result_tier)).fetchone()[0]
            if count >= required:
                conn.execute('INSERT OR IGNORE INTO learning_achievements VALUES (?,?,?,?)',
                             (state['user_id'], state['skill'], result_tier, time.time()))


def summary(user, skill):
    setup()
    with database.get_connection() as conn:
        earned = {r['tier'] for r in conn.execute('SELECT tier FROM learning_achievements WHERE user_id=? AND skill=?', (user, skill))}
        result = []
        for tier, name in enumerate(TIERS, 1):
            rows = conn.execute('SELECT * FROM learning_tier_evidence WHERE user_id=? AND skill=? AND tier=? ORDER BY created DESC', (user, skill, tier)).fetchall()
            status = 'Not assessed'
            if rows:
                status = 'Refresh recommended' if not rows[0]['independent'] else 'Review due' if time.time()-rows[0]['created'] > 3*86400 else 'Recently practised'
                if rows[0]['independent'] and any(r['independent'] and rows[0]['created']-r['created'] >= 86400 for r in rows[1:]):
                    status = 'Retained' if time.time()-rows[0]['created'] <= 3*86400 else 'Review due'
            solved = len({r['family'] for r in rows if r['independent']})
            result.append(dict(tier=tier, name=name, completed=tier in earned, unlocked=tier==1 or tier-1 in earned or tier in earned, retention=status,
                               solved=min(solved, REQUIRED[tier]), required=REQUIRED[tier], last_practised=rows[0]['created'] if rows else None))
    return result


def review(state, tier, generate, save, quick=False):
    import copy
    import uuid
    if tier not in (1, 2, 3):
        raise ValueError('Choose a valid tier.')
    if not summary(state['user_id'], state['skill'])[tier-1]['completed']:
        raise ValueError('Complete this tier before reviewing it.')
    fresh = copy.deepcopy(state)
    fresh.update(id=str(uuid.uuid4()), level=(2 if quick else 1) if tier==1 else tier+1,
                 results=[], review_mode='quick' if quick else 'full', review_tier=tier)
    fresh['weakness'] = {**state['weakness'], 'key': 'review:'+fresh['id']}
    generate(fresh)
    save(fresh)
    return fresh
