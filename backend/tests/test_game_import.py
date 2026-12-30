"""Chess.com and Lichess import, with recorded answers: these tests never use the network."""
import json

import pytest

import database
from analysis.evaluation import PositionEvaluation
from services import engine_runtime, game_import
from services.adaptive_strength import get_strength_profile

MOVES = 'e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Nxd5 Nxf7 Kxf7 Qf3+ Ke6 Nc3 Nb4 a3 Nxc2+'
PGN = ('[Event "Live"]\n[ECOUrl "https://www.chess.com/openings/Italian-Game-Two-Knights-Defense"]\n[Result "1-0"]\n\n'
       '1. e4 {[%clk 0:09:59]} 1... e5 2. Nf3 Nc6 3. Bc4 Nf6 4. Ng5 d5 5. exd5 Nxd5 6. Nxf7 Kxf7 7. Qf3+ Ke6 8. Nc3 Nb4 9. a3 Nxc2+ 1-0')


def chesscom_game(n, **more):
    return {'rules': 'chess', 'pgn': PGN, 'uuid': f'g{n}', 'url': f'u{n}', 'end_time': 1798000000 + n, 'time_class': 'rapid',
            'white': {'username': 'Sam', 'result': 'win'}, 'black': {'username': 'other', 'result': 'resigned'}, **more}


def lichess_game(n, winner='black', **more):
    return {'id': f'l{n}', 'variant': 'standard', 'speed': 'rapid', 'createdAt': 1798000000000 + n, 'winner': winner, 'moves': MOVES,
            'players': {'white': {'user': {'id': 'sam', 'name': 'Sam'}}, 'black': {}},
            'opening': {'name': 'Italian Game: Two Knights Defense'}, **more}


@pytest.fixture()
def sites(monkeypatch, isolated_db):
    """Serve recorded answers and keep the background worker off."""
    answers = {
        'https://api.chess.com/pub/player/sam/stats': json.dumps({
            'chess_rapid': {'last': {'rating': 1340}, 'record': {'win': 20, 'loss': 10, 'draw': 1}},
            'chess_bullet': {'last': {'rating': 900}, 'record': {'win': 200, 'loss': 100, 'draw': 0}}}),
        'https://api.chess.com/pub/player/sam/games/archives': json.dumps({'archives': ['https://api.chess.com/pub/player/sam/games/2026/12']}),
        'https://api.chess.com/pub/player/sam/games/2026/12': json.dumps({'games': [
            chesscom_game(1), chesscom_game(2), chesscom_game(3), chesscom_game(4, rules='chess960'), chesscom_game(5, time_class='bullet')]}),
        'https://lichess.org/api/user/Sam': json.dumps({'perfs': {'rapid': {'games': 50, 'rating': 1500}, 'puzzle': {'games': 9000, 'rating': 2400}}}),
    }

    def get(url, accept='application/json'):
        if url.startswith('https://lichess.org/api/games/user/Sam?'):
            return '\n'.join(json.dumps(g) for g in [lichess_game(1), lichess_game(2, 'white'), lichess_game(3, None), lichess_game(4, variant='atomic')])
        if url not in answers:
            raise game_import.ImportProblem(404, 'We could not find that player.')
        return answers[url]
    monkeypatch.setattr(game_import, '_get', get)
    monkeypatch.setattr(game_import, 'ensure_worker', lambda: None)
    return answers


def waiting(user):
    return database.query_all("SELECT * FROM imported_games WHERE user_id=? AND status='pending'", (user,))


def test_chesscom_rating_openings_and_games(sites):
    result = game_import.link('u1', 'chesscom', ' Sam ')
    assert result['linked'] == {'site': 'chesscom', 'site_name': 'Chess.com', 'username': 'Sam', 'rating': 1340, 'speed': 'rapid'}
    assert result['openings'] == [{'name': 'Italian Game', 'color': 'white', 'games': 4, 'score': 100}]
    rows = waiting('u1')
    assert {r['game_key'] for r in rows} == {'chesscom:g1', 'chesscom:g2', 'chesscom:g3'}   # no variants, no bullet
    assert ' '.join(json.loads(rows[0]['moves'])) == MOVES


