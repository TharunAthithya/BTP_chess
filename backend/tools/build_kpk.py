"""Work out every king and pawn against king position from the rules: python tools/build_kpk.py

Starts from safe promotions and repeats one step backwards until nothing changes.
"""
import sys
from pathlib import Path

import chess

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.kpk import TABLE, index  # noqa: E402

KING = [list(chess.SquareSet(chess.BB_KING_ATTACKS[s])) for s in chess.SQUARES]
NEAR = [set(moves) | {s} for s, moves in enumerate(KING)]
PAWN = [set(chess.SquareSet(chess.BB_PAWN_ATTACKS[chess.WHITE][s])) for s in chess.SQUARES]


def build():
    win = bytearray(24 * 8192)
    todo = []
    for pawn in (r * 8 + f for r in range(1, 7) for f in range(4)):
        for king in range(64):
            for enemy in range(64):
                if king == pawn or enemy == pawn or enemy in NEAR[king]:
                    continue
                if enemy not in PAWN[pawn]:                      # otherwise the side to move could take the king
                    todo.append((1, king, enemy, pawn))
                todo.append((0, king, enemy, pawn))
    changed = True
    while changed:
        changed, left = False, []
        for position in todo:
            strong, king, enemy, pawn = position
            if strong:
                won = any(win[index(0, k, enemy, pawn)] for k in KING[king] if k != pawn and enemy not in NEAR[k])
                up = pawn + 8
                if not won and up not in (king, enemy):
                    if up >= 56:
                        won = enemy not in NEAR[up] or king in NEAR[up]
                    else:
                        won = bool(win[index(0, king, enemy, up)] or
                                   (pawn < 16 and up + 8 not in (king, enemy) and win[index(0, king, enemy, up + 8)]))
            else:
                moves = [e for e in KING[enemy] if e not in NEAR[king] and e not in PAWN[pawn]]
                # Taking the pawn draws; no moves is stalemate (or a mate a lone pawn cannot give here).
                won = bool(moves) and all(e != pawn and win[index(1, king, e, pawn)] for e in moves)
            if won:
                win[index(*position)] = 1
                changed = True
            else:
                left.append(position)
        todo = left
    return win


if __name__ == '__main__':
    win = build()
    TABLE.write_bytes(bytes(sum(win[i + k] << k for k in range(8)) for i in range(0, len(win), 8)))
    print(f'{sum(win)} winning positions saved in {TABLE.name} ({TABLE.stat().st_size} bytes)')
