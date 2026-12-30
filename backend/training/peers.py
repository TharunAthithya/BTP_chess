"""How often similar players miss each skill, from public games checked by the same engine and rules.

`peers.json` holds only averages (no names, no games). Rebuild it with tools/build_peers.py after changing game_rules.py.
"""
import json
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).with_name('peers.json')


@lru_cache(maxsize=1)
def bands():
    return sorted(json.loads(FILE.read_text(encoding='utf-8'))['bands'], key=lambda b: b['rating'])


def rating_of(user):
    from services.adaptive_strength import get_strength_profile
    from services.game_import import starting_rating
    return starting_rating(user) or int(get_strength_profile(user)['estimated_rating'])


def usual_share(kind, rating):
    """Share of games with the skill in which similar players missed it; between two groups the values are blended."""
    known = [(b['rating'], b['missed'][kind]) for b in bands() if kind in b['missed']]
    if not known:
        return .5
    if rating <= known[0][0]:
        return known[0][1]
    for (low, a), (high, b) in zip(known, known[1:]):
        if rating <= high:
            return a + (b - a) * (rating - low) / (high - low)
    return known[-1][1]
