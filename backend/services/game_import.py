"""Learn about a player from their public Chess.com or Lichess games.

Two steps: `link` reads the rating, openings and recent games straight away; a single background worker
then checks the newest games with the engine and saves them like any reviewed game, so Improve and
Profile can use them. The worker looks at one position at a time and waits while anybody is playing.
Only public data is read, no password is needed, and no language model is called.
"""
import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

import chess
import chess.pgn
import io

import database
from services import engine_runtime

log = logging.getLogger(__name__)

SITES = {'chesscom': 'Chess.com', 'lichess': 'Lichess'}
USERNAME = re.compile(r'[A-Za-z0-9_-]{2,30}')
GAMES_TO_CHECK = 10
GAMES_TO_READ = 60          # for opening results
WEAK_OPENING_GAMES = 3      # at least this many games of the weakest opening are checked
BOOK_MOVES = 3              # a gambit gives up a pawn on purpose, so these moves only count when they lose much more
GOOD_ENOUGH = 30            # centipawns behind the best move that still count as a good answer
EARLY_MOVES = 20            # a mistake up to here still belongs to the opening
MIN_PLIES, MAX_PLIES = 16, 200
MAX_BYTES = 25 * 1024 * 1024
LICHESS_OFFSET = 200        # Lichess ratings run roughly this much higher; only a starting guess
QUIET_SECONDS = 3           # how long nobody must have used the engine before the worker continues
RELINK_SECONDS = 30
REFRESH_HOURS = 6           # how often new games are fetched without being asked
NEW_GAMES_PER_REFRESH = 20
SPEEDS = ('rapid', 'blitz', 'classical', 'daily', 'bullet')


class ImportProblem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def setup():
    with database.get_connection() as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS linked_chess_accounts (user_id TEXT PRIMARY KEY, site TEXT NOT NULL, username TEXT NOT NULL, '
                     'rating INTEGER, speed TEXT, openings TEXT NOT NULL, games_read INTEGER NOT NULL, fetched_at REAL NOT NULL)')
        conn.execute('CREATE TABLE IF NOT EXISTS imported_games (user_id TEXT NOT NULL, game_key TEXT NOT NULL, color TEXT NOT NULL, '
                     'moves TEXT NOT NULL, opening TEXT, played_at TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY (user_id, game_key))')


# ── Reading the two sites ─────────────────────────────────────────────────────────────────────

def _get(url, accept='application/json'):
    request = urllib.request.Request(url, headers={'User-Agent': 'chess-coach', 'Accept': accept})
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            raise ImportProblem(404, 'We could not find that player.') from error
        raise ImportProblem(503, 'That chess site is busy. Please try again in a minute.') from error
    except (OSError, ValueError) as error:
        raise ImportProblem(503, 'We could not reach that chess site. Please try again.') from error
    if len(body) > MAX_BYTES:
        raise ImportProblem(503, 'That player has too many games for us to read.')
    return body.decode('utf-8')


def _best_speed(records):
    """(speed, rating) the player uses most; rapid wins once it has a few games, as it shows real strength best."""
    played = {speed: (games, rating) for speed, (games, rating) in records.items() if games and rating}
    if not played:
        return None, None
    speed = 'rapid' if played.get('rapid', (0, 0))[0] >= 10 else max(played, key=lambda s: played[s][0])
    return speed, int(played[speed][1])


def opening_family(name):
    """'Sicilian Defense: Closed' and 'Sicilian-Defense-Closed-Variation' both become 'Sicilian Defense'."""
    name = re.split(r'[:,]', name.replace('-', ' '))[0].strip()
    words = name.split()
    for i, word in enumerate(words):
        if word in ('Game', 'Defense', 'Opening', 'Gambit', 'Attack', 'System'):
            return ' '.join(words[:i + 1])
    return ' '.join(words[:3])


