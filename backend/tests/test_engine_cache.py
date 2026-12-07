from unittest.mock import patch

import pytest

from services import engine_cache


@pytest.fixture
def test_fen():
    return "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture
def sample_eval_data():
    return {
        "evaluation_cp": 25,
        "win_probability": 0.5144,
        "search_depth": 5,
        "multipv": 3,
        "best_move": "e4",
        "best_move_uci": "e2e4",
        "candidate_moves": [{"move_san": "e4", "evaluation_cp": 25}],
        "principal_variations": []
    }


def test_engine_cache_miss_then_store(isolated_db, test_fen, sample_eval_data):
    """
    First request should miss the cache, run Stockfish,
    store the result, and return the evaluation.
    """
    with patch(
        "services.engine_cache.run_stockfish_multipv_analysis",
        return_value=sample_eval_data
    ) as mock_stockfish:

        result = engine_cache.get_or_analyze_position(
            test_fen,
            depth=5,
            multipv=3
        )

        assert result == sample_eval_data
        mock_stockfish.assert_called_once()


def test_engine_cache_hit_does_not_run_stockfish(isolated_db, test_fen, sample_eval_data):
    """
    Once the result is cached, the second request should return
    the cached result without running Stockfish again.
    """
    with patch(
        "services.engine_cache.run_stockfish_multipv_analysis",
        return_value=sample_eval_data
    ) as mock_stockfish:

        first_result = engine_cache.get_or_analyze_position(
            test_fen,
            depth=5,
            multipv=3
        )

        second_result = engine_cache.get_or_analyze_position(
            test_fen,
            depth=5,
            multipv=3
        )

        assert first_result == sample_eval_data
        assert second_result == sample_eval_data

        assert mock_stockfish.call_count == 1
