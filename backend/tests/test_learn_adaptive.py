from contextlib import contextmanager
import json
import time
import chess
import chess.engine
import pytest
import database
from training import learn_service as service, improve_service as base, skill_mastery as mastery

FEN='3r3k/8/8/4N3/8/8/8/6K1 w - - 0 1'

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(database,'DB_PATH',tmp_path/'learning.db')
    database.create_database();base.setup()

def state():
    return {'id':'learn','source':'learn','skill':'fork','level':2,'user_id':'alice',
            'weakness':{'key':'learn:fork','name':'Knight forks'},'results':[],'seen':[],
            'exercise':{'id':'exercise','fen':FEN,'initial_fen':FEN,'player_color':'w',
              'complete':False,'phase':'practice','attempts':0,'hints':0,'revealed':False,
              'plies':0,'achieved':False,'mistakes':0,'opportunities':0,'responses':{},
              'messages':[],'family':'fork-family','started_at':time.time(),'demo_frames':[{'secret':True}]}}

@pytest.fixture
def engine(monkeypatch):
    class Engine:
        def analyse(self,board,limit,**kwargs):
            b=board.copy();line=[]
            for i in range(6):
                moves=list(b.legal_moves)
                if not moves:break
                fork=chess.Move.from_uci('e5f7')
                m=fork if fork in moves else moves[0]
                line.append(m);b.push(m)
            return [{'pv':line,'score':chess.engine.PovScore(chess.engine.Cp(0),board.turn)}]
    @contextmanager
    def managed():yield Engine()
    monkeypatch.setattr(base,'managed_engine',managed)

def test_catalog_is_real_empty_progress_and_private(isolated):
    items=service.catalog('alice')
    assert {s["key"] for s in items} == set(service.SKILLS) and all(s['mastery']['estimate'] is None for s in items)
    s=state();base.save(s)
    assert service.catalog('alice')[0]['session_id'] is None
    assert service.load('learn','alice')['id'] == 'learn'
    assert service.catalog('bob')[0]['session_id'] is None
    with pytest.raises(ValueError):service.load('learn','bob')
    assert 'demo_frames' not in service.public(s)['exercise']
    assert 'responses' not in service.public(s)['exercise']

def test_move_is_idempotent_and_stale_illegal_rejected(isolated,engine):
    s=state();base.save(s)
    for move,fen in [('e5e8',FEN),('e5f7','stale')]:
        with pytest.raises(ValueError):service.move(s,move,fen,'bad')
    assert s['exercise']['attempts']==0
    first=service.move(s,'e5f7',FEN,'first')
    second=service.move(s,'e5f7',FEN,'first')
    assert first['exercise']['fen']==second['exercise']['fen']
    assert s['exercise']['attempts']==1 and s['exercise']['achieved']
    assert chess.Board(s['exercise']['fen']).turn==chess.WHITE

def test_reflection_is_reversible_and_counts_retry(isolated,engine):
    s=state();base.save(s)
    service.move(s,'g1f1',FEN,'off')
    assert s['exercise']['reflection'] and s['exercise']['fen']==FEN
    with pytest.raises(ValueError):service.move(s,'e5f7',FEN,'blocked')
    service.action(s,'reflect','exercise','I wanted to defend my king')
    service.action(s,'retry','exercise')
    assert not s['exercise'].get('reflection') and s['exercise']['mistakes']==1


@pytest.mark.parametrize('explain',[False, True])
def test_self_corrected_solve_earns_tier_evidence_without_move_help(isolated,engine,explain):
    s=state();s['version']=2;base.save(s)
    service.move(s,'g1f1',FEN,'wrong')
    if explain:
        service.action(s,'reflect','exercise','I wanted my king to be safer.')
        assert s['exercise']['messages'][-2]['role']=='user'
        assert s['exercise']['hints']==0
    service.action(s,'retry','exercise')
    service.move(s,'e5f7',FEN,'corrected')
    assert s['exercise']['achieved']
    service.finish(s,True)
    assert s['exercise']['complete']
    assert s['results'][-1]['outcome']=='self_corrected'
    evidence=database.query_one('SELECT independent FROM learning_tier_evidence WHERE attempt_id=?',('exercise',))
    assert evidence['independent']==1


