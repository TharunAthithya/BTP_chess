import json
import threading
from unittest.mock import patch

import chess
import chess.engine
import pytest
import database
from training import improve_service as service


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path / 'improve.db')
    database.create_database()
    service.setup()


def state(fen='4k3/8/8/8/8/8/4P3/4K3 w - - 0 1'):
    return {'id':'s','user_id':'alice','weakness':{'key':'x','name':'Basic Calculation'},'difficulty':1,'stage':'LEARN','results':[], 'exercise':{'id':'p','fen':fen,'initial_fen':fen,'player_color':'w' if ' w ' in fen else 'b','complete':False,'attempts':0,'hints':0,'revealed':False,'plies':0,'responses':{},'messages':[]}}


class Engine:
    def analyse(self, board, limit, **kwargs):
        return {'score':chess.engine.PovScore(chess.engine.Cp(0),board.turn),'pv':[next(iter(board.legal_moves))] if not board.is_game_over() else []}


@pytest.fixture
def engine():
    from contextlib import contextmanager
    @contextmanager
    def managed(): yield Engine()
    with patch.object(service,'managed_engine',managed): yield


def test_no_dummy_weaknesses(isolated_db):
    assert service.profile('new-player') == []


def test_existing_profile_is_used_without_invented_counts(isolated_db):
    database.insert('player_profiles',{'user_id':'alice','games_played':3,'weaknesses':json.dumps(['Middlegame Tactical Blunders'])})
    rows=service.profile('alice')
    assert len(rows)==1 and rows[0]['name']=='Middlegame Tactical Blunders'
    assert rows[0]['occurrences'] is None and rows[0]['practice_count']==0
    assert service.profile('bob')==[]


@pytest.mark.parametrize('fen,move',[('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1','e2e4'),('4k3/4p3/8/8/8/8/8/4K3 b - - 0 1','e7e5')])
def test_both_colors_and_idempotency(isolated_db,engine,fen,move):
    s=state(fen);service.save(s)
    out=service.attempt(s,move,fen,'request')
    assert out['exercise']['complete'] and len(out['results'])==1
    assert out['results'][0]['outcome']=='independent'
    service.attempt(s,move,fen,'request')
    assert len(service.load('s','alice')['results'])==1
    with pytest.raises(ValueError):service.load('s','bob')


def test_illegal_and_stale_moves_do_not_modify_state(isolated_db,engine):
    s=state();fen=s['exercise']['fen']
    with pytest.raises(ValueError):service.attempt(s,'e2e5',fen,'bad')
    with pytest.raises(ValueError):service.attempt(s,'e2e4','stale','bad2')
    assert s['exercise']['attempts']==0


def test_multimove_sequence_accepts_second_player_move(isolated_db,engine):
    s=state();s['stage']='CALCULATE';s['difficulty']=2;fen=s['exercise']['fen']
    out=service.attempt(s,'e2e4',fen,'first')
    assert not out['exercise']['complete']
    board=chess.Board(out['exercise']['fen']);assert board.turn==chess.WHITE
    service.attempt(s,next(iter(board.legal_moves)).uci(),board.fen(),'second')
    assert s['exercise']['complete'] and s['exercise']['plies']==2


def test_three_solves_do_not_replace_mastery_evidence(isolated_db, engine):
    s = state()
    s['stage'] = 'RECOGNIZE'
    s['results'] = [
        {'outcome': 'independent', 'stage': 'RECOGNIZE'},
        {'outcome': 'independent', 'stage': 'RECOGNIZE'},
    ]
    service.attempt(s, 'e2e4', s['exercise']['fen'], 'third-solve')
    assert s['stage'] == 'RECOGNIZE'
    assert s['difficulty'] == 1


def test_hints_are_assisted_and_solution_is_not_public(isolated_db,engine):
    s=state();s['exercise']['hints']=1
    out=service.attempt(s,'e2e4',s['exercise']['fen'],'r')
    assert out['results'][0]['outcome']=='assisted'
    assert 'responses' not in out['exercise'] and 'user_id' not in out