def _stamp(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime('%Y-%m-%d %H:%M:%S')


def read_chesscom(username):
    base = f'https://api.chess.com/pub/player/{username.lower()}'
    stats = json.loads(_get(f'{base}/stats'))
    records = {}
    for speed in ('rapid', 'blitz', 'bullet'):
        entry = stats.get(f'chess_{speed}') or {}
        record = entry.get('record') or {}
        records[speed] = (sum(record.get(k, 0) for k in ('win', 'loss', 'draw')), (entry.get('last') or {}).get('rating'))
    games = []
    for url in reversed(json.loads(_get(f'{base}/games/archives')).get('archives', [])[-4:]):
        # The address comes from the site's answer, so rebuild it from its two numbers.
        month = re.search(r'/games/(\d{4})/(\d{2})$', url)
        if not month:
            continue
        for game in reversed(json.loads(_get(f'{base}/games/{month[1]}/{month[2]}')).get('games', [])):
            if game.get('rules') != 'chess' or not game.get('pgn'):
                continue
            color = 'white' if game['white']['username'].lower() == username.lower() else 'black'
            other = 'black' if color == 'white' else 'white'
            result = 1 if game[color]['result'] == 'win' else 0 if game[other]['result'] == 'win' else .5
            opening = re.search(r'\[ECOUrl "https://www\.chess\.com/openings/([^"]+)"\]', game['pgn'])
            games.append({'key': 'chesscom:' + str(game.get('uuid') or game['url']), 'color': color, 'result': result, 'speed': game.get('time_class'),
                          'opening': opening_family(opening[1]) if opening else None, 'pgn': game['pgn'], 'played_at': _stamp(game['end_time'])})
        if len(games) >= GAMES_TO_READ:
            break
    return records, games[:GAMES_TO_READ]


def read_lichess(username):
    user = json.loads(_get(f'https://lichess.org/api/user/{username}'))
    if user.get('disabled'):
        raise ImportProblem(404, 'We could not find that player.')
    records = {speed: (perf.get('games', 0), perf.get('rating')) for speed, perf in (user.get('perfs') or {}).items() if speed in SPEEDS}
    text = _get(f'https://lichess.org/api/games/user/{username}?max={GAMES_TO_READ}&opening=true&perfType=rapid,blitz,classical,bullet',
                'application/x-ndjson')
    games = []
    for line in text.splitlines():
        if not line.strip():
            continue
        game = json.loads(line)
        if game.get('variant') != 'standard' or not game.get('moves'):
            continue
        white = ((game['players']['white'].get('user') or {}).get('id') or '').lower()
        color = 'white' if white == username.lower() else 'black'
        winner = game.get('winner')
        games.append({'key': 'lichess:' + game['id'], 'color': color, 'result': .5 if not winner else float(winner == color), 'speed': game.get('speed'),
                      'opening': opening_family(game['opening']['name']) if game.get('opening') else None,
                      'moves': game['moves'].split(), 'played_at': _stamp(game['createdAt'] / 1000)})
    return records, games


def opening_results(games):
    """Openings played at least three times with one colour, most played first."""
    groups = defaultdict(list)
    for game in games:
        if game['opening']:
            groups[(game['opening'], game['color'])].append(game['result'])
    rows = [{'name': name, 'color': color, 'games': len(results), 'score': round(100 * sum(results) / len(results))}
            for (name, color), results in groups.items() if len(results) >= 3]
    return sorted(rows, key=lambda row: -row['games'])[:6]


def weakest_opening(openings):
    """The opening to work on, or None. Few games pull a score towards 50%, so 0 of 3 does not beat 1 of 20."""
    losing = [row for row in openings if row['score'] < 50]
    return min(losing, key=lambda row: (row['score'] / 100 * row['games'] + 1) / (row['games'] + 2), default=None)


def _moves(game):
    if 'moves' in game:
        return game['moves']
    parsed = chess.pgn.read_game(io.StringIO(game['pgn']))
    if parsed is None:
        return []
    board, moves = parsed.board(), []
    for move in parsed.mainline_moves():
        moves.append(board.san(move)); board.push(move)
    return moves


def _playable(games, limit):
    """The newest games worth checking, with their moves."""
    slower = [g for g in games if g['speed'] != 'bullet'] or games
    chosen = []
    for game in slower:
        moves = _moves(game)
        if MIN_PLIES <= len(moves) <= MAX_PLIES:
            chosen.append((game, moves))
        if len(chosen) == limit:
            break
    return chosen


# ── Linking ───────────────────────────────────────────────────────────────────────────────────

_reading = threading.BoundedSemaphore(1)   # both sites ask for one request at a time


def link(user, site, username):
    username = username.strip()
    if site not in SITES:
        raise ImportProblem(422, 'Choose Chess.com or Lichess.')
    if not USERNAME.fullmatch(username):
        raise ImportProblem(422, 'That does not look like a username.')
    setup()
    previous = database.query_one('SELECT site, username, fetched_at FROM linked_chess_accounts WHERE user_id=?', (user,))
    if previous and time.time() - previous['fetched_at'] < RELINK_SECONDS:
        raise ImportProblem(429, 'You just did this. Please wait a moment.')
    if not _reading.acquire(blocking=False):
        raise ImportProblem(503, 'Someone else is importing. Please try again shortly.')
    try:
        records, games = (read_chesscom if site == 'chesscom' else read_lichess)(username)
    except (KeyError, TypeError, ValueError) as error:
        log.warning('Unexpected answer from %s: %s', site, type(error).__name__)
        raise ImportProblem(503, 'We could not read those games. Please try again later.') from error
    finally:
        _reading.release()

    speed, rating = _best_speed(records)
    # Bullet mistakes are mostly about the clock, so use slower games when there are any.
    chosen = _playable(games, GAMES_TO_CHECK)
    openings = opening_results(games)
    weak = weakest_opening(openings)
    if weak:
        same = lambda g: g['opening'] == weak['name'] and g['color'] == weak['color']
        missing = WEAK_OPENING_GAMES - sum(same(g) for g, _ in chosen)
        have = {g['key'] for g, _ in chosen}
        # Slower games first, then bullet if there is nothing else.
        for game in sorted((g for g in games if same(g) and g['key'] not in have), key=lambda g: g['speed'] == 'bullet'):
            if missing <= 0:
                break
            moves = _moves(game)
            if MIN_PLIES <= len(moves) <= MAX_PLIES:
                chosen.append((game, moves)); missing -= 1
    with database.get_connection() as conn:
        # Unchecked games from an earlier link are replaced; checked games are kept.
        conn.execute("DELETE FROM imported_games WHERE user_id=? AND status='pending'", (user,))
        conn.executemany("INSERT OR IGNORE INTO imported_games VALUES (?,?,?,?,?,?,'pending')",
                         [(user, g['key'], g['color'], json.dumps(m), g['opening'], g['played_at']) for g, m in chosen])
        conn.execute('INSERT OR REPLACE INTO linked_chess_accounts VALUES (?,?,?,?,?,?,?,?)',
                     (user, site, username, rating, speed, json.dumps(openings), len(games), time.time()))
        conn.commit()
    ensure_worker()
    return status(user)


def refresh(user):
    """Fetch games played since the last visit. Returns how many were added."""
    account = database.query_one('SELECT * FROM linked_chess_accounts WHERE user_id=?', (user,))
    if not account or not _reading.acquire(blocking=False):
        return 0
    try:
        # Written first, so a site that is down is not asked again until the next turn.
        database.update('linked_chess_accounts', {'fetched_at': time.time()}, 'user_id=?', (user,))
        records, games = (read_chesscom if account['site'] == 'chesscom' else read_lichess)(account['username'])
    finally:
        _reading.release()
    speed, rating = _best_speed(records)
    newest = database.query_one('SELECT MAX(played_at) at FROM imported_games WHERE user_id=?', (user,))['at'] or ''
    fresh = _playable([g for g in games if g['played_at'] > newest], NEW_GAMES_PER_REFRESH)
    with database.get_connection() as conn:
        conn.executemany("INSERT OR IGNORE INTO imported_games VALUES (?,?,?,?,?,?,'pending')",
                         [(user, g['key'], g['color'], json.dumps(m), g['opening'], g['played_at']) for g, m in fresh])
        # The player may have changed account while the site was answering.
        conn.execute('UPDATE linked_chess_accounts SET rating=?, speed=?, openings=?, games_read=? WHERE user_id=? AND site=? AND username=?',
                     (rating, speed, json.dumps(opening_results(games)), len(games), user, account['site'], account['username']))
        conn.commit()
    if fresh:
        ensure_worker()
    return len(fresh)


def refresh_due():
    """Refresh every linked account that was last read long enough ago, one at a time."""
    rows = database.query_all('SELECT user_id FROM linked_chess_accounts WHERE fetched_at < ? ORDER BY fetched_at', (time.time() - REFRESH_HOURS * 3600,))
    for row in rows:
        try:
            refresh(row['user_id'])
        except (ImportProblem, KeyError, TypeError, ValueError) as error:
            log.warning('Could not refresh one linked account: %s', type(error).__name__)
        time.sleep(2)


def _refresh_forever():
    while True:
        time.sleep(300)
        try:
            refresh_due()
        except Exception:
            log.exception('Automatic game update failed')


def status(user):
    setup()
    account = database.query_one('SELECT * FROM linked_chess_accounts WHERE user_id=?', (user,))
    if not account:
        return {'linked': None}
    counts = {row['status']: row['n'] for row in
              database.query_all('SELECT status, COUNT(*) n FROM imported_games WHERE user_id=? GROUP BY status', (user,))}
    if counts.get('pending'):
        ensure_worker()
    return {'linked': {'site': account['site'], 'site_name': SITES[account['site']], 'username': account['username'],
                       'rating': account['rating'], 'speed': account['speed']},
            'games': {'read': account['games_read'], 'checked': counts.get('done', 0), 'waiting': counts.get('pending', 0)},
            'openings': json.loads(account['openings']), 'work_on': work_on(user, json.loads(account['openings']))}


def work_on(user, openings):
    """The weakest opening with the player's first big early mistake in each checked game of it."""
    from analysis.game_review import review_hash
    from coaching.plain_language import move_cost
    weak = weakest_opening(openings)
    if not weak:
        return None
    rows = database.query_all('SELECT moves, status, played_at FROM imported_games WHERE user_id=? AND opening=? AND color=? ORDER BY played_at DESC',
                              (user, weak['name'], weak['color']))
    positions = {}
    for row in [r for r in rows if r['status'] == 'done'][:5]:
        game = database.query_one('SELECT review_response FROM game_history WHERE game_hash=? AND user_id=?',
                                  (review_hash(user, weak['color'], json.loads(row['moves'])), user))
        for move in json.loads((game or {})['review_response'] or '{}').get('moves_analysis', []) if game else []:
            if move['move_number'] > EARLY_MOVES:
                break
            if move['move_number'] <= BOOK_MOVES and move['centipawn_loss'] < 200:
                continue
            if move['player_color'] == weak['color'] and move['classification'] in ('mistake', 'blunder') and move['best_move'] not in ('', None, move['player_move']):
                positions.setdefault(move['fen_before'], {'fen': move['fen_before'], 'move_number': move['move_number'], 'played': move['player_move'],
                                                          'best': move['best_move'], 'cost': move_cost(move), 'loss': move['centipawn_loss'], 'played_at': row['played_at']})
                break
    return {**weak, 'checked': sum(r['status'] == 'done' for r in rows), 'waiting': sum(r['status'] == 'pending' for r in rows),
            'positions': list(positions.values())}


def check_move(user, fen, uci):
    """Grade a try in one of the player's own work-on positions: best, good, better (than the game move) or wrong."""
    from analysis.evaluation import PositionEvaluation
    from coaching.plain_language import MATE_ZONE
    from services.engine_cache import get_or_analyze_position
    setup()
    account = database.query_one('SELECT openings FROM linked_chess_accounts WHERE user_id=?', (user,))
    work = work_on(user, json.loads(account['openings'])) if account else None
    position = next((p for p in (work or {}).get('positions', []) if p['fen'] == fen), None)
    if not position:
        raise ImportProblem(404, 'That position is no longer here. Please refresh the page.')
    board = chess.Board(fen)
    try:
        move = board.parse_uci(uci)
    except ValueError as error:
        raise ImportProblem(422, 'That move is not allowed here.') from error
    san = board.san(move)
    if san == position['best']:
        return {'verdict': 'best'}
    if san == position['played']:
        return {'verdict': 'wrong'}

    def points(data):
        return PositionEvaluation(data['evaluation']['type'], data['evaluation']['value']).as_pseudo_cp()
    before = get_or_analyze_position(fen)   # normally stored since the game was checked
    listed = next((c for c in before.get('candidate_moves', []) if c['move_uci'] == uci), None)
    board.push(move)
    if board.is_checkmate():
        return {'verdict': 'good'}
    # The first search already scored its top moves; only other moves need a new one.
    after = points(listed) if listed else 0 if board.is_game_over() else -points(get_or_analyze_position(board.fen()))
    best = points(before)
    loss = max(0, best - after)
    if loss <= GOOD_ENOUGH or (best > MATE_ZONE and after > MATE_ZONE):
        return {'verdict': 'good'}
    return {'verdict': 'better' if loss <= position['loss'] - GOOD_ENOUGH else 'wrong'}


def starting_rating(user):
    """The linked rating on Aura's scale, or None."""
    setup()
    row = database.query_one('SELECT site, rating FROM linked_chess_accounts WHERE user_id=?', (user,))
    if not row or not row['rating']:
        return None
    return row['rating'] - (LICHESS_OFFSET if row['site'] == 'lichess' else 0)


# ── Checking the games ────────────────────────────────────────────────────────────────────────

_worker = None
_refresher = None
_worker_lock = threading.Lock()


def ensure_worker():
    global _worker
    with _worker_lock:
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name='game-import', daemon=True)
            _worker.start()