def test_lichess_results_and_lower_starting_rating(sites):
    result = game_import.link('u1', 'lichess', 'Sam')
    assert result['linked']['rating'] == 1500
    assert result['openings'][0] | {'name': 0} == {'name': 0, 'color': 'white', 'games': 3, 'score': 50}
    assert len(waiting('u1')) == 3
    assert get_strength_profile('u1')['bot_target_rating'] == 1300


def test_linked_rating_does_not_replace_strength_earned_here(sites):
    get_strength_profile('u1')
    database.update('player_strength_profiles', {'games_analyzed': 4, 'bot_target_rating': 1000}, 'user_id=?', ('u1',))
    game_import.link('u1', 'chesscom', 'sam')
    assert get_strength_profile('u1')['bot_target_rating'] == 1000


@pytest.mark.parametrize('site,name,status', [('chesscom', 'nobody', 404), ('other', 'sam', 422), ('chesscom', '../stats', 422), ('lichess', 'a b', 422)])
def test_bad_requests_are_refused_and_nothing_is_saved(sites, site, name, status):
    with pytest.raises(game_import.ImportProblem) as problem:
        game_import.link('u1', site, name)
    assert problem.value.status == status and game_import.status('u1') == {'linked': None}


def test_checked_games_reach_the_plan_once_and_keep_their_date(sites, monkeypatch):
    engine_runtime_quiet(monkeypatch)
    game_import.link('u1', 'chesscom', 'sam')
    asked = fake_engine(monkeypatch)
    assert game_import.check_next()
    saved = database.query_all('SELECT * FROM game_history WHERE user_id=?', ('u1',))
    assert len(saved) == 1 and saved[0]['played_at'] == game_import._stamp(1798000001)
    review = json.loads(saved[0]['review_response'])
    assert review['player_color'] == 'white' and review['imported_from'] == 'chesscom' and len(review['moves_analysis']) == 18
    assert asked
    while game_import.check_next():
        pass
    # The three recorded games have the same moves, so only one is kept.
    assert database.query_one('SELECT COUNT(*) n FROM game_history')['n'] == 1
    assert game_import.status('u1')['games'] == {'read': 4, 'checked': 3, 'waiting': 0}
    assert get_strength_profile('u1')['games_analyzed'] == 0


def test_a_broken_game_is_skipped_and_an_engine_outage_is_retried(sites, monkeypatch):
    engine_runtime_quiet(monkeypatch)
    game_import.link('u1', 'chesscom', 'sam')
    database.update('imported_games', {'moves': '["e4", "Ke4"]'}, 'game_key=?', ('chesscom:g1',))
    fake_engine(monkeypatch)
    assert game_import.check_next() and len(waiting('u1')) == 2

    def busy(*args, **kwargs):
        raise engine_runtime.EngineBusy('busy')
    monkeypatch.setattr('services.engine_cache.get_or_analyze_position', busy)
    with pytest.raises(engine_runtime.EngineBusy):
        game_import.check_next()
    assert len(waiting('u1')) == 2


def test_background_work_waits_for_players():
    engine_runtime.live_use(True)
    try:
        assert engine_runtime.seconds_since_live_use() == 0
    finally:
        engine_runtime.live_use(False)
    assert 0 <= engine_runtime.seconds_since_live_use() < game_import.QUIET_SECONDS


def test_api_needs_an_account_and_keeps_players_apart(sites, signed_in):
    from fastapi.testclient import TestClient
    from api import main
    assert TestClient(main.app).get('/api/profile/other-games').status_code == 401
    alice, _ = signed_in('Alice')
    bob, _ = signed_in('Bobby')
    assert alice.post('/api/profile/other-games', json={'site': 'chesscom', 'username': 'sam'}).json()['games']['waiting'] == 3
    assert alice.post('/api/profile/other-games', json={'site': 'chesscom', 'username': 'sam'}).status_code == 429
    missing = bob.post('/api/profile/other-games', json={'site': 'chesscom', 'username': 'nobody'})
    assert missing.status_code == 404 and missing.json()['detail'] == 'We could not find that player.'
    assert bob.get('/api/profile/other-games').json() == {'linked': None}


