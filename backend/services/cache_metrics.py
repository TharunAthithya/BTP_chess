import logging
from datetime import datetime
from typing import Dict, Any

import database

logger = logging.getLogger("chess_coach_cache_metrics")

_LAST_CLEANUP_TIME: str = "Never"
_TOTAL_EXPIRED_REMOVED: int = 0


def get_cache_statistics() -> Dict[str, Any]:
    """
    Computes comprehensive cache statistics across Level 1, Level 2, and Level 3 caches.
    """
    from services.mentor_lab import snapshot
    data = snapshot('default_user', 'all')
    metrics = {m['key']: m for m in data['metrics']}
    result = {}
    for key, row in zip(('engine_cache', 'general_cache', 'personalized_cache'), data['caches']):
        result[key] = {'count': row['records'], 'hits': row['hits'], 'hit_ratio': metrics[key]['value']}
    result['overall_metrics'] = {
        'saved_gemini_calls': None, 'estimated_tokens_saved': None,
        'estimated_cost_saved_usd': None,
        'total_cache_records': sum(r['records'] for r in data['caches']),
        'average_lookup_time': 'See measured per-cache timings in Mentor Lab',
        'expired_entries_removed': None, 'last_cleanup_time': None,
    }
    result['measurement_note'] = 'Retained instrumented requests only; null means unavailable, never zero.'
    return result


def clear_all_caches() -> Dict[str, int]:
    """
    Clears all records across engine_cache, general_cache, and personalized_cache.
    """
    engine_deleted = database.delete("engine_cache", "1=1")
    general_deleted = database.delete("general_cache", "1=1")
    personal_deleted = database.delete("personalized_cache", "1=1")

    logger.info(f"ALL CACHES CLEARED - Engine: {engine_deleted}, General: {general_deleted}, Personal: {personal_deleted}")
    return {
        "engine_cleared": engine_deleted,
        "general_cleared": general_deleted,
        "personal_cleared": personal_deleted,
        "total_cleared": engine_deleted + general_deleted + personal_deleted
    }


def perform_cache_cleanup() -> Dict[str, Any]:
    """
    Runs automated expiry cleanup across all caches and records cleanup metadata.
    """
    global _LAST_CLEANUP_TIME, _TOTAL_EXPIRED_REMOVED

    res = database.cleanup_expired_cache()
    deleted_count = sum(res.values())
    _TOTAL_EXPIRED_REMOVED += deleted_count
    _LAST_CLEANUP_TIME = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    return {
        "cleanup_results": res,
        "total_removed": deleted_count,
        "last_cleanup_time": _LAST_CLEANUP_TIME
    }
