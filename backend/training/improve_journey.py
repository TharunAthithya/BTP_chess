"""The Improve journey for one weakness: Understand -> Practise -> Prove, derived from real evidence.

Nothing here is stored separately; every status is recomputed from three sources so it can never drift:
  * Learn progress for the matching skill (lesson passed, Foundation tier earned),
  * practice evidence (`learning_tier_evidence`, one row per finished practice board),
  * the player's analysed games (`game_history.review_response`).

Lifecycle:  detected -> training -> watching -> fixed
                ^                      |          |
                +------- relapsed <----+----------+   (a costly miss in a real game after practice)
"""
import json
from datetime import datetime, timezone

import chess
import database

PRACTICE_TARGET = 3   # fresh boards solved without move help, counted since detection or the last relapse
PROVE_TARGET = 2      # real games in which the opportunity appeared and the player took it
COSTLY = ('mistake', 'blunder')

# Every Improve family is trained through a Learn skill so progress is shared between the two pages.
LEARN_SKILL = {'fork': 'fork', 'fork_defense': 'safety', 'pin': 'pin', 'mate': 'mate', 'safety': 'safety',
               'development': 'development', 'endgame': 'endgame', 'tactics': 'tactics', 'conversion': 'conversion'}


def epoch(value):
    """SQLite CURRENT_TIMESTAMP strings are UTC without a zone; ISO strings may carry one."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        parsed = datetime.fromisoformat(str(value).replace(' ', 'T'))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _parse(board, san):
    try:
        return board.parse_san(san)
    except (ValueError, TypeError):
        return None


def game_events(user, kind, limit=80):
    """One event per analysed game in which the skill's opportunity appeared for the player.

    `missed` = the best move used the skill, the player chose something else and it was costly.
    `taken`  = the player's own move used the skill (or was the engine's skill move).
    A game counts as missed if any opportunity in it was missed.
    """
    from training.improve_service import theme_matches
    rows = database.query_all('SELECT id, played_at, review_response FROM game_history WHERE user_id=? AND review_response IS NOT NULL '
                              'ORDER BY played_at DESC, id DESC LIMIT ?', (user, limit))
    events = []
    for row in reversed(rows):
        try:
            review = json.loads(row['review_response'] or '{}')
        except ValueError:
            continue
        color = review.get('player_color')
        if color not in ('white', 'black', 'w', 'b'):
            continue
        side = 'white' if color in ('white', 'w') else 'black'
        taken = missed = None
        for entry in review.get('moves_analysis', []):
            if entry.get('player_color', side) != side or not entry.get('fen_before'):
                continue
            try:
                board = chess.Board(entry['fen_before'])
            except ValueError:
                continue
            best, played = _parse(board, entry.get('best_move')), _parse(board, entry.get('player_move'))
            if best is None or played is None or not theme_matches(board, best, kind):
                continue
            detail = {'move_number': entry.get('move_number'), 'fen': board.fen(), 'played': entry.get('player_move'),
                      'best': entry.get('best_move'), 'classification': entry.get('classification')}
            if played == best or theme_matches(board, played, kind):
                taken = taken or detail
            elif entry.get('classification') in COSTLY:
                missed = missed or detail
        if missed or taken:
            events.append({'type': 'game', 'result': 'missed' if missed else 'taken', 'game_id': row['id'],
                           'played_at': row['played_at'], 'at': epoch(row['played_at']) or 0.0, **(missed or taken)})
    return events


def practice_events(user, skill):
    rows = database.query_all('SELECT created, independent, tier FROM learning_tier_evidence WHERE user_id=? AND skill=? ORDER BY created',
                              (user, skill)) if _table('learning_tier_evidence') else []
    return [{'type': 'practice', 'at': float(r['created']), 'independent': bool(r['independent']), 'tier': r['tier']} for r in rows]


def _table(name):
    return bool(database.query_one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)))


def understanding(user, skill):
    """'learned' = Learn's Foundation tier earned (Understand is skipped); 'lesson' = guided lesson passed."""
    from training import tier_progress
    tiers = tier_progress.summary(user, skill)
    if tiers[0]['completed']:
        return 'learned', tiers
    row = database.query_one('SELECT state FROM improve_sessions WHERE user_id=? AND weakness_key=? ORDER BY updated_at DESC LIMIT 1',
                             (user, 'curriculum:2:' + skill)) if _table('improve_sessions') else None
    if row:
        state = json.loads(row['state'])
        if state.get('level', 1) > 1 or state.get('exercise', {}).get('lesson_passed'):
            return 'lesson', tiers
    return None, tiers