@pytest.mark.parametrize('name,family', [
    ('Sicilian-Defense-Closed-Variation-3.g3', 'Sicilian Defense'), ("King's Gambit Accepted: Cunningham Defense", "King's Gambit"),
    ('Italian Game: Two Knights Defense', 'Italian Game'), ('Ruy Lopez: Berlin Defense', 'Ruy Lopez')])
def test_opening_families(name, family):
    assert game_import.opening_family(name) == family


def engine_runtime_quiet(monkeypatch):
    monkeypatch.setattr(game_import, '_wait_for_quiet', lambda: None)


def fake_engine(monkeypatch):
    import contextlib
    import chess
    asked = []

    def analyse(fen, *args, **kwargs):
        asked.append(fen)
        board = chess.Board(fen)
        best = board.san(next(iter(board.legal_moves)))
        score = PositionEvaluation('cp', 20)
        return {'evaluation': score.as_dict(), 'evaluation_cp': 20, 'best_move': best, 'principal_variations': [[best]]}
    monkeypatch.setattr('services.engine_cache.get_or_analyze_position', analyse)
    monkeypatch.setattr('analysis.game_review.get_or_analyze_position', analyse)
    monkeypatch.setattr('analysis.game_review.managed_engine', lambda: contextlib.nullcontext())
    return asked


def test_weakest_opening_needs_a_losing_score_and_trusts_more_games():
    rows = [{'name': 'A', 'color': 'white', 'games': 3, 'score': 33}, {'name': 'B', 'color': 'black', 'games': 20, 'score': 25},
            {'name': 'C', 'color': 'white', 'games': 9, 'score': 50}]
    assert game_import.weakest_opening(rows)['name'] == 'B'
    assert game_import.weakest_opening(rows[2:]) is None and game_import.weakest_opening([]) is None


def test_work_on_shows_the_first_early_mistake_and_only_to_its_owner(sites, monkeypatch):
    """Older games of the weakest opening are added to the queue, and its mistakes become positions to replay."""
    from analysis.game_review import review_hash
    engine_runtime_quiet(monkeypatch)
    monkeypatch.setattr(game_import, 'GAMES_TO_CHECK', 1)
    lost = {'white': {'username': 'Sam', 'result': 'resigned'}, 'black': {'username': 'other', 'result': 'win'}}
    sites['https://api.chess.com/pub/player/sam/games/2026/12'] = json.dumps({'games': [chesscom_game(n, **lost) for n in range(1, 6)]})
    work = game_import.link('u1', 'chesscom', 'sam')['work_on']
    assert (work['name'], work['color'], work['score'], work['waiting'], work['positions']) == ('Italian Game', 'white', 0, 3, [])
    assert {r['game_key'] for r in waiting('u1')} == {'chesscom:g5', 'chesscom:g4', 'chesscom:g3'}

    fake_engine(monkeypatch)
    while game_import.check_next():
        pass
    def move(number, color, kind):
        return {'move_number': number, 'player_color': color, 'classification': kind, 'player_move': 'Ng5', 'best_move': 'd3',
                'fen_before': f'fen{number}{color}', 'centipawn_loss': 210, 'evaluation_before_cp': 30, 'evaluation_after_cp': -180}
    gambit = move(2, 'white', 'mistake') | {'centipawn_loss': 110}
    moves = [gambit, move(3, 'black', 'blunder'), move(4, 'white', 'good'), move(5, 'white', 'mistake'), move(6, 'white', 'blunder')]
    game_hash = review_hash('u1', 'white', MOVES.split())
    database.update('game_history', {'review_response': json.dumps({'moves_analysis': moves})}, 'game_hash=?', (game_hash,))
    work = game_import.status('u1')['work_on']
    assert work['checked'] == 3 and work['waiting'] == 0
    assert [(p['fen'], p['played'], p['best'], p['cost']) for p in work['positions']] == [('fen5white', 'Ng5', 'd3', 'Ng5 cost about 2.1 pawns.')]

    late = [move(game_import.EARLY_MOVES + 1, 'white', 'blunder')]
    database.update('game_history', {'review_response': json.dumps({'moves_analysis': late})}, 'game_hash=?', (game_hash,))
    assert game_import.status('u1')['work_on']['positions'] == []


