import { create } from 'zustand';
import type { ChessMove, GameStatus, PieceInfo, PlayerColor } from '../types/chess.types';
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
      set({ viewIndex: index });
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
      if (!matchActive || status === 'checkmate' || status === 'stalemate' || status === 'draw') return;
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
      });
    },

    checkGameOver: () => {
      // Compute final times before stopping the clock
      const { whiteTime, blackTime, turnStartedAt, currentTurn, engine: eng, matchConfig, status } = get();
      const now = Date.now();
      const elapsed = turnStartedAt ? (now - turnStartedAt) / 1000 : 0;
      const finalWhite = currentTurn === 'w' ? Math.max(0, whiteTime - elapsed) : whiteTime;
      const finalBlack = currentTurn === 'b' ? Math.max(0, blackTime - elapsed) : blackTime;

      set({ 
        matchActive: false, 
        turnStartedAt: null,
        whiteTime: finalWhite,
        blackTime: finalBlack,
      });
      
      const pgn = eng.pgn;
      CoachAPI.reviewGame({
        pgn,
        user_id: localStorage.getItem('aura_user_id') || 'default_user',
        player_color: matchConfig?.actualPlayerColor === 'w' ? 'white' : 'black',
        white_time_left: Math.floor(finalWhite),
        black_time_left: Math.floor(finalBlack),
        outcome: status === 'draw' || status === 'stalemate'
          ? 'draw'
          : (currentTurn === matchConfig?.actualPlayerColor ? 'loss' : 'win'),
        bot_rating: matchConfig?.botRating ?? null,
      }).catch(e => console.error('Game persistence failed', e));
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
