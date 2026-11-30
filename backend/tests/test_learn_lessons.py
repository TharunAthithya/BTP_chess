import time
import uuid
import sys
from types import SimpleNamespace
import chess
import pytest
import database
from training import learn_service as service, improve_service as base
from training.learn_lessons import lesson

EXAMPLES = {
    'fork': ('3r3k/8/8/4N3/8/8/8/6K1 w - - 0 1', 'e5f7'),
    'pin': ('4k3/4n3/8/8/8/8/8/R6K w - - 0 1', 'a1e1'),
    'mate': ('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1', 'a1a8'),
    'safety': ('3r4/7k/8/8/3Q4/8/8/6K1 w - - 0 1', 'd4c4'),
    'development': (chess.STARTING_FEN, 'g1f3'),
}


def sample(kind='fork', black=False):
    fen, uci = EXAMPLES[kind]
    before = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    if black:
        before = before.mirror()
        move = chess.Move(chess.square_mirror(move.from_square), chess.square_mirror(move.to_square))
    assert before.is_valid() and move in before.legal_moves
    assert base.theme_matches(before, move, kind)
    after = before.copy(); after.push(move)
    return {'id': str(uuid.uuid4()), 'source': 'learn', 'skill': kind, 'level': 1, 'user_id': 'studio-test',
            'weakness': {'key': 'learn:'+kind, 'name': service.SKILLS[kind]['name']}, 'results': [], 'seen': [],
            'exercise': {'id': str(uuid.uuid4()), 'fen': before.fen(), 'initial_fen': before.fen(),
                         'player_color': 'w' if before.turn else 'b', 'phase': 'demo', 'complete': False,
                         'attempts': 0, 'hints': 0, 'revealed': False, 'plies': 0, 'achieved': False,
                         'mistakes': 0, 'opportunities': 0, 'responses': {}, 'messages': [], 'feedback': '',
                         'family': 'test-example', 'started_at': time.time(), 'demo_index': -1,
                         'demo_frames': [{'fen': after.fen(), 'text': 'Legacy demo', 'rings': [],
                                          'move': {'from': chess.square_name(move.from_square), 'to': chess.square_name(move.to_square)}}]}}


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'DB_PATH', tmp_path/'lesson.db')
    database.create_database(); base.setup()


@pytest.mark.parametrize('kind', EXAMPLES)
@pytest.mark.parametrize('black', [False, True])
def test_grounded_teaching_for_all_skills_and_colors(isolated, kind, black):
    state = sample(kind, black)
    teaching = lesson(state)
    assert len(teaching['steps']) == 4
    assert teaching['steps'][0]['fen'] == state['exercise']['initial_fen']
    assert teaching['steps'][1]['fen'] == state['exercise']['demo_frames'][0]['fen']
    assert all(chess.Board(step['fen']).is_valid() for step in teaching['steps'])
    assert all(step['text'] and step['title'] for step in teaching['steps'])
    assert 'correct' not in service.public(state)['exercise']['lesson']
    if kind == 'pin':
        assert 'illegal' in teaching['steps'][2]['text']
        assert teaching['steps'][1]['arrows']


def test_progress_resume_check_and_fresh_practice(isolated, monkeypatch):
    state = sample()
    eid = state['exercise']['id']
    with pytest.raises(ValueError): service.action(state, 'practice', eid)
    with pytest.raises(ValueError): service.action(state, 'lesson_answer', eid, 'double')
    service.action(state, 'lesson_next', eid)
    restored = service.load(state['id'], state['user_id'])
    assert lesson(restored)['index'] == 1
    service.action(state, 'lesson_next', eid)
    service.action(state, 'lesson_next', eid)
    service.action(state, 'lesson_answer', eid, 'jump')
    assert not lesson(state)['passed'] and 'why' in lesson(state)['feedback']
    service.action(state, 'lesson_answer', eid, 'double')
    assert lesson(state)['passed'] and not state['results']
    def fresh(s):
        s['exercise'] = sample(black=True)['exercise']
        s['exercise']['phase'] = 'practice'
    monkeypatch.setattr(service, 'generate', fresh)
    result = service.action(state, 'practice', eid)
    assert result['level'] == 2 and result['exercise']['id'] != eid
    assert 'lesson' not in result['exercise'] and 'demo_frames' not in result['exercise']
    with pytest.raises(ValueError): service.action(state, 'lesson_next', eid)


def test_replay_and_improve_are_separate(isolated):
    state = sample('pin'); eid = state['exercise']['id']
    service.action(state, 'lesson_next', eid)
    service.action(state, 'lesson_reset', eid)
    assert lesson(state)['index'] == 0 and not lesson(state)['passed']
    state['source'] = 'improve_adaptive'
    assert 'lesson' not in service.public(state)['exercise']
    with pytest.raises(ValueError): service.action(state, 'lesson_next', eid)


@pytest.mark.parametrize('unavailable', [False, True])
def test_lesson_chat_uses_displayed_board_without_scoring(isolated, monkeypatch, unavailable):
    from training import skill_tutor
    state = sample('pin'); eid = state['exercise']['id']
    service.action(state, 'lesson_next', eid)
    displayed = lesson(state)['steps'][1]['fen']
    seen = []
    original = skill_tutor.board_facts
    def facts(board, player):
        seen.append(board.fen())
        return original(board, player)
    monkeypatch.setattr(skill_tutor, 'board_facts', facts)
    monkeypatch.setattr(skill_tutor, '_generate', lambda prompt, schema=None, **kw: None if unavailable or schema else 'The pinned piece cannot move without exposing its king.')
    service.action(state, 'lesson_chat', eid, 'Why can it not move?')
    reply = state['exercise']['messages'][-1]
    assert seen == [displayed]
    assert reply['role'] == 'assistant' and reply['content']
    assert (reply['content'] == 'The pinned piece cannot move without exposing its king.') != unavailable
    assert state['exercise']['hints'] == 0 and state['results'] == []
    assert lesson(state)['index'] == 1


def test_failed_practice_generation_can_resume_completed_lesson(isolated, monkeypatch):
    state = sample(); eid = state['exercise']['id']
    for _ in range(3): service.action(state, 'lesson_next', eid)
    service.action(state, 'lesson_answer', eid, 'double')
    def fail(s): raise ValueError('No fresh position found')
    monkeypatch.setattr(service, 'generate', fail)
    with pytest.raises(ValueError): service.action(state, 'practice', eid)
    restored = service.load(state['id'], state['user_id'])
    assert restored['level'] == 1 and lesson(restored)['passed']
