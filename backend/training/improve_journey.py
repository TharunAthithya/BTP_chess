"""The Improve journey for one weakness: Understand -> Practise -> Prove, derived from real evidence.

Nothing here is stored separately; every status is recomputed from three sources so it can never drift:
  * Learn progress for the matching skill (lesson passed, Foundation tier earned),
  * practice evidence (`learning_tier_evidence`, one row per finished practice board),
  * the player's analysed games (`game_history.review_response`).

Lifecycle:  detected -> training -> watching -> fixed
                ^                      |          |
                +------- relapsed <----+----------+   (two costly misses in real games after practice)
"""
import hashlib
import json
import math
from datetime import datetime, timezone

import chess
import database

PRACTICE_TARGET = 3   # fresh boards solved without move help, counted since detection or the last relapse
# "Fixed" must not be luck: later games have to beat the player's own success rate from before practice.
MIN_CHANCES = 4       # games in which the opportunity appeared after practice
GOOD_RATE = .8        # share of those chances taken
MAX_LUCK = .1         # chance that an unchanged player would do as well
MISSES_TO_REOPEN = 2  # one slip is normal; two bring the lesson back
RECENT_CHANCES = 5    # after it is fixed, only the latest chances can reopen it
COSTLY = ('mistake', 'blunder')
MIN_MISSED_GAMES = 2  # one slip is not a weakness
MIN_MISSED_SHARE = .25

# Every Improve family is trained through a Learn skill so progress is shared between the two pages.
LEARN_SKILL = {'fork': 'fork', 'fork_defense': 'safety', 'pin': 'pin', 'mate': 'mate', 'safety': 'safety',
               'development': 'development', 'endgame': 'endgame', 'kingpawn': 'kingpawn', 'tactics': 'tactics', 'conversion': 'conversion'}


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
    `taken`  = the player found that move, or used the skill in another way that was not costly.
    A game counts as missed if any opportunity in it was missed.
    """
    rows = database.query_all('SELECT id, played_at, review_response FROM game_history WHERE user_id=? AND review_response IS NOT NULL '
                              'ORDER BY played_at DESC, id DESC LIMIT ?', (user, limit))
    events = []
    for row in reversed(rows):
        found = _in_game(row['review_response'] or '{}', kind)
        if found:
            events.append({'type': 'game', 'game_id': row['id'], 'played_at': row['played_at'], 'at': epoch(row['played_at']) or 0.0, **found})
    return events


_seen_games = {}   # a saved review never changes, and every skill is looked up in it on each page view


def _in_game(response, kind):
    """The skill's result in one saved review, or None if it never came up."""
    key = (hashlib.sha256(response.encode()).digest(), kind)
    if key not in _seen_games:
        if len(_seen_games) > 20000:
            _seen_games.clear()
        _seen_games[key] = _read_game(response, kind)
    return dict(_seen_games[key]) if _seen_games[key] else None


def _read_game(response, kind):
    from training.improve_service import theme_matches
    try:
        review = json.loads(response)
    except ValueError:
        return None
    color = review.get('player_color')
    if color not in ('white', 'black', 'w', 'b'):
        return None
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
        costly = entry.get('classification') in COSTLY
        if played == best or (theme_matches(board, played, kind) and not costly):
            taken = taken or detail
        elif costly:
            missed = missed or detail
    return {'result': 'missed' if missed else 'taken', **(missed or taken)} if missed or taken else None


def repeated_misses(user):
    """Skills the player keeps missing in real games: (kind, games where it came up, games where it was missed)."""
    from training.improve_service import theme_matches
    found = []
    for kind, skill in LEARN_SKILL.items():
        if kind == 'fork_defense':   # part of piece safety
            continue
        events = game_events(user, kind)
        if kind == 'tactics':
            # Nearly every tactic is a check or a capture; leave out misses that a more exact skill explains.
            exact = [k for k in LEARN_SKILL if k not in ('tactics', 'fork_defense', 'development')]
            def general(e):
                board = chess.Board(e['fen'])
                move = _parse(board, e['best'])
                return not any(theme_matches(board, move, k) for k in exact)
            events = [e for e in events if e['result'] == 'taken' or general(e)]
        practised = min((p['at'] for p in practice_events(user, skill)), default=None)
        # Judged on the games before practice too, so later good games move a skill to "fixed" and do not hide it.
        for games in (events, [e for e in events if practised is not None and e['at'] < practised]):
            misses = [e for e in games if e['result'] == 'missed']
            if len(misses) >= MIN_MISSED_GAMES and len(misses) >= MIN_MISSED_SHARE * len(games):
                found.append((kind, games, misses))
                break
    return found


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


