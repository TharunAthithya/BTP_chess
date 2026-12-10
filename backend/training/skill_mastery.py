"""Opportunity evidence shared by Learn and Improve. No game-count graduation."""
import math
import time
import database
import json
import statistics

WEIGHTS = {'recognition': .25, 'execution': .30, 'planning': .20,
           'conversion': .15, 'independence': .10}
TARGETS = {'fork': .85, 'pin': .82, 'mate': .88, 'safety': .85, 'development': .80}


def setup():
    with database.get_connection() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS skill_practice_evidence (id TEXT PRIMARY KEY, user_id TEXT NOT NULL, skill TEXT NOT NULL, level INTEGER NOT NULL, payload TEXT NOT NULL, created REAL NOT NULL)')


def record(user, skill, level, exercise, dimensions, independent, family, seconds=None):
    setup()
    valid = {k: max(0., min(1., float(v))) for k, v in dimensions.items() if k in WEIGHTS and v is not None}
    if not valid:
        return
    score = sum(WEIGHTS[k]*v for k, v in valid.items()) / sum(WEIGHTS[k] for k in valid)
    payload = {'score': score, 'dimensions': valid, 'independent': independent,
               'family': family, 'seconds': seconds}
    with database.get_connection() as conn:
        conn.execute('INSERT OR IGNORE INTO skill_practice_evidence VALUES (?,?,?,?,?,?)',
                     (exercise, user, skill, level, json.dumps(payload), time.time()))


def estimate(user, skill, level):
    setup()
    rows = database.query_all('SELECT payload, created FROM skill_practice_evidence WHERE user_id=? AND skill=? AND level=? ORDER BY created DESC LIMIT 80', (user, skill, level))
    data = [dict(json.loads(r['payload']), created=r['created']) for r in rows]
    # Deduplicate correlated examples by structural family per day. Keep newest.
    seen, observations = set(), []
    for r in data:
        key = (r['family'], int(r['created']//86400))
        if key not in seen:
            observations.append(r)
            seen.add(key)
    n = len(observations)
    successes = sum(r['independent'] for r in observations)
    p = successes/n if n else 0
    z = 1.28  # One-sided 90% Wilson lower confidence bound.
    lower = ((p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)) if n else 0
    target = TARGETS.get(skill, .85)
    recent = data[:6]
    recent_rate = sum(r['independent'] for r in recent)/len(recent) if recent else 0
    ready = lower >= target-.10 and recent_rate >= target and len({r['family'] for r in observations}) >= 3
    retention = any(r['independent'] and data[0]['created']-r['created'] >= 86400 for r in data) if data else False
    timed=[r['seconds'] for r in observations if r['independent'] and r.get('seconds') is not None and 1<=r['seconds']<=600]
    fluency=None
    if len(timed)>=6:
        baseline=statistics.median(timed[3:])
        recent_time=statistics.median(timed[:3])
        fluency=round(min(1.5,baseline/max(1,recent_time)),2)
        ready=ready and fluency>=.65
    return {'estimate': round(100*(successes+2)/(n+4)) if n else None,
            'lower_bound': round(lower*100), 'target': round(target*100),
            'confidence': 'strong' if n >= 16 else 'building' if n >= 6 else 'limited',
            'opportunities': n, 'ready': ready, 'retention_checked': retention,
            'review_due': bool(data and time.time()-data[0]['created'] > 3*86400),
            'recent_rate': recent_rate,
            'fluency':fluency,
            'performance': round(100*sum(r['score'] for r in recent)/len(recent)) if recent else None}


def structural_family(board):
    """Piece composition, king region and pawn structure, not exact FEN."""
    import chess
    side = board.turn
    geometry = sorted((p.piece_type, chess.square_file(s)//2, (chess.square_rank(s) if side else 7-chess.square_rank(s))//2)
                      for s,p in board.piece_map().items() if p.color==side and p.piece_type in [chess.KNIGHT,chess.ROOK,chess.BISHOP])
    return ':'.join([str(len(board.pieces(t, side)))+'-'+str(len(board.pieces(t, not side))) for t in range(1,6)]) + ':' + str(chess.square_file(board.king(not side))//2) + ':' + str(len({chess.square_file(s) for s in board.pieces(chess.PAWN, side)})) + ':' + str(geometry)
