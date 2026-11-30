import json
import time
import database
from training import improve_journey as J


def practice(at, independent=True):
    return {'type': 'practice', 'at': at, 'independent': independent, 'tier': 1}


def game(at, result):
    return {'type': 'game', 'at': at, 'result': result}


def test_practice_before_detection_does_not_count():
    state = J.walk([practice(1), practice(2), practice(3)], anchor=10)
    assert state['status'] == 'detected' and state['solved'] == 0


def test_full_lifecycle_detected_training_watching_fixed():
    events = [game(10, 'missed'), practice(11, False), practice(12), practice(13), practice(14),
              game(20, 'taken'), game(30, 'taken')]
    state = J.walk(events, anchor=10)
    assert state['status'] == 'fixed'
    assert (state['solved'], state['assisted'], state['taken']) == (3, 1, 2)
    assert state['watching_since'] == 14 and state['fixed_at'] == 30


def test_games_before_practice_is_done_do_not_prove_anything():
    state = J.walk([game(10, 'missed'), game(11, 'taken'), practice(12)], anchor=10)
    assert state['status'] == 'training' and state['taken'] == 0


def test_costly_miss_while_watching_relapses_and_resets_practice():
    events = [game(10, 'missed'), practice(11), practice(12), practice(13), game(20, 'taken'), game(25, 'missed')]
    state = J.walk(events, anchor=10)
    assert state['status'] == 'relapsed' and state['relapses'] == 1
    assert state['solved'] == 0 and state['since'] == 25
    again = J.walk(events + [practice(26), practice(27), practice(28)], anchor=10)
    assert again['status'] == 'watching' and again['watching_since'] == 28


def test_fixed_pattern_relapses_on_a_new_miss():
    events = [game(1, 'missed'), practice(2), practice(3), practice(4), game(5, 'taken'), game(6, 'taken'), game(9, 'missed')]
    assert J.walk(events, anchor=1)['status'] == 'relapsed'


def _review(color, moves):
    return json.dumps({'player_color': color, 'moves_analysis': moves})


def test_game_events_read_real_reviews(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'games.db')
    database.create_database()
    fork_fen = 'r3k3/8/8/3N4/8/8/7P/4K3 w - - 0 1'
    missed = _review('white', [{'player_color': 'white', 'move_number': 23, 'fen_before': fork_fen, 'best_move': 'Nc7+',
                                'player_move': 'h3', 'classification': 'blunder'}])
    taken = _review('white', [{'player_color': 'white', 'move_number': 18, 'fen_before': fork_fen, 'best_move': 'Nc7+',
                               'player_move': 'Nc7+', 'classification': 'best'}])
    ignored = _review('white', [{'player_color': 'black', 'move_number': 5, 'fen_before': fork_fen, 'best_move': 'Nc7+',
                                 'player_move': 'h3', 'classification': 'blunder'}])
    with database.get_connection() as conn:
        for i, (review, when) in enumerate([(missed, '2026-11-01 10:00:00'), (taken, '2026-11-05 10:00:00'), (ignored, '2026-11-06 10:00:00')]):
            conn.execute('INSERT INTO game_history (user_id, game_hash, pgn, played_at, review_response) VALUES (?,?,?,?,?)',
                         ('p', f'h{i}', '1. e4', when, review))
    events = J.game_events('p', 'fork')
    assert [e['result'] for e in events] == ['missed', 'taken']
    assert events[0]['played'] == 'h3' and events[0]['best'] == 'Nc7+' and events[0]['move_number'] == 23
    assert events[0]['at'] < events[1]['at']


def test_journey_skips_understand_only_after_learn_foundation(tmp_path, monkeypatch):
    from training import tier_progress
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'journey.db')
    database.create_database()
    weakness = {'name': 'Missed Knight Fork', 'created_at': '2026-11-01 00:00:00'}
    first = J.journey('p', weakness)
    assert first['skill'] == 'fork' and first['phase'] == 'understand' and not first['understand']['done']
    for i in range(3):
        tier_progress.record({'user_id': 'p', 'skill': 'fork', 'level': 2, 'exercise': {'id': f'x{i}', 'family': f'f{i}'}}, True)
    after = J.journey('p', weakness)
    assert after['understand'] == {'done': True, 'skipped': True, 'source': 'learned'}
    assert after['status'] == 'watching' and after['phase'] == 'prove'
    assert after['practise']['solved'] == 3 and after['prove']['taken'] == 0


def test_unsupported_weakness_has_no_journey():
    assert J.journey('p', {'name': 'Time management'}) is None
