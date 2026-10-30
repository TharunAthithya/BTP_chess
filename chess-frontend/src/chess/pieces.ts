import type { PieceInfo } from '../types/chess.types';

let pieceCounter = 0;
function newId(type: string, color: string, file: number, rank: number) {
  return `${color}${type}_${file}${rank}_${pieceCounter++}`;
}

export const STARTING_PIECES: PieceInfo[] = [
  // White pawns (rank 1 = index 1)
  ...[0, 1, 2, 3, 4, 5, 6, 7].map((f) => ({
    type: 'p' as const,
    color: 'w' as const,
    square: `${'abcdefgh'[f]}2`,
    id: newId('p', 'w', f, 1),
  })),
  // White back rank (rank 0 = index 0)
  { type: 'r', color: 'w', square: 'a1', id: newId('r', 'w', 0, 0) },
  { type: 'n', color: 'w', square: 'b1', id: newId('n', 'w', 1, 0) },
  { type: 'b', color: 'w', square: 'c1', id: newId('b', 'w', 2, 0) },
  { type: 'q', color: 'w', square: 'd1', id: newId('q', 'w', 3, 0) },
  { type: 'k', color: 'w', square: 'e1', id: newId('k', 'w', 4, 0) },
  { type: 'b', color: 'w', square: 'f1', id: newId('b', 'w', 5, 0) },
  { type: 'n', color: 'w', square: 'g1', id: newId('n', 'w', 6, 0) },
  { type: 'r', color: 'w', square: 'h1', id: newId('r', 'w', 7, 0) },
  // Black pawns (rank 6 = index 6)
  ...[0, 1, 2, 3, 4, 5, 6, 7].map((f) => ({
    type: 'p' as const,
    color: 'b' as const,
    square: `${'abcdefgh'[f]}7`,
    id: newId('p', 'b', f, 6),
  })),
  // Black back rank (rank 7 = index 7)
  { type: 'r', color: 'b', square: 'a8', id: newId('r', 'b', 0, 7) },
  { type: 'n', color: 'b', square: 'b8', id: newId('n', 'b', 1, 7) },
  { type: 'b', color: 'b', square: 'c8', id: newId('b', 'b', 2, 7) },
  { type: 'q', color: 'b', square: 'd8', id: newId('q', 'b', 3, 7) },
  { type: 'k', color: 'b', square: 'e8', id: newId('k', 'b', 4, 7) },
  { type: 'b', color: 'b', square: 'f8', id: newId('b', 'b', 5, 7) },
  { type: 'n', color: 'b', square: 'g8', id: newId('n', 'b', 6, 7) },
  { type: 'r', color: 'b', square: 'h8', id: newId('r', 'b', 7, 7) },
] as PieceInfo[];