def resume():
    """Continue unfinished imports after a restart, and keep linked accounts up to date."""
    global _refresher
    setup()
    if _refresher is None:
        _refresher = threading.Thread(target=_refresh_forever, name='game-refresh', daemon=True)
        _refresher.start()
    if database.query_one("SELECT 1 FROM imported_games WHERE status='pending' LIMIT 1"):
        ensure_worker()


def _work():
    problems = 0
    while problems < 5:
        try:
            if not check_next():
                return
            problems = 0
        except engine_runtime.EngineUnavailable:
            problems += 1
            time.sleep(2 * problems)
        except Exception:
            log.exception('Game import stopped')
            return
    log.warning('Game import paused: the engine is unavailable')


def _wait_for_quiet():
    while engine_runtime.seconds_since_live_use() < QUIET_SECONDS:
        time.sleep(.5)


def check_next():
    """Check the oldest waiting game, so the newest one counts most. False when nothing is waiting."""
    from analysis.game_review import analyze_game_moves, second_look_seconds, suspicious_moves
    from services.engine_cache import get_or_analyze_position, second_look
    row = database.query_one("SELECT * FROM imported_games WHERE status='pending' ORDER BY played_at LIMIT 1")
    if not row:
        return False
    result = 'done'
    try:
        moves = json.loads(row['moves'])
        board = chess.Board()
        for san in [None, *moves]:
            if san:
                board.push_san(san)
            _wait_for_quiet()
            # Stored in the shared position cache, so a restart carries on where it stopped.
            get_or_analyze_position(board.fen())
        seconds = second_look_seconds(starting_rating(row['user_id']))
        for move in suspicious_moves(analyze_game_moves(moves), row['color']):
            _wait_for_quiet()
            second_look(move['fen_before'], move['player_move_uci'], seconds)
        _save(row, moves, seconds)
    except engine_runtime.EngineUnavailable:
        raise
    except Exception:
        log.exception('Skipping one imported game')
        result = 'failed'
    database.update('imported_games', {'status': result}, 'user_id=? AND game_key=?', (row['user_id'], row['game_key']))
    return True


