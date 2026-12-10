import type { BoardSquare } from '../types/chess.types';

export const FILES = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'];
export const RANKS = ['1', '2', '3', '4', '5', '6', '7', '8'];

export function squareLabel(file: number, rank: number): string {
  return `${FILES[file]}${RANKS[rank]}`;
}

export function squareFromLabel(label: string): { file: number; rank: number } {
  const file = FILES.indexOf(label[0]);
  const rank = RANKS.indexOf(label[1]);
  return { file, rank };
}

export function buildBoard(): BoardSquare[][] {
  const board: BoardSquare[][] = [];
  for (let rank = 0; rank < 8; rank++) {
    board[rank] = [];
    for (let file = 0; file < 8; file++) {
      board[rank][file] = {
        file,
        rank,
        label: squareLabel(file, rank),
        isLight: (file + rank) % 2 === 1,
      };
    }
  }
  return board;
}

// 3D position helpers — board is centered at origin
// Each square is 1 unit, board goes from -4 to 4 in x/z
export function squareTo3D(file: number, rank: number, yOffset = 0) {
  return {
    x: file - 3.5,
    y: yOffset,
    z: -(rank - 3.5),
  };
}

export function labelTo3D(label: string, yOffset = 0) {
  const { file, rank } = squareFromLabel(label);
  return squareTo3D(file, rank, yOffset);
}

export function getClosestSquare(pos: { x: number, z: number }): string | null {
  const file = Math.round(pos.x + 3.5);
  const rank = Math.round(-pos.z + 3.5);
  if (file >= 0 && file < 8 && rank >= 0 && rank < 8) {
    return squareLabel(file, rank);
  }
  return null;
}

