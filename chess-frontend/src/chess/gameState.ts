import { Chess } from 'chess.js';
import type { Square, Move } from 'chess.js';
import type { ChessMove, GameStatus, PieceInfo } from '../types/chess.types';
import { STARTING_PIECES } from './pieces';

export class GameState {
  private chess: Chess;
  private identities = new Map<string, string>();

  constructor(fen?: string) {
    this.chess = fen ? new Chess(fen) : new Chess();
    this.resetIdentities();
  }

  private resetIdentities() {
    this.identities.clear();
    const startingBySquare = new Map(STARTING_PIECES.map((piece) => [piece.square, piece.id]));
    for (const row of this.chess.board()) for (const piece of row) {
      if (piece) this.identities.set(piece.square, startingBySquare.get(piece.square) ?? `${piece.color}${piece.type}_${piece.square}`);
    }
  }

  get fen() { return this.chess.fen(); }
  get turn(): 'w' | 'b' { return this.chess.turn(); }
  get pgn() { return this.chess.pgn(); }
  get isCheck() { return this.chess.isCheck(); }
  get isCheckmate() { return this.chess.isCheckmate(); }
  get isStalemate() { return this.chess.isStalemate(); }
  get isDraw() { return this.chess.isDraw(); }
  get isGameOver() { return this.chess.isGameOver(); }
  get moveHistory() { return this.chess.history({ verbose: true }); }

  status(): GameStatus {
    if (this.chess.isCheckmate()) return 'checkmate';
    if (this.chess.isStalemate()) return 'stalemate';
    if (this.chess.isDraw()) return 'draw';
    if (this.chess.isCheck()) return 'check';
    if (this.chess.isGameOver()) return 'draw';
    return 'active';
  }

  legalMovesFrom(square: string): string[] {
    try {
      const moves = this.chess.moves({ square: square as Square, verbose: true }) as Move[];
      const targets = moves.map((m) => m.to);

      // Also accept the familiar "king onto rook" castling gesture. The
      // alias is exposed only when chess.js says that castle is legal.
      for (const move of moves) {
        if (move.flags.includes('k')) targets.push(move.color === 'w' ? 'h1' : 'h8');
        if (move.flags.includes('q')) targets.push(move.color === 'w' ? 'a1' : 'a8');
      }

      return [...new Set(targets)];
    } catch {
      return [];
    }
  }

  makeMove(move: ChessMove | string): any | null {
    try {
      let normalizedMove = move;
      if (typeof move !== 'string') {
        const movingPiece = this.chess.get(move.from as Square);
        const destinationPiece = this.chess.get(move.to as Square);

        // Normalize king-to-own-rook input to standard castling notation.
        // chess.js still rejects it whenever any castling rule is not met.
        if (movingPiece?.type === 'k' && destinationPiece?.type === 'r' && destinationPiece.color === movingPiece.color) {
          const rank = movingPiece.color === 'w' ? '1' : '8';
          if (move.from === `e${rank}` && move.to === `h${rank}`) {
            normalizedMove = { ...move, to: `g${rank}` };
          } else if (move.from === `e${rank}` && move.to === `a${rank}`) {
            normalizedMove = { ...move, to: `c${rank}` };
          }
        }
      }

      const result = typeof normalizedMove === 'string'
          ? this.chess.move(normalizedMove)
          : this.chess.move({
              from: normalizedMove.from as Square,
              to: normalizedMove.to as Square,
              promotion: normalizedMove.promotion,
            });
      if (!result) return null;

      const movingId = this.identities.get(result.from) ?? `${result.color}${result.piece}_${result.from}`;
      this.identities.delete(result.from);
      this.identities.delete(result.to);
      if (result.flags.includes('e')) {
        this.identities.delete(`${result.to[0]}${result.from[1]}`);
      }
      this.identities.set(result.to, movingId);

      if (result.flags.includes('k') || result.flags.includes('q')) {
        const rookFrom = `${result.flags.includes('k') ? 'h' : 'a'}${result.from[1]}`;
        const rookTo = `${result.flags.includes('k') ? 'f' : 'd'}${result.from[1]}`;
        const rookId = this.identities.get(rookFrom) ?? `${result.color}r_${rookFrom}`;
        this.identities.delete(rookFrom);
        this.identities.set(rookTo, rookId);
      }
      return result;
    } catch {
      return null;
    }
  }

  getBoardPieces(): PieceInfo[] {
    const board = this.chess.board();
    const pieces: PieceInfo[] = [];
    board.forEach((row, rankIdx) => {
      row.forEach((sq, fileIdx) => {
        if (sq) {
          const file = 'abcdefgh'[fileIdx];
          const rank = (8 - rankIdx).toString();
          pieces.push({
            type: sq.type as PieceInfo['type'],
            color: sq.color as 'w' | 'b',
            square: `${file}${rank}`,
            id: this.identities.get(`${file}${rank}`) ?? `${sq.color}${sq.type}_${file}${rank}`,
          });
        }
      });
    });
    return pieces;
  }

  reset() {
    this.chess = new Chess();
    this.resetIdentities();
  }

  loadStarting() {
    return STARTING_PIECES;
  }
}

export const gameState = new GameState();
