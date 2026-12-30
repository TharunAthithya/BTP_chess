"""Compare Aura's skill detectors with the theme labels on public Lichess puzzles.

    python tools/check_skill_labels.py [labels.json]

Puzzles are cached in the given file so a result can be repeated. A puzzle counts as labelled by Aura when any
of the solver's moves matches the detector. Aura's fork skill covers knight forks only, so forks are compared
on puzzles where the solver moves a knight. Lichess labels are made by a program and corrected by votes:
good evidence, but not a replacement for a strong player checking real game positions.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.skill_registry import EVALUATORS  # noqa: E402

ANGLES = ('fork', 'pin', 'mateIn1', 'mateIn2', 'promotion', 'hangingPiece', 'mix')
THEMES = {'fork': {'fork'}, 'pin': {'pin'}, 'mate': {'mate', 'mateIn1', 'mateIn2', 'mateIn3', 'mateIn4', 'mateIn5'},
          'endgame': {'promotion', 'underPromotion'}}


def download():
    puzzles = {}
    for angle in ANGLES:
        request = urllib.request.Request(f'https://lichess.org/api/puzzle/batch/{angle}?nb=50',
                                         headers={'User-Agent': 'chess-coach', 'Accept': 'application/json'})
        with urllib.request.urlopen(request, timeout=20) as response:
            for item in json.load(response)['puzzles']:
                board = chess.Board()
                for san in item['game']['pgn'].split():
                    board.push_san(san)
                puzzles[item['puzzle']['id']] = {'fen': board.fen(), 'moves': item['puzzle']['solution'], 'themes': item['puzzle']['themes']}
        time.sleep(1.5)   # one polite request at a time
    return puzzles


def solver_moves(puzzle):
    board = chess.Board(puzzle['fen'])
    for i, uci in enumerate(puzzle['moves']):
        move = chess.Move.from_uci(uci)
        if i % 2 == 0:
            yield board.copy(), move
        board.push(move)


def compare(puzzles, kind):
    both = only_aura = only_label = neither = 0
    examples = []
    for key, puzzle in puzzles.items():
        moves = list(solver_moves(puzzle))
        if kind == 'fork' and not any(b.piece_type_at(m.from_square) == chess.KNIGHT for b, m in moves):
            continue
        aura = any(EVALUATORS[kind](b, m, kind) for b, m in moves)
        label = bool(THEMES[kind] & set(puzzle['themes']))
        both += aura and label
        only_aura += aura and not label
        only_label += label and not aura
        neither += not aura and not label
        if aura != label:
            examples.append((key, 'Aura only' if aura else 'label only'))
    return both, only_aura, only_label, neither, examples


if __name__ == '__main__':
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if cache and cache.exists():
        data = json.loads(cache.read_text())
    else:
        data = download()
        if cache:
            cache.write_text(json.dumps(data))
    print(f'{len(data)} puzzles')
    for kind in THEMES:
        both, extra, missing, neither, examples = compare(data, kind)
        share = lambda a, b: f'{a}/{b} ({100 * a / b:.0f}%)' if b else 'none'
        print(f'{kind:8} right when Aura says it: {share(both, both + extra):15} found of all labelled: {share(both, both + missing):15} compared: {both + extra + missing + neither}')
        print('         differences:', ', '.join(f'{k} {why}' for k, why in examples[:8]))
