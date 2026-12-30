import json
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

import database
from services.mentor_telemetry import measured

# Setup logging
logger = logging.getLogger("chess_coach_general_cache")

# TTL Configuration
GENERAL_CACHE_TTL_DAYS = 365
PROMPT_VERSION = "v2"  # v2: short, plain wording; older cached text is ignored


def generate_general_hash_key(
    fen: str,
    played_move: str,
    best_move: str,
    evaluation_difference: int,
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PROMPT_VERSION
) -> str:
    """
    Generates a SHA256 key using FEN + Played Move + Best Move + Evaluation Difference + Difficulty + Language + Version.
    Completely user-independent.
    """
    raw = f"{fen.strip()}_{played_move.strip()}_{best_move.strip()}_{evaluation_difference}_{difficulty.lower()}_{language.lower()}_{version.lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@measured("general_cache", cache=True)
def get_cached_general_explanation(
    fen: str,
    played_move: str,
    best_move: str,
    evaluation_difference: int,
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PROMPT_VERSION
) -> Optional[Dict[str, Any]]:
    """
    Checks Level 2 General Explanation Cache for an unexpired explanation.
    If hit: updates hit count/last_used, logs GENERAL CACHE HIT, and returns response dict.
    If miss: logs GENERAL CACHE MISS and returns None.
    """
    hash_key = generate_general_hash_key(
        fen, played_move, best_move, evaluation_difference, difficulty, language, version
    )
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    query = """
        SELECT hash_key, response, hit_count 
        FROM general_cache 
        WHERE hash_key = ? AND expires_at > ?
    """
    row = database.query_one(query, (hash_key, now_str))

    if row:
        logger.info(f"GENERAL CACHE HIT - Hash: {hash_key[:8]}")
        new_hits = (row.get("hit_count") or 0) + 1
        database.update(
            "general_cache",
            {"hit_count": new_hits, "last_used": now_str},
            "hash_key = ?",
            (hash_key,)
        )
        try:
            return json.loads(row["response"])
        except Exception as e:
            logger.error(f"Failed to parse cached general response for hash {hash_key[:8]}: {e}")
            return None

    logger.info(f"GENERAL CACHE MISS - Hash: {hash_key[:8]}")
    return None


def store_general_explanation(
    fen: str,
    played_move: str,
    best_move: str,
    evaluation_difference: int,
    response_data: Dict[str, Any],
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PROMPT_VERSION
) -> str:
    """
    Stores structured Stage 1 user-independent explanation into general_cache table
    with 365 days TTL. Logs GENERAL CACHE STORE.
    """
    hash_key = generate_general_hash_key(
        fen, played_move, best_move, evaluation_difference, difficulty, language, version
    )
    expires_at = database.compute_ttl(GENERAL_CACHE_TTL_DAYS)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    record = {
        "hash_key": hash_key,
        "fen": fen,
        "played_move": played_move,
        "best_move": best_move,
        "evaluation_difference": evaluation_difference,
        "difficulty": difficulty,
        "language": language,
        "response": json.dumps(response_data),
        "created_at": now_str,
        "expires_at": expires_at,
        "last_used": now_str,
        "hit_count": 0
    }

    database.insert("general_cache", record, overwrite=True)
    logger.info(f"GENERAL CACHE STORE - Hash: {hash_key[:8]}")
    return hash_key


def get_or_generate_general_explanation(
    analysis: Dict[str, Any],
    difficulty: str = "intermediate",
    language: str = "en",
    llm_generator_func=None,
    version: str = PROMPT_VERSION
) -> Dict[str, Any]:
    """
    Main entry point for Stage 1 General Explanation Coaching:
    1. Checks General Cache using (FEN, Played Move, Best Move, Evaluation Difference, Difficulty, Language, Version).
    2. If hit, returns cached explanation immediately.
    3. If miss, generates explanation via LLM + Grounding Validator, caches it, and returns it.
    """
    fen = analysis.get("fen_before", "")
    played_move = analysis.get("player_move", "")
    best_move = analysis.get("best_move", "")
    eval_diff = analysis.get("centipawn_loss", 0)

    # 1. Check General Cache
    cached = get_cached_general_explanation(
        fen, played_move, best_move, eval_diff, difficulty, language, version
    )
    if cached:
        return cached

    # 2. Cache miss -> Generate using LLM generator
    if llm_generator_func is None:
        from coaching.gemini_coach import raw_generate_coaching_explanation
        llm_generator_func = raw_generate_coaching_explanation

    coaching_response = llm_generator_func(analysis, difficulty=difficulty)

    # Ensure tactical, strategic, and candidate summary fields are present
    if "tactical_ideas" not in coaching_response:
        coaching_response["tactical_ideas"] = coaching_response.get("key_concept", "")
    if "strategic_ideas" not in coaching_response:
        coaching_response["strategic_ideas"] = coaching_response.get("practical_advice", "")
    if "candidate_move_summaries" not in coaching_response:
        cand_moves = analysis.get("candidate_moves", [])
        coaching_response["candidate_move_summaries"] = [
            f"Rank {c.get('rank')}: {c.get('move_san')} ({c.get('evaluation_cp')} cp)"
            for c in cand_moves[:3]
        ]

    # 3. Store in General Cache
    store_general_explanation(
        fen, played_move, best_move, eval_diff, coaching_response, difficulty, language, version
    )

    return coaching_response
