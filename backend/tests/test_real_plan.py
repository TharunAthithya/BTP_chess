"""The plan comes from skills the player really missed in games."""
import json

import chess
import database
from training import improve_journey, improve_service

LOOSE = '4k3/8/8/3p4/4N3/8/8/4K3 w - - 0 1'   # a pawn attacks the knight


def save(user, n, moves):
    database.insert('game_history', {'user_id': user, 'game_hash': f'{user}{n}', 'pgn': '', 'accuracy': 60, 'average_acpl': 80, 'move_count': 2,
        'played_at': f'2026-12-{n + 1:02d} 10:00:00', 'review_response': json.dumps({'player_color': 'white', 'moves_analysis': [
            {'player_color': 'white', 'move_number': 9, 'fen_before': fen, 'best_move': best, 'player_move': played, 'classification': c} for fen, best, played, c in moves]})})


MISSED = [(LOOSE, 'Ng3', 'Kd1', 'blunder')]
TAKEN = [(LOOSE, 'Ng3', 'Ng3', 'best')]


def test_two_missed_games_make_a_plan_and_one_does_not(isolated_db):
    save('p', 0, MISSED)
    assert improve_service.profile('p') == []
    save('p', 1, MISSED); save('p', 2, TAKEN)
    plan = improve_service.profile('p')
    assert [(w['key'], w['name'], w['supported'], w['occurrences']) for w in plan] == [('game:safety', 'Piece safety', True, 2)]
    assert plan[0]['description'] == 'You missed this in 2 of 3 games. Similar players: about 2 of 3.'
    assert plan[0]['evidence']['player_move'] == 'Kd1'
    json.dumps(plan)


def test_a_rare_slip_is_not_a_weakness_and_general_names_do_not_repeat_a_skill(isolated_db):
    for n in range(2): save('p', n, MISSED)
    for n in range(2, 12): save('p', n, TAKEN)
    assert improve_service.profile('p') == []      # 2 of 12
    for n in range(12, 16): save('p', n, MISSED)
    database.insert('player_profiles', {'user_id': 'p', 'games_played': 16, 'weaknesses': json.dumps(['Piece safety', 'Middlegame Tactical Blunders', 'Frequent Tactical Oversights & Blunders'])})
    assert [w['name'] for w in improve_service.profile('p')] == ['Piece safety']   # real misses replace general impressions
    database.insert('player_profiles', {'user_id': 'q', 'games_played': 3, 'weaknesses': json.dumps(['Frequent Tactical Oversights & Blunders'])})
    assert len(improve_service.profile('q')) == 1                                    # nothing else is known yet


def test_a_costly_use_of_the_skill_is_not_a_success(isolated_db):
    save('p', 0, [(chess.STARTING_FEN, 'Nf3', 'Nc3', 'mistake')])
    assert improve_journey.game_events('p', 'development')[0]['result'] == 'missed'


def test_a_skill_stays_on_the_plan_after_it_improves(isolated_db):
    from training import tier_progress
    for n in range(2): save('p', n, MISSED)
    tier_progress.setup()
    with database.get_connection() as conn:
        conn.execute('INSERT INTO learning_tier_evidence VALUES (?,?,?,?,?,?,?)', ('a', 'p', 'safety', 1, 1, 'f', improve_journey.epoch('2026-12-03 00:00:00')))
    for n in range(3, 20): save('p', n, TAKEN)
    assert [w['key'] for w in improve_service.profile('p')] == ['game:safety']


def test_pins_are_easy_to_make():
    import random
    boards = list(improve_service.pin_boards(random.Random(4)))
    good = [b for b in boards if any(improve_service.theme_matches(b, m, 'pin') for m in b.legal_moves)]
    assert len(good) > 60 and {b.turn for b in good} == {chess.WHITE, chess.BLACK}
