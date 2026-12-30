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


PRACTISED = [practice(11), practice(12), practice(13)]


def played(results, start=20):
    return [game(start + i, 'taken' if r == '+' else 'missed') for i, r in enumerate(results)]


def test_full_lifecycle_detected_training_watching_fixed():
    events = [game(10, 'missed'), practice(10.5, False), *PRACTISED]
    state = J.walk(events + played('+++'), anchor=10)
    assert state['status'] == 'watching' and (state['taken'], state['needed']) == (3, 4)
    state = J.walk(events + played('++++'), anchor=10)
    assert state['status'] == 'fixed' and state['fixed_at'] == 23
    assert (state['solved'], state['assisted'], state['taken'], state['watching_since']) == (3, 1, 4, 13)


def test_a_player_who_was_already_good_has_to_prove_more():
    good_before = played('+-+++++++', start=0)
    state = J.walk(good_before + PRACTISED + played('++++'), anchor=1)
    assert state['status'] == 'watching' and state['needed'] == 9
    assert J.walk(good_before + PRACTISED + played('+' * 9), anchor=1)['status'] == 'fixed'


def test_fixed_is_unlikely_to_be_luck():
    for before in ((0, 1), (2, 6), (3, 1), (9, 1)):
        rate = J.usual_rate(*before)
        needed = J.chances_needed(0, 0, rate)
        assert J.luck(needed, 0, rate) <= J.MAX_LUCK < J.luck(needed - 1, 0, rate) or needed == J.MIN_CHANCES


def test_games_before_practice_is_done_do_not_prove_anything():
    state = J.walk([game(10, 'missed'), game(11, 'taken'), practice(12)], anchor=10)
    assert state['status'] == 'training' and state['taken'] == 0


def test_one_slip_is_allowed_and_the_second_brings_the_lesson_back():
    events = [game(10, 'missed'), *PRACTISED]
    slipped = J.walk(events + played('+-'), anchor=10)
    assert slipped['status'] == 'watching' and (slipped['taken'], slipped['missed'], slipped['needed']) == (1, 1, 6)
    assert J.walk(events + played('+-+++++'), anchor=10)['status'] == 'fixed'
    state = J.walk(events + played('+--'), anchor=10)
    assert state['status'] == 'relapsed' and state['relapses'] == 1
    assert state['solved'] == 0 and state['since'] == 22
    again = J.walk(events + played('+--') + [practice(26), practice(27), practice(28)], anchor=10)
    assert again['status'] == 'watching' and again['watching_since'] == 28 and again['taken'] == 0


def test_fixed_pattern_relapses_on_two_recent_misses():
    events = [game(10, 'missed'), *PRACTISED]
    assert J.walk(events + played('++++-'), anchor=10)['status'] == 'fixed'
    assert J.walk(events + played('++++-+-'), anchor=10)['status'] == 'relapsed'
    assert J.walk(events + played('++++-++++-'), anchor=10)['status'] == 'fixed'   # far apart


def test_progress_compares_the_player_with_themselves():
    state = J.walk([*played('--+-', start=0), *PRACTISED, *played('++++')], anchor=0)
    assert state['before'] == [1, 3] and state['after'] == [4, 0]
    assert J.progress([1, 3], [4, 0]) == {'before': {'taken': 1, 'chances': 4}, 'after': {'taken': 4, 'chances': 4}, 'verdict': 'better'}
    assert [J.progress(b, a)['verdict'] for b, a in (([1, 3], [3, 0]), ([0, 0], [9, 0]), ([3, 1], [1, 3]), ([2, 2], [3, 2]))] == ['early', 'early', 'worse', 'unclear']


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
