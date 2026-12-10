import json
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, Optional

import database
from services.mentor_telemetry import measured

logger = logging.getLogger("chess_coach_personalized_cache")

# Level 3 Cache TTL
PERSONALIZED_CACHE_TTL_DAYS = 30
PERSONALIZATION_VERSION = "v1"


def generate_personalized_hash_key(
    general_key: str,
    player_style: str,
    learning_level: str,
    user_id: str,
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PERSONALIZATION_VERSION
) -> str:
    """
    Generates a SHA256 key using:
    SHA256( General Cache Key + Player Style + Learning Level + User ID + Difficulty + Language + Version )
    """
    raw = f"{general_key.strip()}_{player_style.strip()}_{learning_level.strip()}_{user_id.strip()}_{difficulty.lower()}_{language.lower()}_{version.lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@measured("personalized_cache", cache=True)
def get_cached_personalized_explanation(
    general_key: str,
    player_style: str,
    learning_level: str,
    user_id: str,
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PERSONALIZATION_VERSION
) -> Optional[Dict[str, Any]]:
    """
    Checks Level 3 Personalized Cache for an unexpired explanation.
    If hit: updates hit count/last_used, logs PERSONAL CACHE HIT, and returns response dict.
    If miss: logs PERSONAL CACHE MISS and returns None.
    """
    hash_key = generate_personalized_hash_key(
        general_key, player_style, learning_level, user_id, difficulty, language, version
    )
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    query = """
        SELECT hash_key, response, hit_count 
        FROM personalized_cache 
        WHERE hash_key = ? AND expires_at > ?
    """
    row = database.query_one(query, (hash_key, now_str))

    if row:
        logger.info(f"PERSONAL CACHE HIT - Hash: {hash_key[:8]}")
        new_hits = (row.get("hit_count") or 0) + 1
        database.update(
            "personalized_cache",
            {"hit_count": new_hits, "last_used": now_str},
            "hash_key = ?",
            (hash_key,)
        )
        try:
            return json.loads(row["response"])
        except Exception as e:
            logger.error(f"Failed to parse cached personalized response for hash {hash_key[:8]}: {e}")
            return None

    logger.info(f"PERSONAL CACHE MISS - Hash: {hash_key[:8]}")
    return None


def store_personalized_explanation(
    general_key: str,
    player_style: str,
    learning_level: str,
    user_id: str,
    response_data: Dict[str, Any],
    difficulty: str = "intermediate",
    language: str = "en",
    version: str = PERSONALIZATION_VERSION
) -> str:
    """
    Stores personalized coaching explanation into personalized_cache table
    with 30 days TTL. Logs PERSONAL CACHE STORE.
    """
    hash_key = generate_personalized_hash_key(
        general_key, player_style, learning_level, user_id, difficulty, language, version
    )
    expires_at = database.compute_ttl(PERSONALIZED_CACHE_TTL_DAYS)
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    record = {
        "hash_key": hash_key,
        "general_key": general_key,
        "player_style": player_style,
        "learning_level": learning_level,
        "difficulty": difficulty,
        "language": language,
        "response": json.dumps(response_data),
        "created_at": now_str,
        "expires_at": expires_at,
        "last_used": now_str,
        "hit_count": 0
    }

    database.insert("personalized_cache", record, overwrite=True)
    logger.info(f"PERSONAL CACHE STORE - Hash: {hash_key[:8]}")
    return hash_key
