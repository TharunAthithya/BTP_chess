// ─── Domain Types (backend-ready interfaces) ──────────────────────────────────

export interface User {
  id: string;
  username: string;
  elo: number;
  avatarUrl?: string;
}

export interface GameResult {
  winner: 'white' | 'black' | 'draw';
  termination: 'checkmate' | 'resignation' | 'stalemate' | 'timeout' | 'agreement';
}

export interface Move {
  from: string;
  to: string;
  promotion?: string;
  san: string;
  piece: string;
  color: 'w' | 'b';
  captured?: string;
  timestamp: number;
}

export interface Game {
  id: string;
  whitePlayer: User;
  blackPlayer: User;
  moves: Move[];
  result?: GameResult;
  pgn: string;
  startTime: number;
  endTime?: number;
}

export interface Analysis {
  fen: string;
  bestMove?: string;
  evaluation?: number;
  weaknesses?: string[];
}

export interface CoachMessage {
  id: string;
  content: string;
  timestamp: number;
  context?: 'opening' | 'middlegame' | 'endgame' | 'mistake' | 'blunder';
}

// ─── Frontend Game State Types ─────────────────────────────────────────────

export type PlayerColor = 'w' | 'b';
export type PieceType = 'p' | 'n' | 'b' | 'r' | 'q' | 'k';

export interface PieceInfo {
  type: PieceType;
  color: PlayerColor;
  square: string;
  id: string; // unique across game lifetime
}

export interface BoardSquare {
  file: number; // 0-7 (a-h)
  rank: number; // 0-7 (1-8)
  label: string; // e.g. 'e4'
  isLight: boolean;
}

export interface ChessMove {
  from: string;
  to: string;
  promotion?: string;
}

export type GameStatus = 'idle' | 'active' | 'check' | 'checkmate' | 'stalemate' | 'draw' | 'timeout' | 'resigned';
export const FINISHED: GameStatus[] = ['checkmate', 'stalemate', 'draw', 'timeout', 'resigned'];
