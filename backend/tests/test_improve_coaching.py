from contextlib import contextmanager
import chess
import chess.engine
import pytest
import database
from training import improve_service as service
from training import improve_coaching as coach

FEN = '3r3k/8/8/4N3/8/8/8/6K1 w - - 0 1'

@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'coach.db')
    database.create_database(); service.setup()
    class Engine:
        def analyse(self, board, limit, **kwargs):
            fork = chess.Move.from_uci('e5f7' if board.turn else 'e4f2')
            move = fork if fork in board.legal_moves else next(iter(board.legal_moves), None)
            return {'pv': [move] if move else [], 'score': chess.engine.PovScore(chess.engine.Cp(0), board.turn)}
    @contextmanager
    def engine(): yield Engine()
    monkeypatch.setattr(service, 'managed_engine', engine)
    s = {'id':'guided','user_id':'test','weakness':{'key':'fork','name':'Missed Knight Fork'},'stage':'RECOGNIZE','difficulty':1,'results':[],
         'exercise':{'id':'ex','fen':FEN,'initial_fen':FEN,'player_color':'w','plies':0,'attempts':0,'hints':0,'revealed':False,'complete':False,'messages':[],'responses':{},'requires_target_skill':True}}
    coach.initialize(s)
    return s

def test_demo_replay_is_not_a_solve_and_never_changes_live_position(state):
    with pytest.raises(ValueError): service.attempt(state,'e5f7',FEN,'early')
    demo = coach.guide(state,'demo')['exercise']
    assert demo['fen'] == FEN and demo['coaching']['preview_fen'] != FEN
    assert not demo['complete'] and not state['results']
    coach.guide(state,'replay')
    out = service.attempt(state,'e5f7',FEN,'replay')
    assert out['results'][0]['outcome'] == 'reviewed'

@pytest.mark.parametrize('black',[False, True])
def test_reflection_pauses_before_reply_and_retry_restores_board(state, black):
    if black:
        state['exercise'].update(fen=chess.Board(FEN).mirror().fen(), player_color='b')
    fen = state['exercise']['fen']
    state['exercise']['coaching'].update(phase='practice', needs_demo=False)
    move = 'e4c3' if black else 'e5c6'
    out = service.attempt(state,move,fen,'wrong')
    ex = out['exercise']
    assert ex['fen'] == fen and ex['reflection']['preview_fen'] != fen and ex['plies'] == 0
    assert chess.Board(ex['reflection']['preview_fen']).turn != chess.Board(fen).turn
    with pytest.raises(ValueError): service.attempt(state,move,fen,'again')
    coach.reflect(state,'unsure','','ex')
    assert state['learning_events'][-1]['diagnosis'] == 'needs_starting_help'
    assert state['exercise']['reflection']['help'] == 'basics'
    coach.reflect(state,'retry','','ex')
    assert not state['exercise'].get('reflection') and state['exercise']['fen'] == fen

def test_grounded_free_text_and_duplicate_reflection(state):
    state['exercise']['coaching']['phase'] = 'practice'
    service.attempt(state,'e5c6',FEN,'wrong')
    coach.reflect(state,'explain','I wanted to attack the king on h8','ex')
    assert 'does not attack h8' in state['exercise']['reflection']['response']
    coach.reflect(state,'explain','I wanted to attack the king','ex')
    assert len(state['learning_events']) == 1
    with pytest.raises(ValueError): coach.reflect(state,'retry','','old-exercise')

def test_progressive_hints_do_not_expose_solution_early(state):
    state['exercise']['coaching'].update(phase='practice', needs_demo=False)
    for level in range(1,5):
        out = coach.guide(state,'hint')['exercise']
        assert out['coaching']['level'] == level and not out['revealed']
        assert not out['coaching'].get('preview_fen')
    out = coach.guide(state,'hint')['exercise']
    assert out['revealed']
    out = coach.guide(state,'hint')['exercise']
    assert out['coaching']['phase'] == 'demo'

def test_prerequisites_use_board_facts_and_record_learning(state):
    coach.guide(state,'basics')
    coach.guide(state,'answer','e6')
    assert not state['exercise']['coaching']['lesson']['passed']
    coach.guide(state,'answer','f7')
    assert state['exercise']['coaching']['lesson']['passed']
    coach.guide(state,'values'); coach.guide(state,'answer','queen')
    assert state['exercise']['coaching']['lesson']['passed']
    coach.guide(state,'safety'); coach.guide(state,'answer','no')
    assert state['exercise']['coaching']['lesson']['passed']
    assert state['exercise']['fen'] == FEN and len(state['learning_events']) == 4

def test_resume_preserves_reflection_and_owner_isolation(state):
    state['exercise']['coaching']['phase'] = 'practice'
    service.attempt(state,'e5c6',FEN,'wrong')
    restored = service.load('guided','test')
    assert restored['exercise']['reflection']['to'] == 'c6'
    with pytest.raises(ValueError): service.load('guided','other')

def test_equal_engine_move_must_still_teach_target_skill(state, monkeypatch):
    class Engine:
        def analyse(self, board, limit, **kwargs):
            move = kwargs.get('root_moves', [chess.Move.from_uci('g1f2')])[0]
            return {'pv':[move], 'score':chess.engine.PovScore(chess.engine.Cp(0),board.turn)}
    @contextmanager
    def engine(): yield Engine()
    monkeypatch.setattr(service,'managed_engine',engine)
    demo = coach.guide(state,'demo')['exercise']['coaching']
    assert demo['demo_move']['from'] == 'e5'

def test_two_target_lesson_requires_distinct_enemy_targets(state):
    coach.guide(state,'targets')
    coach.guide(state,'answer','d8')
    coach.guide(state,'answer','d8')
    assert not state['exercise']['coaching']['lesson']['passed']
    coach.guide(state,'answer','h8')
    assert state['exercise']['coaching']['lesson']['passed']
    assert state['exercise']['revealed'] and state['exercise']['fen'] == FEN

def test_simplifying_does_not_award_progress(state, monkeypatch):
    state['difficulty'] = 3
    monkeypatch.setattr(service, 'new_exercise', lambda s: s.update(exercise={**s['exercise'], 'id':'new', 'coaching':s['exercise']['coaching']}))
    coach.guide(state,'simpler')
    assert state['difficulty'] == 2 and not state['results']
    assert state['exercise']['id'] == 'new'

def test_simpler_solve_does_not_advance_harder_stage(state):
    state['stage'] = 'CALCULATE'
    state['exercise']['coaching'].update(phase='practice', needs_demo=False)
    state['results'] = [{'outcome':'independent','stage':'CALCULATE','difficulty':2} for _ in range(2)]
    service.attempt(state,'e5f7',FEN,'simplified')
    assert state['stage'] == 'CALCULATE' and state['difficulty'] == 2