def test_concept_question_does_not_spend_hint_or_reveal_move(isolated):
    s=state()
    response=service.action(s,'chat','exercise','What is a fork?')
    assert s['exercise']['hints']==0 and not s['exercise']['revealed']
    assert 'move your' not in response['exercise']['messages'][-1]['content']

def test_hints_reveal_no_solution_and_do_not_advance(isolated,engine):
    s=state();base.save(s)
    service.action(s,'hint','exercise')
    assert s['exercise']['nudges']==1 and s['exercise']['hints']==0 and not s['results']
    with pytest.raises(ValueError):service.action(s,'next','exercise')
    with pytest.raises(ValueError):service.action(s,'hint','stale')


def test_applied_intro_uses_separate_practice_board(isolated, monkeypatch):
    from training.learn_lessons import lesson
    s = state(); s.update(version=2, level=3)
    board = chess.Board(FEN)
    move = board.parse_uci('e5f7')
    shown = board.copy(); shown.push(move)
    s['exercise'].update(phase='demo', applied_intro=True, lesson_passed=True,
        demo_frames=[{'fen':shown.fen(),'move':{'from':'e5','to':'f7','uci':move.uci()},'rings':[]}])
    teaching = lesson(s)
    assert teaching and len(teaching['steps']) == 4
    assert 'any of your pieces' in teaching['steps'][0]['text']
    def fresh(state):
        state['exercise'] = {'id':'fresh', 'phase':'practice'}
    monkeypatch.setattr(service, 'generate', fresh)
    service.action(s,'practice','exercise')
    assert s['level'] == 3 and s['applied_intro_done']
    assert s['exercise']['id'] == 'fresh'


def test_move_request_without_a_verified_skill_move_declines(isolated, engine):
    s = state()
    s['skill'] = 'mate'
    board = chess.Board('6k1/8/5K2/8/8/8/8/Q7 w - - 0 1')
    s['exercise'].update(fen=board.fen(), initial_fen=board.fen())
    response = service.action(s, 'chat', 'exercise', 'Which move should I play?')
    answer = response['exercise']['messages'][-1]['content']
    assert 'cannot find a safe move' in answer
    assert not s['exercise']['revealed'] and s['exercise']['hints'] == 0


def test_move_request_reveals_only_the_verified_skill_move(isolated, engine):
    s = state()
    answer = service.action(s, 'chat', 'exercise', 'What move should I play?')['exercise']['messages'][-1]['content']
    assert 'Nf7+' in answer
    assert s['exercise']['revealed'] and s['exercise']['hints'] == 1 and s['exercise']['rings'] == ['e5']


def test_chat_declines_when_no_sound_skill_move_exists(isolated, engine, monkeypatch):
    s = state()
    monkeypatch.setattr(base, 'theme_matches', lambda *args: False)
    answer = service.action(s, 'chat', 'exercise', 'What move should I play?')['exercise']['messages'][-1]['content']
    assert 'cannot find a safe move' in answer
    assert not s['exercise']['revealed']

def test_no_opportunity_not_scored_and_deduplicated(isolated):
    s=state();service.finish(s,False)
    assert mastery.estimate('alice','fork',2)['opportunities']==0
    for i in range(25):
        mastery.record('alice','fork',2,str(i),{'execution':1},True,'same')
    assert mastery.estimate('alice','fork',2)['opportunities']==1
    assert not mastery.estimate('alice','fork',2)['ready']

def test_diverse_independent_evidence_advances_but_not_perfect_mastery(isolated):
    for i in range(20):mastery.record('alice','fork',2,str(i),{'execution':1,'independence':1},True,str(i))
    m=mastery.estimate('alice','fork',2)
    assert m['ready'] and 85<m['estimate']<100
    assert not m['retention_checked']
    assert mastery.estimate('alice','fork',3)['estimate'] is None
    assert mastery.estimate('bob','fork',2)['estimate'] is None

