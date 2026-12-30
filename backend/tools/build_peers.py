"""Rebuild training/peers.json from checked games: python tools/build_peers.py FOLDER [FOLDER ...]

Each folder holds games.json ([{player, games: [{rating, ...}]}], Lichess ratings) and out/{player}_{i}.json (color, moves_analysis).
Players are split into groups by rating. Only averages are saved.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services.game_import import LICHESS_OFFSET  # noqa: E402
from training.improve_journey import LEARN_SKILL, _read_game  # noqa: E402
from training.peers import FILE  # noqa: E402

SPLITS = (1500,)   # Lichess ratings between the groups


def players(folders, wanted=lambda player: True):
    for folder in map(Path, folders):
        for p in json.loads((folder / 'games.json').read_text()):
            if wanted(p['player']):
                rating = sum(g['rating'] for g in p['games']) / len(p['games'])
                reviews = [json.loads((folder / 'out' / f"{p['player']}_{i}.json").read_text()) for i in range(len(p['games']))]
                yield rating, [json.dumps({'player_color': r['color'], 'moves_analysis': r['moves_analysis']}) for r in reviews]


def build(found):
    groups = {}
    for rating, reviews in found:
        groups.setdefault(sum(rating > s for s in SPLITS), []).append((rating, reviews))
    output = []
    for _, members in sorted(groups.items()):
        missed = {}
        for kind in LEARN_SKILL:
            results = [r['result'] for _, reviews in members for r in (_read_game(x, kind) for x in reviews) if r]
            missed[kind] = round((results.count('missed') + 1) / (len(results) + 3), 3)   # rare skills start near one third
        output.append({'rating': round(sum(r for r, _ in members) / len(members)) - LICHESS_OFFSET, 'players': len(members),
                       'games': sum(len(x) for _, x in members), 'missed': missed})
    return {'source': 'Public rated Lichess blitz and rapid games', 'bands': output}


if __name__ == '__main__':
    # Test players (numbers 101-199) are never used for the averages.
    data = build(players(sys.argv[1:], lambda n: not 101 <= n <= 199))
    FILE.write_text(json.dumps(data, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(data))