def walk(events, anchor):
    """Replay evidence in time order. Practice from before the weakness was detected does not count."""
    status, solved, assisted, taken, relapses = 'detected', 0, 0, 0, 0
    since, watching_since, fixed_at = anchor, None, None
    for event in sorted(events, key=lambda e: (e['at'], 0 if e['type'] == 'game' else 1)):
        if event['type'] == 'practice':
            if event['at'] < anchor:
                continue
            if status in ('detected', 'relapsed'):
                status = 'training'
            if status != 'training':
                continue
            if event['independent']:
                solved += 1
                if solved >= PRACTICE_TARGET:
                    status, watching_since, taken = 'watching', event['at'], 0
            else:
                assisted += 1
        elif event['result'] == 'missed':
            if status in ('watching', 'fixed'):
                status, relapses = 'relapsed', relapses + 1
                solved = assisted = taken = 0
                since, watching_since, fixed_at = event['at'], None, None
        elif status == 'watching':
            taken += 1
            if taken >= PROVE_TARGET:
                status, fixed_at = 'fixed', event['at']
    return {'status': status, 'solved': solved, 'assisted': assisted, 'taken': taken, 'relapses': relapses,
            'since': since, 'watching_since': watching_since, 'fixed_at': fixed_at}


def journey(user, weakness):
    """Full journey for an Improve weakness item (needs `name`; uses `created_at` when known)."""
    from training.improve_service import family
    kind = family(weakness.get('name', ''))
    skill = LEARN_SKILL.get(kind)
    if not skill:
        return None
    games = game_events(user, kind)
    practice = practice_events(user, skill)
    misses = [e for e in games if e['result'] == 'missed']
    known = [t for t in (epoch(weakness.get('created_at')), misses[0]['at'] if misses else None) if t is not None]
    anchor = min(known) if known else 0.0
    state = walk(games + practice, anchor)
    understand, tiers = understanding(user, skill)
    status = state['status']
    phase = ('fixed' if status == 'fixed' else 'prove' if status == 'watching'
             else 'understand' if understand is None else 'practise')
    after_watch = [e for e in games if state['watching_since'] and e['at'] >= state['watching_since']]
    checked = 0
    if state['watching_since']:
        row = database.query_one('SELECT COUNT(*) AS n FROM game_history WHERE user_id=? AND review_response IS NOT NULL AND played_at>=?',
                                 (user, datetime.fromtimestamp(state['watching_since'], timezone.utc).strftime('%Y-%m-%d %H:%M:%S')))
        checked = row['n'] if row else 0
    recent = [{k: v for k, v in e.items() if k != 'at'} for e in games[-6:]][::-1]
    return {
        'skill': skill, 'family': kind, 'status': status, 'phase': phase,
        'understand': {'done': understand is not None, 'skipped': understand == 'learned', 'source': understand},
        'practise': {'solved': min(state['solved'], PRACTICE_TARGET), 'required': PRACTICE_TARGET, 'assisted': state['assisted'],
                     'since': state['since'] or None},
        'prove': {'taken': min(state['taken'], PROVE_TARGET), 'required': PROVE_TARGET, 'watching_since': state['watching_since'],
                  'games_checked': checked, 'opportunities_seen': len(after_watch), 'fixed_at': state['fixed_at']},
        'relapses': state['relapses'], 'games_with_pattern': len(games), 'games_missed': len(misses),
        'learn_tiers': [{k: t[k] for k in ('tier', 'name', 'completed')} for t in tiers],
        'recent_games': recent,
    }
