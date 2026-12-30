import chess
import chess.engine
from training.learn_explain import describe, explain


def fake_analyze(lines):
    calls = iter(lines)
    def analyze(engine, board, multipv=1):
        pv, cp = next(calls)
        return [{'pv': [chess.Move.from_uci(u) for u in pv], 'score': chess.engine.PovScore(chess.engine.Cp(cp), chess.WHITE)}]
    return analyze


def test_explain_replays_played_moves_then_engine_line():
    start = chess.Board('r3k3/8/8/3N4/8/8/7P/4K3 w - - 0 1')
    b = start.copy()
    played = [describe(b, chess.Move.from_uci('d5c7'), chess.WHITE, 'Knight forks'),
              describe(b, chess.Move.from_uci('e8d7'), chess.WHITE),
              describe(b, chess.Move.from_uci('c7a8'), chess.WHITE)]
    result = explain(None, fake_analyze([(['d7c6'], 0), ([], 520)]), start.fen(), played, b.fen(), chess.WHITE)
    frames = result['frames']
    assert [f['san'] for f in frames] == ['Nc7+', 'Kd7', 'Nxa8', 'Kc6']
    assert [f['by'] for f in frames] == ['you', 'opponent', 'you', 'opponent']
    assert frames[0]['key'] and 'with check' in frames[0]['note'] and 'knight forks idea' in frames[0]['note']
    assert 'capturing the rook' in frames[2]['note']
    assert result['start_fen'] == start.fen()
    assert result['summary'] == 'You win 5 points worth of pieces. You are ahead by about 5.2 pawns.'


def test_explain_reports_mate_and_forced_replies():
    board = chess.Board('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1')
    played = [describe(board.copy(), chess.Move.from_uci('a1a8'), chess.WHITE, 'Mating patterns')]
    result = explain(None, fake_analyze([]), board.fen(), played, played[0]['fen'], chess.WHITE)
    assert len(result['frames']) == 1 and result['frames'][0]['note'].startswith('You play Ra8#. Checkmate.')
    assert result['summary'] == 'It ends in checkmate.'
    forced = chess.Board('7k/8/6K1/8/8/8/8/R7 b - - 0 1')
    assert 'the only legal move' in describe(forced, chess.Move.from_uci('h8g8'), chess.WHITE)['note']
