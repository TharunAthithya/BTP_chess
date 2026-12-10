import json
import chess
import chess.engine
import pytest
from training import skill_tutor as T

FEN = '3r3k/8/8/4N3/8/8/8/6K1 w - - 0 1'   # Nf7+ forks the king on h8 and the rook on d8


class Engine:
    """Deterministic stand-in: the fork is always best; other moves lose 2 pawns."""
    def analyse(self, board, limit, multipv=1, **kw):
        fork = chess.Move.from_uci('e5f7')
        first = fork if fork in board.legal_moves else next(iter(board.legal_moves))
        return [{'pv': [first], 'score': chess.engine.PovScore(chess.engine.Cp(0 if board.turn else -200), chess.WHITE)}]


def analyze(engine, board, multipv=1):
    return engine.analyse(board, None, multipv=multipv)


def state(**ex):
    return {'skill': 'fork', 'level': 2, 'user_id': 'u',
            'exercise': {'fen': FEN, 'player_color': 'w', 'phase': 'practice', 'complete': False, 'hints': 0, 'messages': [], **ex}}


@pytest.mark.parametrize('question,intent', [
    ('What is a fork?', 'concept'),
    ('What move should I play?', 'solution'),
    ('Can you give me a clue?', 'hint'),
    ('Is Nf7+ good here?', 'move_check'),
    ('Why was my move Nd7 bad?', 'my_move'),
    ('Which of my pieces are in danger?', 'position'),
    ('How many boards until this stage is complete?', 'progress'),
    ('tell me a joke', 'off_topic'),
])
def test_rules_understand_common_questions(question, intent):
    assert T.heuristic_intent(question, chess.Board(FEN)) == intent


def test_check_rejects_leaks_and_invented_squares():
    board = chess.Board(FEN)
    forbidden = T.forbidden_tokens(board, chess.Move.from_uci('e5f7'))
    assert T.check('Try Nf7+ now.', {'e5'}, forbidden).startswith('reveals the answer')
    assert T.check('Jump to f7.', {'e5', 'f7'}, forbidden).startswith('reveals the answer')
    assert T.check('Your knight on e5 looks at a2.', {'e5'}, set()).startswith('mentions squares')
    assert T.check('Your knight on e5 is active.', {'e5'}, forbidden) is None


def test_concept_question_is_free_and_never_reveals():
    answer, effects, understood = T.respond(state(), 'What is a fork?', Engine(), analyze)
    assert understood['intent'] == 'concept'
    assert effects == {'hint': False, 'revealed': False, 'nudge': False, 'rings': None}
    assert 'f7' not in answer.lower()


def test_model_draft_that_leaks_the_answer_is_replaced(monkeypatch):
    def fake(prompt, schema=None, **kw):
        if schema:
            return json.dumps({'intent': 'position', 'restated': 'What is happening on the board?', 'moves': []})
        return 'Play Nf7+ and win the rook.'
    monkeypatch.setattr(T, '_generate', fake)
    answer, effects, understood = T.respond(state(), 'What is going on here?', Engine(), analyze)
    assert understood['intent'] == 'position' and not effects['hint']
    assert 'nf7' not in answer.lower() and 'f7' not in answer.lower()


def test_model_answer_is_used_when_it_follows_the_rules(monkeypatch):
    def fake(prompt, schema=None, **kw):
        if schema:
            return json.dumps({'intent': 'concept', 'restated': 'How does a fork work?', 'moves': []})
        assert 'How does a fork work?' in prompt and 'habit' in prompt
        return 'A fork is one piece attacking two targets, so your opponent can only save one.'
    monkeypatch.setattr(T, '_generate', fake)
    answer, _, _ = T.respond(state(), 'how do forks work', Engine(), analyze)
    assert answer.startswith('A fork is one piece')


def test_checking_your_own_idea_is_always_free():
    answer, effects, understood = T.respond(state(), 'Is Nf7+ good?', Engine(), analyze)
    assert understood['intent'] == 'move_check' and not effects['hint'] and not effects['revealed']
    assert 'nf7' in answer.lower()
    answer, effects, _ = T.respond(state(), 'What about Kg2?', Engine(), analyze)
    assert not effects['hint']
    assert 'kg2' in answer.lower() and 'f7' not in answer.lower()


def test_model_cannot_invent_moves_that_are_not_on_the_board(monkeypatch):
    monkeypatch.setattr(T, '_generate', lambda prompt, schema=None, **kw:
                        json.dumps({'intent': 'move_check', 'restated': 'Is Qh5 good?', 'moves': ['Qh5']}) if schema else None)
    _, effects, understood = T.respond(state(), 'Is Qh5 good?', Engine(), analyze)
    assert understood['intent'] == 'position' and understood['moves'] == [] and not effects['hint']


def test_hint_escalates_from_idea_to_the_piece():
    _, first, _ = T.respond(state(nudges=0), 'Give me a clue', Engine(), analyze)
    assert first['nudge'] and not first['hint'] and first['rings'] is None
    answer, second, _ = T.respond(state(nudges=1), 'Another clue please', Engine(), analyze)
    assert second['nudge'] and not second['hint']
    assert second['rings'] == ['e5'] and 'knight' in answer.lower() and 'f7' not in answer.lower()


def test_what_to_look_for_is_a_free_clue_not_move_help():
    _, effects, understood = T.respond(state(), 'What should I look for in this position?', Engine(), analyze)
    assert understood['intent'] == 'hint' and not effects['hint'] and not effects['revealed']


def test_only_showing_the_move_makes_the_board_guided():
    answer, effects, understood = T.respond(state(), 'Just tell me the move', Engine(), analyze)
    assert understood['intent'] == 'solution'
    assert effects['hint'] and effects['revealed'] and 'nf7+' in answer.lower()


def test_finished_board_explains_freely():
    answer, effects, _ = T.respond(state(complete=True), 'What move should I play?', Engine(), analyze)
    assert not effects['hint'] and not effects['revealed']