def test_a_tried_move_is_graded_by_the_engine(signed_in, monkeypatch):
    """Good alternatives are accepted, and only the player's own positions can be checked."""
    import chess
    client, user = signed_in('Alice')
    fen = chess.STARTING_FEN
    position = {'fen': fen, 'played': 'f3', 'best': 'e4', 'loss': 120}
    game_import.setup()
    database.insert('linked_chess_accounts', {'user_id': user, 'site': 'lichess', 'username': 'sam', 'openings': '[]', 'games_read': 0, 'fetched_at': 0})
    monkeypatch.setattr(game_import, 'work_on', lambda user, openings: {'positions': [position]})
    asked, scores = [], {'c4': -30, 'a3': 40, 'g4': 130}   # after the move, from the opponent's side

    def analyse(asked_fen, *args, **kwargs):
        asked.append(asked_fen)
        if asked_fen == fen:
            return {'evaluation': {'type': 'cp', 'value': 50}, 'candidate_moves': [
                {'move_uci': 'e2e4', 'evaluation': {'type': 'cp', 'value': 50}}, {'move_uci': 'd2d4', 'evaluation': {'type': 'cp', 'value': 45}}]}
        for san, value in scores.items():
            board = chess.Board(); board.push_san(san)
            if board.fen() == asked_fen:
                return {'evaluation': {'type': 'cp', 'value': value}}
        raise AssertionError(asked_fen)
    monkeypatch.setattr('services.engine_cache.get_or_analyze_position', analyse)

    def verdict(move, where=fen):
        response = client.post('/api/profile/check-move', json={'fen': where, 'move': move})
        return response.json().get('verdict', response.status_code)
    assert [verdict('e2e4'), verdict('f2f3')] == ['best', 'wrong'] and not asked
    assert verdict('d2d4') == 'good' and asked == [fen]          # already scored: no second search
    assert [verdict('c2c4'), verdict('a2a3'), verdict('g2g4')] == ['good', 'better', 'wrong']
    assert [verdict('e2e5'), verdict('nonsense'), verdict('e2e4', chess.Board().mirror().fen())] == [422, 422, 404]


def test_checkmate_is_always_a_good_answer(isolated_db, monkeypatch):
    fen = '6k1/5ppp/8/8/8/8/8/RR4K1 w - - 0 1'
    game_import.setup()
    database.insert('linked_chess_accounts', {'user_id': 'u1', 'site': 'lichess', 'username': 'sam', 'openings': '[]', 'games_read': 0, 'fetched_at': 0})
    monkeypatch.setattr(game_import, 'work_on', lambda *_: {'positions': [{'fen': fen, 'played': 'Kf1', 'best': 'Ra8#', 'loss': 900}]})
    monkeypatch.setattr('services.engine_cache.get_or_analyze_position', lambda *_: {'evaluation': {'type': 'mate', 'value': 1}, 'candidate_moves': []})
    assert game_import.check_move('u1', fen, 'b1b8') == {'verdict': 'good'}


def test_new_games_are_added_by_themselves(sites, monkeypatch):
    archive = 'https://api.chess.com/pub/player/sam/games/2026/12'
    game_import.link('u1', 'chesscom', 'sam')
    monkeypatch.setattr(game_import.time, 'sleep', lambda _: None)
    sites[archive] = json.dumps({'games': [chesscom_game(n) for n in range(1, 9)]})
    game_import.refresh_due()
    assert len(waiting('u1')) == 3                      # read a moment ago: not due yet
    database.update('linked_chess_accounts', {'fetched_at': 0}, 'user_id=?', ('u1',))
    game_import.refresh_due()
    assert {r['game_key'] for r in waiting('u1')} == {f'chesscom:g{n}' for n in range(1, 9)}
    assert game_import.status('u1')['games']['read'] == 8

    # A site that is down keeps the old data and is not asked again straight away.
    del sites[archive]
    database.update('linked_chess_accounts', {'fetched_at': 0}, 'user_id=?', ('u1',))
    game_import.refresh_due()
    row = database.query_one('SELECT * FROM linked_chess_accounts')
    assert row['games_read'] == 8 and row['rating'] == 1340 and row['fetched_at'] > 0
