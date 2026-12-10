import chess
import pytest
from services import engine_cache as cache

FEN = chess.STARTING_FEN
VALID = {'best_move': 'e4', 'candidate_moves': [{'move_san': 'e4', 'evaluation_cp': 20}], 'evaluation_cp': 20}

@pytest.mark.parametrize('cached', [{'eval': 0.5}, {}, {'best_move': 'e5', 'candidate_moves': [{'move_san': 'e5', 'evaluation_cp': 0}]}, {'best_move': 'e4', 'candidate_moves': []}])
def test_incomplete_or_illegal_cache_is_repaired(monkeypatch, cached):
    stored = []
    monkeypatch.setattr(cache, 'get_cached_engine_analysis', lambda *a: cached)
    monkeypatch.setattr(cache, 'run_stockfish_multipv_analysis', lambda *a, **kw: VALID)
    monkeypatch.setattr(cache, 'store_engine_analysis', lambda *a, **kw: stored.append(a[1]))
    assert cache.get_or_analyze_position(FEN) == VALID
    assert stored == [VALID]

def test_legal_cache_avoids_engine(monkeypatch):
    monkeypatch.setattr(cache, 'get_cached_engine_analysis', lambda *a: VALID)
    monkeypatch.setattr(cache, 'run_stockfish_multipv_analysis', lambda *a, **kw: pytest.fail('unneeded search'))
    assert cache.get_or_analyze_position(FEN) == VALID

def test_bad_engine_output_not_cached(monkeypatch):
    monkeypatch.setattr(cache, 'get_cached_engine_analysis', lambda *a: None)
    monkeypatch.setattr(cache, 'run_stockfish_multipv_analysis', lambda *a, **kw: {'eval': 0.5})
    monkeypatch.setattr(cache, 'store_engine_analysis', lambda *a, **kw: pytest.fail('bad output cached'))
    with pytest.raises(RuntimeError):
        cache.get_or_analyze_position(FEN)
