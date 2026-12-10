import pytest
from services.engine_cache import (
    generate_engine_hash_key,
    get_cached_engine_analysis,
    store_engine_analysis,
    ENGINE_VERSION,
    DEFAULT_DEPTH,
    DEFAULT_MULTIPV
)
from services.general_cache import (
    generate_general_hash_key,
    get_cached_general_explanation,
    store_general_explanation,
    PROMPT_VERSION
)
from services.personalized_cache import (
    generate_personalized_hash_key,
    get_cached_personalized_explanation,
    store_personalized_explanation,
    PERSONALIZATION_VERSION
)
import database

@pytest.fixture(autouse=True)
def cache_test_database(isolated_db):
    # Cache fixtures must never overwrite analysis used by the running application.
    yield isolated_db


def test_a_engine_cache_hit():
    """TEST A: Same position + same engine configuration -> cache HIT."""
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    
    # Store
    store_engine_analysis(fen, {"eval": 0.5})
    
    # Retrieve
    cached = get_cached_engine_analysis(fen)
    assert cached is not None
    assert cached["eval"] == 0.5


def test_b_engine_cache_different_position_same_move():
    """TEST B: Different position + same move notation -> cache MISS."""
    fen1 = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    fen2 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
    
    # Store under fen1
    store_engine_analysis(fen1, {"eval": 0.5})
    
    # Trying to reuse it for fen2 should miss because fen is strictly different
    cached = get_cached_engine_analysis(fen2)
    assert cached is None


def test_c_engine_cache_changed_config():
    """TEST C: Changed engine configuration/version -> old result not reused."""
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    
    store_engine_analysis(fen, {"eval": 0.5}, depth=15)
    
    # Changing depth to 20 should cause a miss
    cached = get_cached_engine_analysis(fen, depth=20)
    assert cached is None


def test_d_general_cache_hit():
    """TEST D: Same general explanation context -> general cache HIT."""
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    store_general_explanation(
        fen, "e4", "d4", 50, {"text": "Good move"}
    )
    
    cached = get_cached_general_explanation(
        fen, "e4", "d4", 50
    )
    assert cached is not None
    assert cached["text"] == "Good move"


def test_e_general_cache_changed_version():
    """TEST E: Changed explanation/prompt version -> stale explanation not reused."""
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    # Store with v1
    store_general_explanation(
        fen, "e4", "d4", 50, {"text": "Good move"}, version="v1"
    )
    
    # Try fetching with v2
    cached = get_cached_general_explanation(
        fen, "e4", "d4", 50, version="v2"
    )
    assert cached is None


def test_f_personalized_cache_user_isolation():
    """TEST F: User A personalized explanation -> cannot be returned to User B."""
    general_key = "gen_123"
    
    store_personalized_explanation(
        general_key, "aggressive", "beginner", "user_A", {"feedback": "Good job User A"}
    )
    
    # User B should miss
    cached = get_cached_personalized_explanation(
        general_key, "aggressive", "beginner", "user_B"
    )
    assert cached is None


def test_g_play_learn_reuse():
    """TEST G: Play-generated engine analysis -> can be retrieved later by Learn."""
    fen = "rnbqkbnr/pppppppp/8/8/2B5/8/PPPPPPPP/RNBQK1NR b KQkq - 1 1"
    # User playing a game evaluates the board position
    store_engine_analysis(fen, {"eval": 1.2, "pv": ["e5", "Nf3"]})
    
    # Later in Learn mode, reviewing the game, the exact fen should hit the cache!
    cached = get_cached_engine_analysis(fen)
    assert cached is not None
    assert cached["pv"] == ["e5", "Nf3"]
