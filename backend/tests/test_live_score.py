"""The live evaluation bar's score: White's side, mates included, and only when asked for."""
from types import SimpleNamespace

import chess
import chess.engine

from analysis.ai_move import score_for_white


class Engine:
    options = {'UCI_LimitStrength': None, 'Skill Level': None}

    def __init__(self, score=None):
        self.score, self.settings = score, None

    def configure(self, settings):
        self.settings = settings

    def analyse(self, board, limit):
        return {'score': chess.engine.PovScore(self.score, board.turn)}


def test_score_is_whites_and_uses_full_strength():
    engine = Engine(chess.engine.Cp(150))
    black_to_move = chess.Board('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1')
    assert score_for_white(engine, black_to_move) == -150
    assert engine.settings == {'UCI_LimitStrength': False, 'Skill Level': 20}
    assert score_for_white(Engine(chess.engine.Mate(2)), chess.Board()) == 19900


def test_finished_games_need_no_engine():
    mated = chess.Board('rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3')
    assert score_for_white(SimpleNamespace(), mated) == -20000
    assert score_for_white(SimpleNamespace(), chess.Board('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1')) == 0


def test_score_is_only_sent_when_requested(signed_in):
    client, _ = signed_in('BarPlayer')
    start = chess.Board(); start.push_san('e4')
    assert client.post('/api/ai/move', json={'fen': start.fen()}).json()['white_score'] is None
    score = client.post('/api/ai/move', json={'fen': start.fen(), 'evaluate': True}).json()['white_score']
    assert isinstance(score, int) and abs(score) < 600
