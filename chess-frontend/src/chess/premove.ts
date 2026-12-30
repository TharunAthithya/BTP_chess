import type { PieceInfo, PlayerColor } from '../types/chess.types';

export interface Premove { from: string; to: string }

const STRAIGHT = [[0, 1], [0, -1], [1, 0], [-1, 0]];
const DIAGONAL = [[1, 1], [1, -1], [-1, 1], [-1, -1]];
const KNIGHT = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];

/**
 * Every square a piece could reach if the way were clear. The board will change before a pre-move is played,
 * so blockers and occupied squares are allowed here; the real rules are checked when it is played.
 */
export function premoveTargets(piece: PieceInfo, fen: string): string[] {
  const file = 'abcdefgh'.indexOf(piece.square[0]), rank = Number(piece.square[1]) - 1;
  const targets: string[] = [];
  const add = (f: number, r: number) => { if (f >= 0 && f < 8 && r >= 0 && r < 8) targets.push('abcdefgh'[f] + (r + 1)); };
  const rays = (steps: number[][], reach: number) => { for (const [x, y] of steps) for (let i = 1; i <= reach; i++) add(file + x * i, rank + y * i); };
  if (piece.type === 'p') {
    const up = piece.color === 'w' ? 1 : -1;
    for (const x of [-1, 0, 1]) add(file + x, rank + up);
    if (rank === (piece.color === 'w' ? 1 : 6)) add(file, rank + 2 * up);
  }
  if (piece.type === 'n') rays(KNIGHT, 1);
  if (piece.type === 'b' || piece.type === 'q') rays(DIAGONAL, 7);
  if (piece.type === 'r' || piece.type === 'q') rays(STRAIGHT, 7);
  if (piece.type === 'k') {
    rays([...STRAIGHT, ...DIAGONAL], 1);
    const rights = fen.split(' ')[2], home = piece.color === 'w' ? 1 : 8;
    // The rook's square also works, as it does for a normal castling move.
    const atHome = piece.square === `e${home}`;
    if (atHome && rights.includes(piece.color === 'w' ? 'K' : 'k')) targets.push(`g${home}`, `h${home}`);
    if (atHome && rights.includes(piece.color === 'w' ? 'Q' : 'q')) targets.push(`c${home}`, `a${home}`);
  }
  return targets;
}

/** The board as it will look if every waiting pre-move is played, so the next one can start from there. */
export function withPremoves(pieces: PieceInfo[], premoves: Premove[], mine: PlayerColor): PieceInfo[] {
  let board = pieces;
  for (const { from, to } of premoves) {
    const piece = board.find(p => p.square === from && p.color === mine);
    if (!piece) break;
    const side = piece.type === 'k' && from[0] === 'e' && to[1] === from[1] ? { g: 'h', h: 'h', c: 'a', a: 'a' }[to[0]] : undefined;
    const rank = from[1];
    const target = side ? (side === 'h' ? 'g' : 'c') + rank : to;
    board = board.filter(p => p === piece || p.square !== target).map(p => p === piece
      ? { ...p, square: target, type: reachesLastRank(p, to) ? 'q' : p.type }
      : side && p.type === 'r' && p.color === mine && p.square === side + rank ? { ...p, square: (side === 'h' ? 'f' : 'd') + rank } : p);
  }
  return board;
}

export const reachesLastRank = (piece: PieceInfo | undefined, to: string) =>
  piece?.type === 'p' && to[1] === (piece.color as PlayerColor === 'w' ? '8' : '1');
