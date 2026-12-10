import { create } from 'zustand';
import { FINISHED, type ChessMove, type GameStatus, type PieceInfo, type PlayerColor } from '../types/chess.types';
import { usePlaySettings } from './playSettings';
import { GameState } from '../chess/gameState';
import { STARTING_PIECES } from '../chess/pieces';
import { CoachAPI } from '../services/coach-api';
import { playIllegalMoveSound, playMoveOutcome, playGameEndSound } from '../services/soundEffects';

interface MatchConfig {
  timeControl: string; // e.g. "10+0"
  playAs: PlayerColor | 'random';
  actualPlayerColor: PlayerColor;
  botRating: number | null;
}

interface GameStore {
  // Config & State
  matchActive: boolean;
  matchConfig: MatchConfig | null;
  engine: GameState;
  pieces: PieceInfo[];
  selectedSquare: string | null;
  legalTargets: string[];
  currentTurn: PlayerColor;
  status: GameStatus;
  lastMove: { from: string; to: string } | null;
  capturedPieces: { white: PieceInfo[]; black: PieceInfo[] };
  moveHistory: string[];
  
  // Timer state — timestamp-based, drift-free
  whiteTime: number;  // Base remaining seconds at start of current turn
  blackTime: number;  // Base remaining seconds at start of current turn
  turnStartedAt: number | null; // ms timestamp when current turn began
  increment: number;  // seconds added per move

  // Bot & Flow State
  aiThinking: boolean;
  engineError: boolean;
  promotionMove: ChessMove | null;
  viewIndex: number | null; // For post-game move review

  // Engine request tracking (stale-response protection)
  botRequestId: number;

  // Take-backs: plies removed by Undo, newest last, replayed by Redo
  redoStack: string[];
  // How the finished game ended, for the result banner and panel
  result: { winner: PlayerColor | null; reason: string } | null;
  // Aura's engine-checked review of the finished game (POST /api/review-game)
  review: { status: 'idle' | 'pending' | 'ready' | 'error'; data: GameReview | null; error: string };

  // Actions
  startMatch: (config: Omit<MatchConfig, 'actualPlayerColor'>) => void;
  selectSquare: (square: string) => void;
  clearSelection: () => void;
  resetGame: () => void;
  syncFromEngine: () => void;
  submitMove: (move: ChessMove) => void;
  setPromotionMove: (move: ChessMove | null) => void;
  confirmPromotion: (promotionPiece: string) => void;
  setViewIndex: (index: number | null) => void;
  requestBotMove: () => Promise<void>;
  checkGameOver: () => void;
  handleTimeout: () => void;
  undo: () => void;
  redo: () => void;
  resign: () => void;
  rematch: () => void;
  requestReview: () => void;
}

export interface GameReview {
  game_id?: number;
  opening_summary: string; middlegame_summary: string; endgame_summary: string; overall_advice: string;
  moves_analysis: { move_number: number; player_color: string; player_move: string; best_move: string; classification: string; centipawn_loss: number }[];
  turning_points: { move_number: number; played_move: string; best_move: string; centipawn_loss: number; why_it_changed_the_game: string; better_continuation: string; practical_lesson: string }[];
  already_processed?: boolean;
}
const NO_REVIEW = { status: 'idle' as const, data: null, error: '' };

function describeResult(status: GameStatus, sideToMove: PlayerColor): { winner: PlayerColor | null; reason: string } {
  const other: PlayerColor = sideToMove === 'w' ? 'b' : 'w';
  if (status === 'checkmate') return { winner: other, reason: 'checkmate' };
  if (status === 'timeout') return { winner: other, reason: 'time' };
  if (status === 'stalemate') return { winner: null, reason: 'stalemate' };
  return { winner: null, reason: 'draw' };
}