def test_suggestions_distinguish_attack_defense():
    s=state();s['weakness']['name']='Prevent Knight Forks'
    assert 'opponent' in service.suggestions(s)[0]
    s['weakness']['name']='Missed Knight Fork'
    assert 'my knight' in service.suggestions(s)[0]


def test_canonical_ignores_move_counters():
    a=chess.Board();b=chess.Board();b.fullmove_number=25
    assert service.canonical(a)==service.canonical(b)


def test_generated_candidates_valid_and_both_colors():
    boards=list(service.candidates('mate',1))
    assert boards and all(b.is_valid() for b in boards)
    assert {b.turn for b in boards}=={True,False}


def test_real_engine_fresh_fork(isolated_db):
    s=state();s['weakness']['name']='Missed Knight Fork';s['seen']=[]
    service.new_exercise(s)
    board=chess.Board(s['exercise']['fen'])
    assert board.is_valid()
    first=service.canonical(board);service.save(s)
    service.new_exercise(s)
    assert service.canonical(chess.Board(s['exercise']['fen']))!=first
    board=chess.Board(s['exercise']['fen'])
    with service.managed_engine() as real_engine:
        best=real_engine.analyse(board,chess.engine.Limit(time=.4,depth=16))['pv'][0]
    result=service.attempt(s,best.uci(),board.fen(),'real-engine-move')
    assert result['exercise']['complete'] and result['results'][-1]['outcome']=='independent'


def test_game_evidence_requires_player_identity_and_matching_motif():
    fen='6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1'
    review={'player_color':'white','moves_analysis':[{'fen_before':fen,'best_move':'Ra8#','classification':'blunder','move_number':20}]}
    game={'id':7,'played_at':'2026-09-30','review_response':json.dumps(review)}
    assert service.linked_position([game],'mate')['game_id']==7
    assert service.linked_position([game],'fork') is None
    review['player_color']='black';game['review_response']=json.dumps(review)
    assert service.linked_position([game],'mate') is None
    del review['player_color'];game['review_response']=json.dumps(review)
    assert service.linked_position([game],'mate') is None