def _save(row, moves, seconds):
    from analysis.game_review import analyze_game_moves, compute_game_metrics, review_hash
    from analysis.turning_points import detect_turning_points
    from coaching.gemini_coach import build_stockfish_fallback_explanation, build_stockfish_fallback_game_review
    from services.player_profile import update_player_profile_from_game
    user, color = row['user_id'], row['color']
    game_hash = review_hash(user, color, moves)
    if database.query_one('SELECT 1 FROM game_history WHERE game_hash=?', (game_hash,)):
        return
    analysis = analyze_game_moves(moves, player_color=color, seconds=seconds)
    metrics = compute_game_metrics(analysis, player_color=color)
    review = {'player_color': color, **build_stockfish_fallback_game_review(analysis, metrics),
              'overall_accuracy': metrics['overall_accuracy'], 'average_centipawn_loss': metrics['average_centipawn_loss'],
              'best_move': metrics['best_move'], 'worst_move': metrics['worst_move'], 'moves_analysis': analysis,
              'turning_points': detect_turning_points(analysis, explain=build_stockfish_fallback_explanation),
              'already_processed': False, 'imported_from': row['game_key'].split(':')[0]}
    database.insert('game_history', {'user_id': user, 'game_hash': game_hash, 'pgn': ' '.join(moves),
        'accuracy': metrics['overall_accuracy'], 'average_acpl': metrics['average_centipawn_loss'], 'move_count': len(moves),
        'played_at': row['played_at'], 'review_response': json.dumps(review)}, overwrite=False)
    # Aura's own strength rating is left alone: it is earned against Aura.
    update_player_profile_from_game(user, analysis, metrics, player_color=color)