export const useGameStore = create<GameStore>((set, get) => {
  // Single authoritative chess engine instance — reset via engine.reset()
  const engine = new GameState();
  let botController: AbortController | null = null;

  return {
    matchActive: false,
    matchConfig: null,
    engine,
    pieces: STARTING_PIECES,
    selectedSquare: null,
    legalTargets: [],
    currentTurn: 'w',
    status: 'idle',
    lastMove: null,
    capturedPieces: { white: [], black: [] },
    moveHistory: [],
    
    whiteTime: 0,
    blackTime: 0,
    turnStartedAt: null,
    increment: 0,

    aiThinking: false,
    engineError: false,
    promotionMove: null,
    viewIndex: null,
    botRequestId: 0,
    redoStack: [],
    result: null,
    review: NO_REVIEW,

    startMatch: (config) => {
      botController?.abort();
      // 1. Parse time control
      let seconds = 600;
      let inc = 0;
      if (config.timeControl.includes('+')) {
        const [mins, secs] = config.timeControl.split('+').map(Number);
        seconds = mins * 60;
        inc = secs;
      }

      // 2. Resolve player colour — never leave as 'random' in active state
      const actualColor: PlayerColor = config.playAs === 'random'
        ? (Math.random() < 0.5 ? 'w' : 'b')
        : config.playAs;

      // 3. CRITICAL: Reset the chess engine completely
      engine.reset();

      // 4. Reset all game state atomically
      set({
        matchConfig: { ...config, actualPlayerColor: actualColor },
        matchActive: true,
        pieces: engine.getBoardPieces(),
        selectedSquare: null,
        legalTargets: [],
        currentTurn: 'w',   // Chess always starts with White
        status: 'active',
        lastMove: null,
        capturedPieces: { white: [], black: [] },
        moveHistory: [],
        whiteTime: seconds,
        blackTime: seconds,
        increment: inc,
        turnStartedAt: Date.now(),
        aiThinking: false,
        engineError: false,
        promotionMove: null,
        viewIndex: null,
        botRequestId: get().botRequestId + 1, // Invalidate any pending bot requests
        redoStack: [],
        result: null,
        review: NO_REVIEW,
      });

      // 5. If playing as Black, bot (White) goes first
      if (actualColor === 'b') {
        void get().requestBotMove();
      }
    },

    syncFromEngine: () => {
      const { engine } = get();
      set({
        pieces: engine.getBoardPieces(),
        currentTurn: engine.turn,
        status: engine.status(),
        moveHistory: engine.moveHistory.map((m) => m.san),
      });
    },

    setViewIndex: (index) => {
      const { engine: live, moveHistory } = get();
      if (index === null || index >= moveHistory.length) {
        // Back to the live position.
        const last = live.moveHistory.at(-1);
        set({ viewIndex: null, pieces: live.getBoardPieces(), lastMove: last ? { from: last.from, to: last.to } : null });
        return;
      }
      // Rebuild the real position after `index` plies; replaying keeps each piece's identity for animation.
      const replay = new GameState();
      let move: { from: string; to: string } | null = null;
      for (const san of moveHistory.slice(0, Math.max(0, index))) {
        const made = replay.makeMove(san);
        if (!made) break;
        move = { from: made.from, to: made.to };
      }
      set({ viewIndex: index, pieces: replay.getBoardPieces(), lastMove: move, selectedSquare: null, legalTargets: [] });
    },

    setPromotionMove: (move) => {
      set({ promotionMove: move });
    },

    submitMove: (move) => {
      const { engine, increment, currentTurn, whiteTime, blackTime, turnStartedAt, matchActive, aiThinking, matchConfig, status, viewIndex, promotionMove } = get();
      
      // Hard guards — these must pass before executing any move
      if (!matchActive) return;
      if (aiThinking) return;
      if (viewIndex !== null) return;
      if (promotionMove !== null) return;
      if (status === 'checkmate' || status === 'stalemate' || status === 'draw') return;
      if (matchConfig?.actualPlayerColor !== engine.turn) return;

      get().handleTimeout();
      if (!get().matchActive) return;
      const madeMoveObj = engine.makeMove(move);
      
      if (madeMoveObj) {
        set({ redoStack: [] });  // a new move replaces anything that was taken back
        const now = Date.now();
        const elapsed = turnStartedAt ? (now - turnStartedAt) / 1000 : 0;
        
        // Deduct elapsed time from active player's remaining time, then add increment
        if (currentTurn === 'w') {
          set({ whiteTime: Math.max(0, whiteTime - elapsed) + increment });
        } else {
          set({ blackTime: Math.max(0, blackTime - elapsed) + increment });
        }

        set({ 
          selectedSquare: null, 
          legalTargets: [], 
          lastMove: { from: madeMoveObj.from, to: madeMoveObj.to },
          turnStartedAt: Date.now(),   // Bot's turn starts now
        });
        get().syncFromEngine();
        playMoveOutcome(madeMoveObj, get().status);
        
        if (get().engine.isGameOver) {
          get().checkGameOver();
        } else if (get().engine.turn !== get().matchConfig?.actualPlayerColor) {
          // It's bot's turn — request automatically
          get().requestBotMove();
        }
      }
    },

    confirmPromotion: (promotionPiece) => {
      const move = get().promotionMove;
      if (move) {
        set({ promotionMove: null }); // Clear first to unblock
        get().submitMove({ ...move, promotion: promotionPiece });
      }
    },

    selectSquare: (square: string) => {
      const { engine, selectedSquare, status, matchActive, aiThinking, matchConfig, viewIndex, promotionMove } = get();
      
      // Interaction guards
      if (!matchActive || FINISHED.includes(status)) return;
      if (aiThinking) return;
      if (viewIndex !== null) return;
      if (promotionMove !== null) return;
      if (matchConfig?.actualPlayerColor !== engine.turn) return;

      if (!selectedSquare) {
        // Selecting initial piece — only allow player's own pieces
        const piece = engine.getBoardPieces().find(
          (p) => p.square === square && p.color === matchConfig?.actualPlayerColor
        );
        if (piece) {
          set({ selectedSquare: square, legalTargets: engine.legalMovesFrom(square) });
        }
        return;
      }

      if (selectedSquare === square) {
        // Click selected piece again = deselect
        set({ selectedSquare: null, legalTargets: [] });
        return;
      }

      const targets = get().legalTargets;
      if (targets.includes(square)) {
        const move: ChessMove = { from: selectedSquare, to: square };
        const movingPiece = engine.getBoardPieces().find((p) => p.square === selectedSquare);
        
        // Promotion check
        if (movingPiece?.type === 'p') {
          const rank = square[1];
          if ((movingPiece.color === 'w' && rank === '8') || (movingPiece.color === 'b' && rank === '1')) {
            if (usePlaySettings.getState().autoQueen) {
              set({ selectedSquare: null, legalTargets: [] });
              get().submitMove({ ...move, promotion: 'q' });
              return;
            }
            set({ promotionMove: move, selectedSquare: null, legalTargets: [] });
            return;
          }
        }
        
        get().submitMove(move);
      } else {
        // Try to select a different piece
        const piece = engine.getBoardPieces().find(
          (p) => p.square === square && p.color === matchConfig?.actualPlayerColor
        );
        if (piece) {
          set({ selectedSquare: square, legalTargets: engine.legalMovesFrom(square) });
        } else {
          set({ selectedSquare: null, legalTargets: [] });
          playIllegalMoveSound();
        }
      }
    },

    clearSelection: () => set({ selectedSquare: null, legalTargets: [] }),

    resetGame: () => {
      botController?.abort();
      engine.reset();
      set({ 
        matchActive: false,
        matchConfig: null,
        pieces: STARTING_PIECES,
        selectedSquare: null,
        legalTargets: [],
        currentTurn: 'w',
        status: 'idle',
        lastMove: null,
        capturedPieces: { white: [], black: [] },
        moveHistory: [],
        whiteTime: 0,
        blackTime: 0,
        increment: 0,
        turnStartedAt: null,
        aiThinking: false,
        engineError: false,
        viewIndex: null,
        promotionMove: null,
        botRequestId: get().botRequestId + 1,
        redoStack: [],
        result: null,
        review: NO_REVIEW,
      });
    },

    undo: () => {
      const { matchActive, matchConfig, engine: eng, aiThinking, viewIndex } = get();
      if (!matchActive || !matchConfig || viewIndex !== null) return;
      const history = eng.moveHistory.map(m => m.san);
      const mine = matchConfig.actualPlayerColor;
      // Take back to the player's previous turn: their last move plus Aura's reply, if it came.
      let remove = eng.turn === mine ? 2 : 1;
      if (aiThinking) { botController?.abort(); remove = 1; }
      // A player who is Black can never take back Aura's opening move.
      const firstOwnPly = mine === 'w' ? 0 : 1;
      if (history.length - remove < firstOwnPly) return;
      const removed = history.slice(history.length - remove);
      eng.reset();
      for (const san of history.slice(0, history.length - remove)) eng.makeMove(san);
      const last = eng.moveHistory.at(-1);
      set({ redoStack: [...get().redoStack, ...removed.reverse()], lastMove: last ? { from: last.from, to: last.to } : null,
            selectedSquare: null, legalTargets: [], promotionMove: null, aiThinking: false, engineError: false,
            botRequestId: get().botRequestId + 1, turnStartedAt: Date.now() });
      get().syncFromEngine();
    },

    redo: () => {
      const { matchActive, matchConfig, engine: eng, redoStack, aiThinking, viewIndex } = get();
      if (!matchActive || !matchConfig || aiThinking || viewIndex !== null || !redoStack.length || eng.turn !== matchConfig.actualPlayerColor) return;
      // Replay the player's move and, if it was taken back too, Aura's original reply.
      const stack = [...redoStack];
      const own = stack.pop()!;
      if (!eng.makeMove(own)) { set({ redoStack: [] }); return; }
      if (stack.length && eng.turn !== matchConfig.actualPlayerColor) {
        if (!eng.makeMove(stack.pop()!)) stack.length = 0;
      }
      const last = eng.moveHistory.at(-1);
      set({ redoStack: stack, lastMove: last ? { from: last.from, to: last.to } : null, selectedSquare: null, legalTargets: [], turnStartedAt: Date.now() });
      get().syncFromEngine();
      if (eng.isGameOver) get().checkGameOver();
      else if (eng.turn !== matchConfig.actualPlayerColor) void get().requestBotMove();
    },

    resign: () => {
      const { matchActive, matchConfig } = get();
      if (!matchActive || !matchConfig) return;
      botController?.abort();
      const winner: PlayerColor = matchConfig.actualPlayerColor === 'w' ? 'b' : 'w';
      set({ status: 'resigned', aiThinking: false, promotionMove: null, selectedSquare: null, legalTargets: [],
            result: { winner, reason: 'resignation' }, botRequestId: get().botRequestId + 1 });
      playGameEndSound();
      get().checkGameOver();
    },

    requestReview: () => {
      const { engine: eng, matchConfig, result, whiteTime, blackTime, review, botRequestId } = get();
      if (!eng.moveHistory.length || !result || review.status === 'pending') return;
      const gameId = botRequestId;   // a new game or reset changes this; late answers are then ignored
      set({ review: { status: 'pending', data: null, error: '' } });
      CoachAPI.reviewGame({
        pgn: eng.pgn,
        user_id: localStorage.getItem('aura_user_id') || 'default_user',
        player_color: matchConfig?.actualPlayerColor === 'w' ? 'white' : 'black',
        white_time_left: Math.floor(whiteTime),
        black_time_left: Math.floor(blackTime),
        outcome: result.winner === null ? 'draw' : result.winner === matchConfig?.actualPlayerColor ? 'win' : 'loss',
        bot_rating: matchConfig?.botRating ?? null,
      }).then((data: GameReview) => {
        if (get().botRequestId === gameId) set({ review: { status: 'ready', data, error: '' } });
      }).catch((e: unknown) => {
        console.error('Game review failed', e);
        if (get().botRequestId === gameId) set({ review: { status: 'error', data: null, error: e instanceof Error ? e.message : 'The review could not be completed.' } });
      });
    },

    rematch: () => {
      const config = get().matchConfig;
      if (!config) { get().resetGame(); return; }
      get().startMatch({ timeControl: config.timeControl, playAs: config.playAs, botRating: config.botRating });
    },

    checkGameOver: () => {
      // Compute final times before stopping the clock
      const { whiteTime, blackTime, turnStartedAt, currentTurn, engine: eng, status } = get();
      const now = Date.now();
      const elapsed = turnStartedAt ? (now - turnStartedAt) / 1000 : 0;
      const finalWhite = currentTurn === 'w' ? Math.max(0, whiteTime - elapsed) : whiteTime;
      const finalBlack = currentTurn === 'b' ? Math.max(0, blackTime - elapsed) : blackTime;

      const result = get().result ?? describeResult(status, currentTurn);
      set({
        matchActive: false,
        turnStartedAt: null,
        whiteTime: finalWhite,
        blackTime: finalBlack,
        result,
        redoStack: [],
      });

      // A game with no moves (resigned or left straight away) is not saved for review.
      if (!eng.moveHistory.length) return;
      get().requestReview();
    },

    handleTimeout: () => {
      const { matchActive, currentTurn, whiteTime, blackTime, turnStartedAt } = get();
      if (!matchActive || turnStartedAt === null) return;
      
      const now = Date.now();
      const elapsed = turnStartedAt ? (now - turnStartedAt) / 1000 : 0;
      const finalWhite = currentTurn === 'w' ? Math.max(0, whiteTime - elapsed) : whiteTime;
      const finalBlack = currentTurn === 'b' ? Math.max(0, blackTime - elapsed) : blackTime;
      
      if ((currentTurn === 'w' ? finalWhite : finalBlack) > 0) return;

      set({ 
        status: 'timeout',
        matchActive: false, 
        turnStartedAt: null,
        whiteTime: finalWhite,
        blackTime: finalBlack,
        aiThinking: false,
        promotionMove: null,
        selectedSquare: null,
        legalTargets: [],
      });
      playGameEndSound();
      
      get().checkGameOver();
    },

    requestBotMove: async () => {
      const state = get();
      const { engine: eng, matchConfig, matchActive, aiThinking } = state;
      
      // Pre-flight guards
      if (!matchActive || !matchConfig) return;
      if (aiThinking) return;
      if (eng.isGameOver) { get().checkGameOver(); return; }
      if (eng.turn === matchConfig?.actualPlayerColor) return; // It's the player's turn, not bot's

      // Capture request identity for stale-response detection
      const requestFen = eng.fen;
      const requestId = state.botRequestId + 1;
      const controller = new AbortController();
      botController = controller;
      
      set({ aiThinking: true, engineError: false, botRequestId: requestId,
        turnStartedAt: state.turnStartedAt ?? Date.now() });

      try {
        // The old frontend requests every bot move from the current position.
        // Coaching analysis is separate and does not guarantee a reply move.
        const { coach_move: coachMoveSan, bot_rating: botRating } = await CoachAPI.getAIMove({
          fen: requestFen,
          user_id: localStorage.getItem('aura_user_id') || 'default_user',
        }, controller.signal);
        
        // ── STALE RESPONSE PROTECTION ──
        // If any of these changed since we sent the request, discard this response
        const current = get();
        if (!current.matchActive) return;
        if (current.botRequestId !== requestId) return;  // New game/reset happened
        if (current.engine.fen !== requestFen) return;   // Position changed unexpectedly
        if (current.matchConfig && current.matchConfig.botRating !== botRating) {
          set({ matchConfig: { ...current.matchConfig, botRating } });
        }
        
        get().handleTimeout();
        if (!get().matchActive) return;

        if (coachMoveSan) {
          const { engine: currentEng, currentTurn, whiteTime, blackTime, increment, turnStartedAt } = get();
          const aiMoveObj = currentEng.makeMove(coachMoveSan);
          
          if (!aiMoveObj) throw new Error(`Invalid bot move: ${coachMoveSan}`);
          if (aiMoveObj) {
            const now = Date.now();
            const elapsed = turnStartedAt ? (now - turnStartedAt) / 1000 : 0;
            
            // Deduct bot's thinking time from its clock + apply increment
            if (currentTurn === 'w') {
              set({ whiteTime: Math.max(0, whiteTime - elapsed) + increment });
            } else {
              set({ blackTime: Math.max(0, blackTime - elapsed) + increment });
            }
            
            set({ 
              lastMove: { from: aiMoveObj.from, to: aiMoveObj.to },
              turnStartedAt: Date.now(), // Player's turn starts now
            });
            get().syncFromEngine();
            playMoveOutcome(aiMoveObj, get().status);
            
            if (get().engine.isGameOver) {
              get().checkGameOver();
            }
          }
        } else {
          // Backend returned null move — unexpected but recover gracefully
          throw new Error('The engine returned no move for an active position');
        }
      } catch (e) {
        console.error('Backend bot move failed:', e);
        if (get().matchActive && get().botRequestId === requestId && get().engine.fen === requestFen) {
          // Preserve the position and refund the failed request; retry resumes this turn.
          set({ engineError: true, turnStartedAt: null,
            whiteTime: state.whiteTime, blackTime: state.blackTime });
        }
      } finally {
        if (get().botRequestId === requestId) {
          set({ aiThinking: false });
        }
      }
    },
  };
});