def test_progressive_coach_keeps_board_and_counts_help(isolated_db,engine,monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    s=state();s['weakness']['name']='Missed Knight Fork';fen=s['exercise']['fen']
    service.chat(s,'Give me a progressive hint.')
    assert s['exercise']['fen']==fen and s['exercise']['hints']==1
    assert 'knight' in s['exercise']['messages'][-1]['content']
    service.chat(s,'Show the solution',True)
    assert s['exercise']['revealed'] and s['exercise']['fen']==fen
    assert service.attempt(s,'e2e4',fen,'after-reveal')['results'][0]['outcome']=='reviewed'


def test_new_exercise_requires_the_selected_skill(isolated_db, engine):
    s = state('4k3/8/8/8/8/8/4P3/4K3 w - - 0 1')
    s['weakness']['name'] = 'Basic Calculation'
    s['exercise']['requires_target_skill'] = True
    result = service.attempt(s, 'e2e4', s['exercise']['fen'], 'off-theme')
    assert not result['exercise']['complete']
    assert result['exercise']['fen'] == s['exercise']['initial_fen']
    assert 'does not address today' in result['exercise']['feedback']


def test_concept_guide_explains_weakness_and_actions():
    guide = service.concept_guide('Missed Knight Fork')
    assert 'two valuable pieces' in guide['meaning']
    assert len(guide['steps']) == 3
    assert 'knight' in guide['habit'].lower()


def test_supported_weakness_trains_through_learn_until_foundation_is_earned(isolated_db, monkeypatch):
    """Not yet learned: every Learn step in the shared session; older 7-step sessions are ignored."""
    from training import learn_service, tier_progress
    weakness = {'key': 'x', 'name': 'Missed Knight Fork'}
    legacy = state(); legacy['weakness'] = weakness; legacy['exercise']['complete'] = True
    service.save(legacy)
    monkeypatch.setattr(service, 'profile', lambda _user: [weakness])
    monkeypatch.setattr(learn_service, 'start', lambda user, skill: {'id': 'shared', 'skill': skill, 'level': 1})
    monkeypatch.setattr(tier_progress, 'summary', lambda user, skill: [{'completed': False}, {'completed': False}, {'completed': False}])
    result = service.start('alice', 'x')
    assert result['id'] == 'shared' and result['skill'] == 'fork'
    assert result['source'] == 'improve_adaptive' and result['weakness']['key'] == 'x'


def test_learned_skill_skips_understand_with_a_remediation_session(isolated_db, monkeypatch):
    from training import learn_service, tier_progress
    weakness = {'key': 'x', 'name': 'Missed Knight Fork', 'evidence': {'move_number': 23, 'best_move': 'Nf6+', 'player_move': 'Qd2'}}
    monkeypatch.setattr(service, 'profile', lambda _user: [weakness])
    monkeypatch.setattr(learn_service, 'start', lambda user, skill: {'id': 'shared'})
    monkeypatch.setattr(learn_service, 'load', lambda sid, user: {'id': 'shared', 'user_id': user, 'source': 'learn', 'version': 2,
                                                                  'skill': 'fork', 'level': 4, 'results': [{'outcome': 'independent'}],
                                                                  'weakness': {'key': 'curriculum:2:fork'}, 'seen': []})
    monkeypatch.setattr(tier_progress, 'summary', lambda user, skill: [{'completed': True}, {'completed': False}, {'completed': False}])
    generated = []
    monkeypatch.setattr(learn_service, 'generate', lambda st: generated.append(st) or st.update(exercise={'id': 'board', 'phase': 'practice'}))
    monkeypatch.setattr(learn_service, 'public', lambda st: {'id': st['id'], 'level': st['level'], 'review_mode': st.get('review_mode')})
    first = service.start('alice', 'x')
    assert first['level'] == 2 and first['review_mode'] == 'remediation' and first['id'] != 'shared'
    saved = generated[0]
    assert saved['results'] == [] and saved['weakness']['key'] == 'remediation:x'
    assert saved['weakness']['evidence']['best_move'] == 'Nf6+'
    again = service.start('alice', 'x')
    assert again['id'] == first['id'] and len(generated) == 1


def test_prove_starts_as_standard_full_game(isolated_db, monkeypatch):
    s = state(); s['stage'] = 'PROVE'; s['weakness']['name'] = 'Basic Calculation'
    monkeypatch.setattr('services.adaptive_strength.get_strength_profile',
                        lambda _user: {'bot_target_rating': 1250})
    service.new_prove_game(s)
    assert s['exercise']['mode'] == 'full_game'
    assert s['exercise']['fen'] == chess.Board().fen()
    assert s['exercise']['initial_fen'] == chess.Board().fen()
    assert not s['exercise']['complete']
    assert 'bot_rating' not in service.public(s)['exercise']


def test_prove_without_opportunity_does_not_create_mastery(isolated_db, monkeypatch):
    s = state(); s['stage'] = 'PROVE'; s['weakness']['name'] = 'Basic Calculation'
    monkeypatch.setattr('services.adaptive_strength.get_strength_profile',
                        lambda _user: {'bot_target_rating': 1250})
    service.new_prove_game(s)
    service.finish_prove_game(s, chess.Board(s['exercise']['fen']), chess.WHITE)
    assert s['results'][-1]['outcome'] == 'no_opportunity'
    from training import skill_mastery
    assert skill_mastery.estimate('alice', 'tactics', 4)['opportunities'] == 0


def test_prove_continues_after_player_and_bot_move(isolated_db, engine, monkeypatch):
    s = state(); s['stage'] = 'PROVE'; s['weakness']['name'] = 'Basic Calculation'
    monkeypatch.setattr('services.adaptive_strength.get_strength_profile',
                        lambda _user: {'bot_target_rating': 1250})
    service.new_prove_game(s)
    result = service.attempt(s, 'e2e4', s['exercise']['fen'], 'prove-first')
    assert not result['exercise']['complete']
    assert len(result['exercise']['move_history']) == 2
    assert chess.Board(result['exercise']['fen']).turn == chess.WHITE