def test_demo_check_required_and_fresh_practice_hides_solution(isolated,monkeypatch):
    s=state();s['level']=1;s['source']='improve_adaptive'
    s['exercise'].update(phase='demo',demo_index=-1,demo_frames=[{'fen':FEN}],checkpoint={'answers':['h8','d8'],'found':[],'passed':False})
    with pytest.raises(ValueError): service.action(s,'practice','exercise')
    service.action(s,'demo_check','exercise')
    service.action(s,'recognize','exercise','a1')
    assert not s['exercise']['checkpoint']['passed']
    service.action(s,'recognize','exercise','h8')
    service.action(s,'recognize','exercise','h8')
    assert not s['exercise']['checkpoint']['passed']
    service.action(s,'recognize','exercise','d8')
    assert s['exercise']['checkpoint']['passed']
    monkeypatch.setattr(service,'generate',lambda s:s.update(exercise=state()['exercise']))
    result=service.action(s,'practice','exercise')
    assert s['level']==2 and not result['exercise'].get('demo_frames')
    assert not s['results']


def test_api_user_scope_and_invalid_input(isolated,engine,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from api.learn_endpoints import router
    from api import training_endpoints
    monkeypatch.setattr(training_endpoints, 'resolve_token',
                        lambda token: {'id': token} if token in ('alice', 'bob') else None)
    app=FastAPI();app.include_router(router);client=TestClient(app)
    s=state();base.save(s)
    assert client.get('/api/learn/sessions/learn',headers={'Authorization':'Bearer bob'}).status_code==400
    assert client.get('/api/learn/skills').status_code==401
    response=client.post('/api/learn/sessions/learn/move',headers={'Authorization':'Bearer alice'},json={'move':'e5f7','fen':FEN,'request_id':'one','active_seconds':-1})
    assert response.status_code==422
    assert service.load('learn','alice')['exercise']['attempts']==0

def test_failure_hints_and_clock_do_not_produce_independent_mastery(isolated):
    s=state();ex=s['exercise'];ex.update(opportunities=1,achieved=True,hints=1,recognition_seconds=4)
    service.finish(s,True)
    m=mastery.estimate('alice','fork',2)
    assert m['estimate']<50 and not m['ready'] and m['fluency'] is None
    assert s['challenge']==0

@pytest.mark.parametrize('black',[False,True])
def test_real_move_and_reply_both_colors(isolated,black):
    s=state()
    if black:
        s['exercise'].update(fen=chess.Board(FEN).mirror().fen(),initial_fen=chess.Board(FEN).mirror().fen(),player_color='b')
    out=service.move(s,'e4f2' if black else 'e5f7',s['exercise']['fen'],'real')
    assert out['exercise']['achieved']
    assert chess.Board(out['exercise']['fen']).is_valid()
    assert chess.Board(out['exercise']['fen']).turn== (not black)

@pytest.mark.parametrize('kind',['fork','pin','mate','safety','development','endgame','tactics','conversion','checks'])
def test_live_engine_demo_is_legal_and_skill_valid(isolated,kind):
    out=service.start('alice',kind);ex=out['exercise']
    board=chess.Board(ex['fen']);assert board.is_valid()
    for frame in ex['demo_frames']:
        assert chess.Board(frame['fen']).is_valid()
    first=ex['demo_frames'][0]
    move=chess.Move.from_uci(first['move']['uci'])
    assert base.theme_matches(board,move,kind)
    assert service.start('alice',kind)['id']==out['id']

def test_live_level_three_fork_has_engine_verified_preparation(isolated):
    s=state();s['level']=3
    service.generate(s)
    ex=s['exercise'];assert len(chess.Board(ex['fen']).piece_map()) >= 12
    assert ex['distance']>=2


def test_level_four_is_a_complete_skill_focused_game(isolated):
    s=state();s['level']=4
    service.generate(s);ex=s['exercise']
    assert ex['initial_fen']==chess.Board().fen()
    assert ex['fen']==chess.Board().fen()
    assert ex['mode']=='full_game' and not ex['complete']
    assert ex['skill_successes']==0 and ex['missed_opportunities']==0


def test_level_four_does_not_finish_after_a_short_skill_sequence(isolated,engine):
    s=state();s['level']=4;service.generate(s)
    out=service.move(s,'e2e4',s['exercise']['fen'],'full-game-first')
    assert out['exercise']['mode']=='full_game'
    assert not out['exercise']['complete']
    assert len(out['exercise']['move_history'])==2