def luck(taken, missed, before):
    """Chance that a player who has not improved would still do this well."""
    n = taken + missed
    return sum(math.comb(n, k) * before ** k * (1 - before) ** (n - k) for k in range(taken, n + 1))


def usual_rate(taken, missed):
    """Success before practice. Few games say little, so the guess stays between 50% and 75%."""
    return min(.75, max(.5, (taken + 1) / (taken + missed + 2)))


def proven(taken, missed, before):
    n = taken + missed
    return n >= MIN_CHANCES and taken / n >= GOOD_RATE and luck(taken, missed, before) <= MAX_LUCK


def chances_needed(taken, missed, before):
    """How many successes the player needs in total if every coming chance is taken."""
    more = 0
    while not proven(taken + more, missed, before):
        more += 1
    return taken + more


def walk(events, anchor):
    """Replay evidence in time order. Practice from before the weakness was detected does not count.

    Games before the first finished practice are the player's own baseline; later ones must beat it."""
    status, solved, assisted, taken, missed, relapses = 'detected', 0, 0, 0, 0, 0
    since, watching_since, fixed_at, first_watch = anchor, None, None, None
    before, after = [0, 0], [0, 0]   # taken, missed
    latest = []                      # results since it was fixed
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
                    status, watching_since, taken, missed = 'watching', event['at'], 0, 0
                    first_watch = first_watch or event['at']
            else:
                assisted += 1
            continue
        hit = event['result'] == 'taken'
        (after if first_watch else before)[0 if hit else 1] += 1
        came_back = False
        if status == 'watching':
            taken, missed = taken + hit, missed + (not hit)
            if proven(taken, missed, usual_rate(*before)):
                status, fixed_at, latest = 'fixed', event['at'], []
            came_back = missed >= MISSES_TO_REOPEN
        elif status == 'fixed':
            latest = (latest + [hit])[-RECENT_CHANCES:]
            came_back = latest.count(False) >= MISSES_TO_REOPEN
        if came_back:
            status, relapses = 'relapsed', relapses + 1
            solved = assisted = taken = missed = 0
            since, watching_since, fixed_at = event['at'], None, None
    return {'status': status, 'solved': solved, 'assisted': assisted, 'taken': taken, 'missed': missed, 'relapses': relapses,
            'needed': chances_needed(taken, missed, usual_rate(*before)), 'before': before, 'after': after, 'first_watch': first_watch,
            'since': since, 'watching_since': watching_since, 'fixed_at': fixed_at}


def progress(before, after):
    """Before and after practice, in chances taken, with a careful verdict."""
    n = sum(after)
    if not sum(before) or n < MIN_CHANCES:
        verdict = 'early'
    elif proven(*after, usual_rate(*before)):
        verdict = 'better'
    elif after[0] / n < before[0] / sum(before):
        verdict = 'worse'
    else:
        verdict = 'unclear'
    row = lambda pair: {'taken': pair[0], 'chances': sum(pair)}
    return {'before': row(before), 'after': row(after), 'verdict': verdict}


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
        'prove': {'taken': state['taken'], 'missed': state['missed'], 'required': state['needed'], 'watching_since': state['watching_since'],
                  'games_checked': checked, 'opportunities_seen': len(after_watch), 'fixed_at': state['fixed_at']},
        'progress': progress(state['before'], state['after']) | {'practised_at': state['first_watch']},
        'relapses': state['relapses'], 'games_with_pattern': len(games), 'games_missed': len(misses),
        'learn_tiers': [{k: t[k] for k in ('tier', 'name', 'completed')} for t in tiers],
        'recent_games': recent,
    }
