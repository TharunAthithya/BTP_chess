import json
import pytest
import database
from services import profile_view as P


def game(moves, color='white'):
    return json.dumps({'player_color': color, 'moves_analysis': [
        {'player_color': color, 'classification': c, 'fen_before': '8/8/8/8/8/8/8/K6k w - - 0 1',
         'player_move': 'Kb1', 'best_move': 'Kb1', 'move_number': i + 1} for i, c in enumerate(moves)]})


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'profile.db')
    database.create_database()


def test_new_player_gets_no_invented_estimates(db):
    p = P.build('nobody')
    assert p['player']['games_analysed'] == 0 and p['next_move']['kind'] == 'start'
    assert all(s['status'] == 'insufficient' for a in p['skill_map']['areas'] for s in a['skills'])
    assert not p['games']['growth']['available'] and p['practice_record']['total'] == 0


def _insert(user, windows):
    with database.get_connection() as c:
        for i, moves in enumerate(windows):
            c.execute('INSERT INTO game_history (user_id, game_hash, pgn, played_at, review_response) VALUES (?,?,?,?,?)',
                      (user, f'{user}{i}', '1. e4', f'2026-11-{i + 1:02d} 10:00:00', game(moves)))


def test_growth_needs_ten_games(db):
    _insert('p', [['best']] * 9)
    g = P.growth(P.analysed_games('p'))
    assert not g['available'] and '10' in g['reason']


def test_identical_windows_never_claim_a_change(db):
    # Zero variance in both windows: the standard error is 0, so no change may be claimed.
    _insert('p', [['blunder', 'mistake', 'best']] * 5 + [['best', 'best', 'good']] * 5)
    errors = next(m for m in P.growth(P.analysed_games('p'))['metrics'] if m['metric'] == 'errors')
    assert (errors['earlier'], errors['recent']) == (2, 0)
    assert not errors['clear'] and 'No clear change' in errors['statement']


def test_clear_improvement_is_reported(db):
    earlier = [['blunder', 'mistake', 'best'], ['blunder', 'blunder', 'mistake'], ['mistake', 'blunder', 'good'], ['blunder', 'mistake', 'mistake'], ['mistake', 'blunder', 'best']]
    recent = [['best', 'best', 'good'], ['best', 'good', 'good'], ['best', 'best', 'mistake'], ['good', 'best', 'best'], ['best', 'excellent', 'best']]
    _insert('p', earlier + recent)
    errors = next(m for m in P.growth(P.analysed_games('p'))['metrics'] if m['metric'] == 'errors')
    assert errors['clear'] and errors['statement'].startswith('Improved')


def test_practice_record_separates_support_types():
    sessions = [{'skill': 'fork', 'results': [
        {'outcome': 'independent', 'support': 'none'}, {'outcome': 'self_corrected', 'support': 'none'},
        {'outcome': 'assisted', 'support': 'guided_example'}, {'outcome': 'assisted', 'support': 'move_shown'},
        {'outcome': 'assisted'}, {'outcome': 'needs_review', 'support': 'none'}, {'outcome': 'no_opportunity'}]}]
    record, by_skill = P.practice_record(sessions)
    assert record['counts'] == {'independent': 1, 'self_corrected': 1, 'assisted': 2, 'solution_reviewed': 1, 'not_solved': 1}
    assert record['legacy_assisted'] == 1 and by_skill['fork']['assisted'] == 2


def test_status_needs_minimum_observations():
    assert P._rate_status(2, 2) == 'insufficient'
    assert P._rate_status(3, 4) == 'demonstrated'
    assert P._rate_status(1, 4) == 'attention'
    assert P._rate_status(2, 4) == 'mixed'
