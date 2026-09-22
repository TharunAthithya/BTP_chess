import { useState, useRef, useEffect, useCallback } from 'react';
import { Chess } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { AnalyzeMoveResponse, LearningExplainResponse, CandidateMoveExplanation } from './types';

// Components
import { Sidebar, type MainNavMode } from './components/navigation/Sidebar';
import { GameSetupModal, type GameSetupConfig } from './components/gameplay/GameSetupModal';
import { BoardToolsMenu } from './components/gameplay/BoardToolsMenu';
import { CoachDrawer, type ChatMessage } from './components/gameplay/CoachDrawer';
import { MentorDashboard } from './components/mentor/MentorDashboard';
import { PlayerDashboard } from './components/PlayerDashboard';
import { GameReviewPanel } from './components/GameReviewPanel';
import { ImprovePage } from './components/ImprovePage';
import { AdaptiveTrainingSession } from './components/AdaptiveTrainingSession';
import { PromotionModal, type PendingPromotion } from './components/PromotionModal';
import { GameControls } from './components/GameControls';
import { MoveList } from './components/MoveList';
import { ChessClock } from './components/ChessClock';
import { Tooltip } from './components/ui/Tooltip';

// Services & Hooks
import { playMoveSound, playCaptureSound, playCheckSound, playCastleSound } from './services/soundEffects';
import { useDragAndDrop } from './hooks/useDragAndDrop';
import { useClickToMove } from './hooks/useClickToMove';
import { usePremove } from './hooks/usePremove';
import { useBoardPresentation } from './hooks/useBoardPresentation';
import { useAnnotations } from './hooks/useAnnotations';
import { useMoveHistory } from './hooks/useMoveHistory';
import { useChessClock } from './hooks/useChessClock';
import './App.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

function triggerMoveAudio(san: string) {
  if (san.includes('+') || san.includes('#')) {
    playCheckSound();
  } else if (san.includes('x')) {
    playCaptureSound();
  } else if (san === 'O-O' || san === 'O-O-O') {
    playCastleSound();
  } else {
    playMoveSound();
  }
}

function App() {
  const gameRef = useRef(new Chess());
  const [gameFen, setGameFen] = useState(gameRef.current.fen());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<AnalyzeMoveResponse | null>(null);
  const [difficulty, setDifficulty] = useState<string>('intermediate');

  // --- Username / Player Identity ---
  const [userId, setUserId] = useState<string>(() => localStorage.getItem('aura_user_id') || '');
  const [showUsernameModal, setShowUsernameModal] = useState<boolean>(() => !localStorage.getItem('aura_user_id'));
  const [usernameInput, setUsernameInput] = useState('');

  // --- Backend Health ---
  const [backendOnline, setBackendOnline] = useState<boolean>(true);

  // Application Main Navigation Mode
  const [mode, setMode] = useState<MainNavMode>('play');
  const [analysisSubMode, setAnalysisSubMode] = useState<'move' | 'review'>('move');

  // Game Setup vs Active Gameplay State
  const [showSetupModal, setShowSetupModal] = useState<boolean>(false);
  const [playerColor, setPlayerColor] = useState<'white' | 'black' | 'both'>('white');

  // Coach Drawer State
  const [isCoachDrawerOpen, setIsCoachDrawerOpen] = useState<boolean>(false);

  // Learning Mode State
  const [learningData, setLearningData] = useState<LearningExplainResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<CandidateMoveExplanation | null>(null);
  const [learningLoading, setLearningLoading] = useState(false);

  // Chat History & Inputs
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [aiMoveThinking, setAiMoveThinking] = useState(false);
  const [coachAnalysisPending, setCoachAnalysisPending] = useState(false);

  // Move highlight & Promotion
  const [lastMove, setLastMove] = useState<{ from: string; to: string } | null>(null);
  const [pendingPromotion, setPendingPromotion] = useState<PendingPromotion | null>(null);

  // Game end states
  const [manualGameEnd, setManualGameEnd] = useState<{ isEnded: boolean; title: string; subtitle: string } | null>(null);

  // Improve / Active Training Session
  const [activePracticeSession, setActivePracticeSession] = useState<any>(null);
  const [gameReviewStatus, setGameReviewStatus] = useState<'idle' | 'analyzing' | 'persisted' | 'error'>('idle');
  const [detectedWeaknessesCount, setDetectedWeaknessesCount] = useState<number>(0);

  const startPracticeSession = async (weaknessId: number) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/training/weaknesses/${weaknessId}/practice`, {
        method: 'POST',
        headers: { 'X-User-Id': userId }
      });
      if (res.ok) {
        const data = await res.json();
        setActivePracticeSession(data);
      }
    } catch (err) {
      console.error(err);
    }
  };

  // Guard: ensures each completed Play-vs-AI game is persisted exactly once.
  // Set to true immediately before the fetch; reset to false on new game start.
  const gameSavedRef = useRef<boolean>(false);

  // Eval history & History stepping
  const [evalHistory, setEvalHistory] = useState<{ move: string; cp: number }[]>([]);
  const [historyFens, setHistoryFens] = useState<string[]>([gameRef.current.fen()]);
  const [currentStep, setCurrentStep] = useState<number>(0);

  function stepTo(targetStep: number) {
    if (targetStep < 0 || targetStep >= historyFens.length) return;
    setCurrentStep(targetStep);
    setGameFen(historyFens[targetStep]);
  }

  // Game status calculations
  const isEngineGameOver = gameRef.current.isGameOver();
  const isGameOver = isEngineGameOver || (manualGameEnd?.isEnded ?? false);
  const isCheckmate = gameRef.current.isCheckmate();
  const isStalemate = gameRef.current.isStalemate();
  const activeTurn = gameRef.current.turn(); // 'w' or 'b'
  const winnerColor = isCheckmate ? (activeTurn === 'w' ? 'Black' : 'White') : null;

  // Move History Hook
  const { history, previewIndex, addMove, resetHistory, rewindToMove, popLastMove } = useMoveHistory(gameRef);

  // Annotations Hook
  const {
    arrows,
    squareHighlights,
    currentColor,
    setCurrentColor,
    colorPalette,
    toggleSquareHighlight,
    undoLastAnnotation,
    clearAllAnnotations,
  } = useAnnotations();

  // Clock Hook
  const handleTimeForfeit = useCallback((losingColor: 'w' | 'b') => {
    const winner = losingColor === 'w' ? 'Black' : 'White';
    setManualGameEnd({
      isEnded: true,
      title: `TIME FORFEIT! ${winner.toUpperCase()} WINS!`,
      subtitle: `${losingColor === 'w' ? 'White' : 'Black'} ran out of time.`,
    });
  }, []);

  const { whiteTime, blackTime, increment, isMuted, setIsMuted, resetClock } = useChessClock({
    gameRef,
    activeTurn,
    isGameOver,
    initialTimeSeconds: 300,
    incrementSeconds: 0,
    onTimeForfeit: handleTimeForfeit,
  });

  // Health check on mount
  useEffect(() => {
    const checkHealth = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/health`, { signal: AbortSignal.timeout(3000) });
        setBackendOnline(res.ok);
      } catch {
        setBackendOnline(false);
      }
    };
    checkHealth();
  }, []);

  // -----------------------------------------------------------------------
  // Game-completion persistence hook.
  // Fires when a Play-vs-AI game ends (checkmate / resign / stalemate / timeout).
  // Calls POST /api/review-game with the full PGN so the game is saved to
  // game_history and games_played is incremented exactly once.
  // -----------------------------------------------------------------------
  useEffect(() => {
    // Only persist interactive Play-vs-AI games.
    if (!isGameOver) return;
    if (mode !== 'play') return;

    // Idempotency guard: one game => one API call.
    if (gameSavedRef.current) return;

    // Skip if the game has no moves (e.g. board was reset before any move).
    const moveHistory = gameRef.current.history();
    if (moveHistory.length === 0) return;

    // Mark as saved BEFORE the async call to prevent concurrent duplicate calls.
    gameSavedRef.current = true;

    const pgn = gameRef.current.pgn();
    console.log(`[GAME] Persisting completed game for user "${userId}" (${moveHistory.length} moves)`);
    setGameReviewStatus('analyzing');

    fetch(`${API_BASE_URL}/api/review-game`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        pgn: pgn,
        difficulty: difficulty,
        user_id: userId || 'default_user',
        player_color: playerColor,
      }),
    })
      .then(async (res) => {
        if (!res.ok) {
          // Allow a retry on the next render cycle by resetting the guard.
          gameSavedRef.current = false;
          setGameReviewStatus('error');
          console.error(`[GAME] Persistence FAILED (HTTP ${res.status}) — game NOT saved to history.`);
        } else {
          const data = await res.json().catch(() => ({}));
          const count = data.detected_weaknesses?.length || 0;
          setDetectedWeaknessesCount(count);
          setGameReviewStatus('persisted');
          console.log(`[GAME] Game persisted successfully → games_played incremented. Detected weaknesses: ${count}`);
        }
      })
      .catch((err) => {
        // Network failure: reset guard so user can retry (e.g. navigate away and back).
        gameSavedRef.current = false;
        setGameReviewStatus('error');
        console.error('[GAME] Network error persisting game:', err);
      });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isGameOver]);
  // Note: intentionally omitting mode/userId/difficulty from deps.
  // Those values must be captured at game-end without the effect re-running on their change.

  // Keyboard Shortcuts
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) return;
      if (e.key === 'ArrowLeft') {
        setCurrentStep((prev) => {
          const next = Math.max(0, prev - 1);
          setGameFen(historyFens[next] || gameRef.current.fen());
          return next;
        });
      } else if (e.key === 'ArrowRight') {
        setCurrentStep((prev) => {
          const next = Math.min(historyFens.length - 1, prev + 1);
          setGameFen(historyFens[next] || gameRef.current.fen());
          return next;
        });
      } else if (e.key === 'Home') {
        setCurrentStep(0);
        setGameFen(historyFens[0] || gameRef.current.fen());
      } else if (e.key === 'End') {
        const last = historyFens.length - 1;
        setCurrentStep(last);
        setGameFen(historyFens[last] || gameRef.current.fen());
      } else if (e.key === 'f' || e.key === 'F') {
        setBoardOrientation((prev) => (prev === 'white' ? 'black' : 'white'));
      } else if (e.key === 'r' || e.key === 'R') {
        handleReset();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [historyFens]);

  function confirmUsername() {
    const name = usernameInput.trim().replace(/\s+/g, '_').toLowerCase() || 'player';
    
    // Auth isolation: Reset board, chat, and game flow state when a DIFFERENT user logs in
    if (name !== userId) {
        handleReset();
    }
    
    localStorage.setItem('aura_user_id', name);
    setUserId(name);
    setShowUsernameModal(false);
  }

  // Promotion Handler
  function completePromotion(piece: 'q' | 'r' | 'b' | 'n') {
    if (!pendingPromotion) return;
    const game = gameRef.current;
    const fenBefore = game.fen();
    try {
      const move = game.move({ from: pendingPromotion.sourceSquare, to: pendingPromotion.targetSquare, promotion: piece });
      if (move) {
        triggerMoveAudio(move.san);
        const postFen = game.fen();
        setGameFen(postFen);
        setHistoryFens((prev) => [...prev, postFen]);
        setCurrentStep((prev) => prev + 1);
        if (mode === 'play' || mode === 'train') {
          const moveNum = currentStep + 1;
          triggerAIMove(postFen);
          triggerMoveCoaching(postFen, move.san, moveNum);
        } else if (mode === 'analysis') {
          triggerAnalysis(fenBefore, move.san);
        }
      }
    } catch { /* ignore */ }
    setPendingPromotion(null);
  }

  // Fetch Learning Mode Candidate Explanations
  async function triggerLearningExplanation(fen: string) {
    setLearningLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/learning/explain-all-moves`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fen, difficulty, user_id: userId }),
      });
      if (!res.ok) throw new Error('Failed to fetch candidate move explanations.');
      const data: LearningExplainResponse = await res.json();
      setLearningData(data);
      if (data.candidate_moves && data.candidate_moves.length > 0) {
        setSelectedCandidate(data.candidate_moves[0]);
      } else {
        setSelectedCandidate(null);
      }
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to analyze candidate moves.');
    } finally {
      setLearningLoading(false);
    }
  }

  useEffect(() => {
    if (mode === 'learn') {
      triggerLearningExplanation(gameRef.current.fen());
    }
  }, [mode, difficulty]);

  // Live Move Analysis
  async function triggerAnalysis(fenBefore: string, sanMove: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/analyze-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fen: fenBefore, move: sanMove, difficulty, user_id: userId }),
      });
      if (!res.ok) throw new Error('Analysis failed.');
      const data: AnalyzeMoveResponse = await res.json();
      setResponse(data);
      setEvalHistory((prev) => [...prev, { move: sanMove, cp: data.analysis.evaluation_after_cp }]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to analysis engine.');
    } finally {
      setLoading(false);
    }
  }

  // Trigger Coach First Move (When playing Black)
  async function triggerCoachFirstMove() {
    setChatLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: gameRef.current.fen(),
          message: 'What is the recommended opening move for White?',
          history: [],
          difficulty,
          user_id: userId,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        const moveStr = data.coach_move || 'e4';
        try {
          const moveObj = gameRef.current.move(moveStr);
          if (moveObj) {
            const fenAfter = gameRef.current.fen();
            setGameFen(fenAfter);
            setLastMove({ from: moveObj.from, to: moveObj.to });
            addMove(moveObj.san, moveObj.from, moveObj.to, fenAfter);
            setHistoryFens((prev) => [...prev, fenAfter]);
            setCurrentStep((prev) => prev + 1);

            setChatHistory([
              {
                role: 'assistant',
                content: `🤖 AI Coach played White's opening move **${moveObj.san}**. It's your turn as Black!`,
              },
            ]);
          }
        } catch (e) {
          console.error('Failed to execute coach move:', e);
        }
      }
    } catch (err) {
      console.error(err);
    } finally {
      setChatLoading(false);
    }
  }

  // Send Training Chat Message
  async function sendTrainingChatMessage(messageText: string) {
    if (!messageText.trim() || chatLoading) return;
    const currentHistory = [...chatHistory];
    const newUserMsg: ChatMessage = { role: 'user', content: messageText };
    setChatHistory((prev) => [...prev, newUserMsg]);
    setChatInput('');
    setChatLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: gameRef.current.fen(),
          message: messageText,
          history: currentHistory.map((m) => ({ role: m.role, content: m.content })),
          difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) throw new Error('Failed to get coach response.');
      const data = await res.json();
      setChatHistory((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          whatIfMove: data.what_if_move,
          whatIfAnalysis: data.what_if_analysis,
          confidence_note: data.confidence_note,
        },
      ]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to communicate with AI coach.');
    } finally {
      setChatLoading(false);
    }
  }

  // Fast AI Move Generation Engine (Game-Critical, ~100-200ms)
  async function triggerAIMove(fenAfter: string) {
    setAiMoveThinking(true);
    setError(null);
    const fetchStart = performance.now();
    console.log(`[GAME] USER_MOVE_COMMITTED`);
    console.log(`[CLOCK] USER_CLOCK_STOP`);
    console.log(`[TURN] AI_TURN_STARTED`);
    console.log(`[CLOCK] AI_CLOCK_START`);
    console.log(`[AI] MOVE_GENERATION_START for FEN: ${fenAfter.slice(0, 20)}...`);

    try {
      const res = await fetch(`${API_BASE_URL}/api/ai/move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: fenAfter,
          difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) throw new Error('Failed to get AI move.');
      const data = await res.json();
      const fetchEnd = performance.now();
      const durationMs = fetchEnd - fetchStart;
      console.log(`[ENGINE] AI_SEARCH_END - Selected: '${data.coach_move}' in ${data.search_duration_ms}ms (Total HTTP: ${durationMs.toFixed(0)}ms)`);

      if (playerColor !== 'both' && data.coach_move && !gameRef.current.isGameOver()) {
        try {
          console.log(`[AI] MOVE_SELECTED: ${data.coach_move}`);
          const coachMoveObj = gameRef.current.move(data.coach_move);
          if (coachMoveObj) {
            triggerMoveAudio(coachMoveObj.san);
            const postCoachFen = gameRef.current.fen();
            setGameFen(postCoachFen);
            setLastMove({ from: coachMoveObj.from, to: coachMoveObj.to });
            addMove(coachMoveObj.san, coachMoveObj.from, coachMoveObj.to, postCoachFen);
            setHistoryFens((prev) => [...prev, postCoachFen]);
            setCurrentStep((prev) => prev + 1);

            console.log(`[GAME] AI_MOVE_COMMITTED: ${coachMoveObj.san}`);
            console.log(`[CLOCK] AI_CLOCK_STOP`);
            console.log(`[TURN] USER_TURN_STARTED`);
            console.log(`[CLOCK] USER_CLOCK_START`);

            if (gameRef.current.isCheckmate()) {
              setChatHistory((prev) => [
                ...prev,
                { role: 'assistant', content: `🤖 AI Coach played **${coachMoveObj.san}** delivering **CHECKMATE!**` },
              ]);
            }
          }
        } catch (err) {
          console.error('Failed to apply coach move:', err);
        }
      }
    } catch (err: any) {
      console.error('[AI] Move generation error:', err);
      setError(err.message || 'Failed to process AI move.');
    } finally {
      setAiMoveThinking(false);
    }
  }

  // Asynchronous Player Move Coaching Analysis (Non-Blocking, ~2-5s)
  async function triggerMoveCoaching(fenAfter: string, sanMove: string, moveNum: number) {
    setCoachAnalysisPending(true);
    const userMsgText = `I played ${sanMove}.`;
    const currentHistory = [...chatHistory];

    setChatHistory((prev) => [
      ...prev,
      { role: 'user', content: userMsgText },
      { role: 'assistant', content: 'Analyzing your move...', pending: true, moveNumber: moveNum },
    ]);

    console.log(`[COACH] ANALYSIS_START for Move #${moveNum}: ${sanMove}`);
    const t0 = performance.now();

    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: fenAfter,
          message: userMsgText,
          history: currentHistory.map((m) => ({ role: m.role, content: m.content })),
          difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) throw new Error('Failed to analyze move.');
      const data = await res.json();
      const elapsed = performance.now() - t0;
      console.log(`[GEMINI] COACHING_END in ${elapsed.toFixed(0)}ms for Move #${moveNum}`);

      setChatHistory((prev) => {
        return prev.map((msg) => {
          if (msg.role === 'assistant' && msg.pending && msg.moveNumber === moveNum) {
            return {
              role: 'assistant',
              content: data.answer,
              whatIfMove: data.what_if_move,
              whatIfAnalysis: data.what_if_analysis,
              confidence_note: data.confidence_note,
              pending: false,
              moveNumber: moveNum,
            };
          }
          return msg;
        });
      });
      console.log(`[COACH] ANALYSIS_PERSISTED for Move #${moveNum}`);
    } catch (err: any) {
      console.error('[COACH] Analysis error:', err);
      setChatHistory((prev) =>
        prev.map((msg) =>
          msg.role === 'assistant' && msg.pending && msg.moveNumber === moveNum
            ? { role: 'assistant', content: 'Coaching analysis temporarily unavailable.', pending: false, moveNumber: moveNum }
            : msg
        )
      );
    } finally {
      setCoachAnalysisPending(false);
    }
  }

  // Central Move Execution Handler
  const executeMove = useCallback(
    (sourceSquare: string, targetSquare: string, promotionPiece?: string) => {
      if (loading || aiMoveThinking || learningLoading || isGameOver) return false;

      const game = gameRef.current;
      const fenBefore = game.fen();
      const currentTurn = game.turn();

      const pieceOnSource = game.get(sourceSquare as any);
      const isPawn = pieceOnSource && pieceOnSource.type === 'p';
      const isPromotionRank =
        (currentTurn === 'w' && targetSquare[1] === '8') ||
        (currentTurn === 'b' && targetSquare[1] === '1');

      if (isPawn && isPromotionRank && !promotionPiece) {
        setPendingPromotion({ sourceSquare, targetSquare, color: currentTurn });
        return true;
      }

      try {
        const move = game.move({ from: sourceSquare, to: targetSquare, promotion: promotionPiece || 'q' });
        if (!move) return false;

        console.log(`[CLOCK] Player move committed (${move.san}). Turn switched to ${game.turn() === 'w' ? 'White' : 'Black'}.`);
        triggerMoveAudio(move.san);
        const fenAfter = game.fen();
        setGameFen(fenAfter);
        setLastMove({ from: sourceSquare, to: targetSquare });
        addMove(move.san, sourceSquare, targetSquare, fenAfter);
        setHistoryFens((prev) => [...prev, fenAfter]);
        const moveNum = currentStep + 1;
        setCurrentStep(moveNum);

        if (mode === 'play' || mode === 'train') {
          triggerAIMove(fenAfter);
          triggerMoveCoaching(fenAfter, move.san, moveNum);
        } else if (mode === 'learn') {
          triggerLearningExplanation(fenAfter);
        } else {
          triggerAnalysis(fenBefore, move.san);
        }
        return true;
      } catch {
        return false;
      }
    },
    [loading, aiMoveThinking, learningLoading, isGameOver, mode, addMove, currentStep]
  );

  // Hooks Integration
  const { canDragPiece, handlePieceDrop } = useDragAndDrop({
    gameRef, playerColor, isGameOver, loading, chatLoading: aiMoveThinking, learningLoading, onExecuteMove: executeMove,
  });

  const { selectedSquare, handleSquareClick } = useClickToMove({
    gameRef, playerColor, isGameOver, loading, chatLoading: aiMoveThinking, learningLoading, onExecuteMove: executeMove,
    onCheckPromotion: (src, tgt) => {
      const p = gameRef.current.get(src as any);
      if (p && p.type === 'p') {
        const turn = gameRef.current.turn();
        if ((turn === 'w' && tgt[1] === '8') || (turn === 'b' && tgt[1] === '1')) {
          setPendingPromotion({ sourceSquare: src, targetSquare: tgt, color: turn });
          return true;
        }
      }
      return false;
    },
  });

  const { premove, premoveSource, clearPremove, handlePremoveSquareClick } = usePremove({
    gameRef, gameFen, playerColor, isGameOver, onExecuteMove: executeMove,
  });

  const { boardOrientation, setBoardOrientation, toggleBoardOrientation, showNotation, toggleShowNotation, squareStyles } =
    useBoardPresentation({
      gameRef, gameFen, selectedSquare, premove, premoveSource, lastMove, customHighlights: squareHighlights,
    });

  // Takeback Handler
  const handleExecuteTakeback = useCallback(() => {
    const game = gameRef.current;
    try {
      const undone = game.undo();
      if (undone) {
        const newFen = game.fen();
        setGameFen(newFen);
        popLastMove();
        setResponse(null);
        setError(null);
      }
    } catch (e) {
      console.error('Takeback failed:', e);
    }
  }, [popLastMove]);

  // Reset Handler
  function handleReset() {
    // Reset persistence guard so the next game is saved independently.
    gameSavedRef.current = false;
    setGameReviewStatus('idle');
    setDetectedWeaknessesCount(0);

    gameRef.current = new Chess();
    const startFen = gameRef.current.fen();
    setGameFen(startFen);
    setHistoryFens([startFen]);
    setCurrentStep(0);
    setResponse(null);
    setError(null);
    setLoading(false);
    setChatLoading(false);
    setLearningData(null);
    setSelectedCandidate(null);
    setLastMove(null);
    resetHistory();
    clearPremove();
    clearAllAnnotations();
    setManualGameEnd(null);
    resetClock();
    setEvalHistory([]);
    setPendingPromotion(null);

    if (mode === 'learn') {
      triggerLearningExplanation(startFen);
    } else if (mode === 'play' || mode === 'train') {
      if (playerColor === 'black') {
        setBoardOrientation('black');
        setChatHistory([{ role: 'assistant', content: 'Playing as Black against Aura AI...' }]);
        triggerCoachFirstMove();
      } else {
        setBoardOrientation('white');
        setChatHistory([{ role: 'assistant', content: 'Playing as White against Aura AI. Make your opening move!' }]);
      }
    } else {
      setChatHistory([]);
      setBoardOrientation('white');
    }
  }

  // Start game from Pre-Game Setup Modal
  function handleStartFromSetup(config: GameSetupConfig) {
    setShowSetupModal(false);
    setDifficulty(config.difficulty);
    setPlayerColor(config.playerColor);
    resetClock(config.timeSeconds, config.incrementSeconds);
    handleReset();
  }

  function formatEval(cp: number) {
    const pawns = (cp / 100).toFixed(2);
    return cp >= 0 ? `+${pawns}` : pawns;
  }

  function getBadgeClass(cls: string) {
    const c = cls.toLowerCase();
    if (['best', 'excellent', 'good'].includes(c)) return 'badge-success';
    if (['book', 'forced'].includes(c)) return 'badge-info';
    if (c === 'inaccuracy') return 'badge-warning';
    if (['mistake', 'blunder'].includes(c)) return 'badge-danger';
    return 'badge-neutral';
  }

  return (
    <div className="aura-layout">
      {/* User Setup Modal */}
      {showUsernameModal && (
        <div className="modal-overlay">
          <div className="username-modal">
            <div className="username-modal-icon">⚡</div>
            <h2>Welcome to Aura Chess AI</h2>
            <p>Enter your player name for personalized coaching & tracking.</p>
            <input
              type="text"
              className="username-input"
              placeholder="e.g. Magnus, knight_rider, player1..."
              value={usernameInput}
              onChange={(e) => setUsernameInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && confirmUsername()}
              autoFocus
            />
            <button className="btn-aura-action" onClick={confirmUsername}>
              🚀 Enter Platform
            </button>
          </div>
        </div>
      )}

      {/* Pre-Game Setup Modal */}
      {showSetupModal && (
        <GameSetupModal
          onStartGame={handleStartFromSetup}
          onCancel={() => setShowSetupModal(false)}
          initialConfig={{ difficulty, playerColor }}
        />
      )}

      {/* Promotion Dialog */}
      {pendingPromotion && (
        <PromotionModal
          promotion={pendingPromotion}
          onSelect={completePromotion}
          onCancel={() => setPendingPromotion(null)}
        />
      )}

      {/* Backend Offline Banner */}
      {!backendOnline && (
        <div className="backend-offline-banner">
          ⚠️ Backend server offline — launch FastAPI to activate Stockfish & Gemini AI.
        </div>
      )}

      {/* 1. Left Navigation Sidebar */}
      <Sidebar
        mode={mode}
        onSelectMode={(newMode) => {
          setMode(newMode);
          if (newMode === 'play') setShowSetupModal(true);
        }}
        userId={userId}
        onChangeUser={() => setShowUsernameModal(true)}
        difficulty={difficulty}
        onDifficultyChange={setDifficulty}
      />

      {/* 2. Main Content Stage */}
      <main className="aura-main">
        {mode === 'improve' ? (
          <div className="full-width-panel">
            {activePracticeSession ? (
              <AdaptiveTrainingSession 
                userId={userId} 
                sessionData={activePracticeSession}
                onExit={() => setActivePracticeSession(null)}
              />
            ) : (
              <ImprovePage 
                userId={userId} 
                onStartPractice={startPracticeSession} 
              />
            )}
          </div>
        ) : mode === 'progress' ? (
          <div className="full-width-panel">
            <PlayerDashboard userId={userId} apiBaseUrl={API_BASE_URL} />
          </div>
        ) : mode === 'mentor' ? (
          <div className="full-width-panel">
            <MentorDashboard userId={userId} apiBaseUrl={API_BASE_URL} />
          </div>
        ) : (
          <div className="stage-container">
            {/* Center Stage: Chessboard Area */}
            <section className="board-stage">
              {/* Opponent & Runtime Info Header */}
              <div className="game-status-header">
                <div className="opponent-info">
                  <span className="opponent-icon">🤖</span>
                  <div className="opponent-text">
                    <span className="opponent-name">
                      {playerColor === 'both' ? 'Sandbox Environment' : 'Aura AI Coach'}
                    </span>
                    <span className="opponent-meta">
                      {playerColor === 'both'
                        ? 'Free Board Manipulation & Analysis'
                        : `Difficulty: ${difficulty.charAt(0).toUpperCase() + difficulty.slice(1)}`}
                    </span>
                  </div>
                </div>

                <div className="header-action-group">
                  <Tooltip content="Configure game parameters (Side, Time, Difficulty)" position="bottom">
                    <button className="btn-setup-trigger" onClick={() => setShowSetupModal(true)}>
                      ⚙️ Match Setup
                    </button>
                  </Tooltip>

                  <BoardToolsMenu
                    colorPalette={colorPalette}
                    currentColor={currentColor}
                    onSelectColor={setCurrentColor}
                    onUndo={undoLastAnnotation}
                    onClear={clearAllAnnotations}
                    onFlipBoard={toggleBoardOrientation}
                    boardOrientation={boardOrientation}
                    showNotation={showNotation}
                    onToggleNotation={toggleShowNotation}
                  />
                </div>
              </div>

              {/* Chess Clock Component */}
              <ChessClock
                whiteTime={whiteTime}
                blackTime={blackTime}
                activeTurn={activeTurn}
                increment={increment}
                isMuted={isMuted}
                onToggleMute={() => setIsMuted(!isMuted)}
                onPresetChange={(sec, inc) => resetClock(sec, inc)}
              />

              {/* Game Over Modal */}
              {isGameOver && (
                <div className={`checkmate-modal ${isCheckmate ? 'checkmate' : 'draw'}`}>
                  <div className="modal-card">
                    <div className="modal-icon">{isCheckmate ? '👑 🏆' : manualGameEnd ? '🏁' : '🤝'}</div>
                    <h2>
                      {manualGameEnd
                        ? manualGameEnd.title
                        : isCheckmate
                        ? `CHECKMATE! ${winnerColor} WINS!`
                        : 'GAME OVER - DRAW'}
                    </h2>
                    <p>
                      {manualGameEnd
                        ? manualGameEnd.subtitle
                        : isCheckmate
                        ? `${activeTurn === 'w' ? 'White' : 'Black'} King is checkmated.`
                        : isStalemate
                        ? 'Stalemate reached.'
                        : 'Draw condition met.'}
                    </p>

                    {/* Stockfish & Weakness Persistence Status */}
                    <div style={{ margin: '14px 0', padding: '10px 14px', borderRadius: '8px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)' }}>
                      {gameReviewStatus === 'analyzing' && (
                        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', color: '#60a5fa' }}>
                          <span>Analyzing game with Stockfish & saving weaknesses...</span>
                        </div>
                      )}
                      {gameReviewStatus === 'persisted' && (
                        <div style={{ color: '#34d399' }}>
                          ✓ Analysis complete & weaknesses saved to database!
                          {detectedWeaknessesCount > 0 && ` (${detectedWeaknessesCount} tactical issue${detectedWeaknessesCount === 1 ? '' : 's'} identified)`}
                        </div>
                      )}
                      {gameReviewStatus === 'error' && (
                        <div style={{ color: '#f87171' }}>
                          ⚠️ Could not complete game analysis.
                        </div>
                      )}
                      {gameReviewStatus === 'idle' && (
                        <div style={{ color: '#9ca3af', fontSize: '0.9em' }}>
                          Game completed.
                        </div>
                      )}
                    </div>

                    <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', flexWrap: 'wrap' }}>
                      <button
                        className="btn-aura-action"
                        style={{ background: '#3b82f6', color: '#fff' }}
                        disabled={gameReviewStatus === 'analyzing'}
                        onClick={() => {
                          setMode('improve');
                        }}
                      >
                        🎯 Improve Weaknesses
                      </button>
                      <button className="btn-aura-action" onClick={() => setShowSetupModal(true)}>
                        ↺ Rematch / New Setup
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {/* Chessboard Frame */}
              <div className="board-halo-wrapper">
                <div className="board-frame">
                  <Chessboard
                    options={{
                      position: previewIndex !== null && history[previewIndex] ? history[previewIndex].fen : gameFen,
                      boardOrientation,
                      allowDragging: !loading && !chatLoading && !learningLoading && !isGameOver && previewIndex === null,
                      showNotation,
                      squareStyles,
                      arrows,
                      canDragPiece,
                      onPieceDrop: ({ piece, sourceSquare, targetSquare }) =>
                        handlePieceDrop({ sourceSquare, targetSquare, piece }),
                      onSquareClick: ({ square }) => {
                        const currentTurn = gameRef.current.turn();
                        const isPlayerTurn =
                          playerColor === 'both' ||
                          (playerColor === 'white' && currentTurn === 'w') ||
                          (playerColor === 'black' && currentTurn === 'b');
                        if (isPlayerTurn) {
                          handleSquareClick({ square });
                        } else {
                          handlePremoveSquareClick(square);
                        }
                      },
                      onSquareRightClick: ({ square }) => {
                        toggleSquareHighlight(square);
                      },
                      boardStyle: {
                        borderRadius: '8px',
                        boxShadow: '0 15px 35px rgba(0, 0, 0, 0.6)',
                      },
                      darkSquareStyle: { backgroundColor: '#b58863' },
                      lightSquareStyle: { backgroundColor: '#f0d9b5' },
                    }}
                  />
                  {(loading || aiMoveThinking || learningLoading) && (
                    <div className="board-loading-overlay">
                      <div className="gold-spinner"></div>
                      <p>
                        {loading
                          ? 'Stockfish calculating...'
                          : learningLoading
                          ? 'Evaluating candidate lines...'
                          : 'Aura AI thinking...'}
                      </p>
                    </div>
                  )}
                </div>
              </div>

              {/* Turn Bar */}
              <div className="turn-bar">
                <div className="turn-bar-info">
                  <div className="turn-pulse-dot" />
                  <span>
                    Active Turn: <strong>{gameRef.current.turn() === 'w' ? 'White' : 'Black'}</strong>
                  </span>
                </div>
                {isCheckmate && <span className="tag-checkmate">CHECKMATE</span>}
                {isStalemate && <span className="tag-draw">STALEMATE</span>}
              </div>

              {/* Game Controls */}
              <GameControls
                isGameOver={isGameOver}
                playerColor={playerColor}
                canTakeback={mode === 'play' || mode === 'train' || playerColor === 'both'}
                onOfferDraw={() => console.log('Draw offered')}
                onAcceptDraw={() => console.log('Draw accepted')}
                onDeclineDraw={() => console.log('Draw declined')}
                onResign={() => console.log('Resign requested')}
                onRequestTakeback={() => console.log('Takeback requested')}
                onApproveTakeback={() => console.log('Takeback approved')}
                onConfirmResign={() => {
                  const resigningColor = playerColor === 'black' ? 'Black' : 'White';
                  const winner = resigningColor === 'White' ? 'Black' : 'White';
                  setManualGameEnd({
                    isEnded: true,
                    title: `RESIGNATION - ${winner.toUpperCase()} WINS!`,
                    subtitle: `${resigningColor} resigned the game.`,
                  });
                }}
                onConfirmDrawAccept={() => {
                  setManualGameEnd({
                    isEnded: true,
                    title: 'GAME DRAWN',
                    subtitle: 'Draw agreed by mutual consent.',
                  });
                }}
                onExecuteTakeback={handleExecuteTakeback}
              />

              {/* Move Stepping Bar */}
              <div className="stepping-bar">
                <button
                  className="step-btn"
                  onClick={() => stepTo(0)}
                  disabled={currentStep <= 0}
                  title="Start Position (Home)"
                >⏮</button>
                <button
                  className="step-btn"
                  onClick={() => stepTo(currentStep - 1)}
                  disabled={currentStep <= 0}
                  title="Previous Move (←)"
                >◀</button>
                <div className="step-indicator">
                  <span>{currentStep === 0 ? 'Start' : `Move ${currentStep} / ${historyFens.length - 1}`}</span>
                </div>
                <button
                  className="step-btn"
                  onClick={() => stepTo(currentStep + 1)}
                  disabled={currentStep >= historyFens.length - 1}
                  title="Next Move (→)"
                >▶</button>
                <button
                  className="step-btn"
                  onClick={() => stepTo(historyFens.length - 1)}
                  disabled={currentStep >= historyFens.length - 1}
                  title="Latest Move (End)"
                >⏭</button>
              </div>
            </section>

            {/* Right Stage: Secondary Action & Analysis Panel */}
            <aside className="aura-panel">
              {error && (
                <div className="panel-error">
                  <h4>⚠️ Alert</h4>
                  <p>{error}</p>
                </div>
              )}

              {/* Move List Component */}
              <MoveList
                history={history}
                previewIndex={previewIndex}
                onSelectMove={(idx) => rewindToMove(idx)}
              />

              {/* Learn Mode: Candidate Move Explainer */}
              {mode === 'learn' && (
                <div className="panel-mode-view">
                  <div className="panel-header">
                    <h3>🎓 Candidate Move Explainer</h3>
                    <p className="panel-sub">Evaluate all legal candidate lines calculated by Stockfish & Gemini.</p>
                  </div>

                  {learningData && (
                    <div className="learning-body">
                      <div className="summary-box">
                        <h4>💡 Position Overview</h4>
                        <p>{learningData.overall_position_summary}</p>
                        <div className="tip-callout">
                          <strong>Coach Tip:</strong> {learningData.coaching_tip}
                        </div>
                      </div>

                      <div className="cand-selector">
                        <h4>Select Candidate Move:</h4>
                        <div className="cand-grid">
                          {learningData.candidate_moves.map((cand) => (
                            <button
                              key={cand.rank}
                              className={`cand-card ${selectedCandidate?.rank === cand.rank ? 'selected' : ''}`}
                              onClick={() => setSelectedCandidate(cand)}
                            >
                              <span className="cand-num">#{cand.rank}</span>
                              <span className="cand-move">{cand.move_san}</span>
                              <span className={`badge ${getBadgeClass(cand.classification)}`}>
                                {cand.classification.toUpperCase()}
                              </span>
                              <span className="cand-eval">{formatEval(cand.evaluation_cp)}</span>
                            </button>
                          ))}
                        </div>
                      </div>

                      {selectedCandidate && (
                        <div className="cand-detail">
                          <div className="detail-top">
                            <h3>Candidate #{selectedCandidate.rank}: <span className="highlight-san">{selectedCandidate.move_san}</span></h3>
                            <span className={`badge ${getBadgeClass(selectedCandidate.classification)}`}>
                              {selectedCandidate.classification.toUpperCase()} ({formatEval(selectedCandidate.evaluation_cp)})
                            </span>
                          </div>

                          <div className="detail-block">
                            <h4>🎯 Strategic Objective</h4>
                            <p>{selectedCandidate.strategic_objective}</p>
                          </div>

                          <div className="pros-cons-grid">
                            <div className="pro-box">
                              <h4>✅ Key Advantages</h4>
                              <ul>
                                {selectedCandidate.pros.map((p, idx) => (
                                  <li key={idx}>{p}</li>
                                ))}
                              </ul>
                            </div>
                            <div className="con-box">
                              <h4>⚠️ Drawbacks</h4>
                              <ul>
                                {selectedCandidate.cons.map((c, idx) => (
                                  <li key={idx}>{c}</li>
                                ))}
                              </ul>
                            </div>
                          </div>

                          <div className="detail-block">
                            <h4>📊 Engine Principal Variation</h4>
                            <div className="pv-flow">
                              {selectedCandidate.pv_san.map((m, idx) => (
                                <span key={idx} className="pv-tag">{m}</span>
                              ))}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* Train Mode: Practice & What-If Sandbox */}
              {mode === 'train' && (
                <div className="panel-mode-view">
                  <div className="panel-header">
                    <h3>🏋️ Practice & What-If Sandbox</h3>
                    <p className="panel-sub">Simulate hypothetical moves and get instant grounded tactical analysis.</p>
                  </div>
                  {/* Chat Interface embedded */}
                  <div className="chat-interface">
                    <div className="chat-messages-container">
                      {chatHistory.map((msg, index) => (
                        <div key={index} className={`chat-bubble-wrapper ${msg.role}`}>
                          <div className="chat-bubble">
                            <div className="bubble-content">{msg.content}</div>
                            {msg.whatIfAnalysis && (
                              <div className="what-if-card">
                                <div className="what-if-top">
                                  <span className={`badge ${getBadgeClass(msg.whatIfAnalysis.classification || 'neutral')}`}>
                                    {msg.whatIfAnalysis.classification?.toUpperCase()}
                                  </span>
                                  <span>Hypothetical: <strong>{msg.whatIfMove}</strong></span>
                                </div>
                                <div className="what-if-body">
                                  <div>Before: {formatEval(msg.whatIfAnalysis.evaluation_before_cp)} | After: {formatEval(msg.whatIfAnalysis.evaluation_after_cp)}</div>
                                  <div>Engine Best: <strong>{msg.whatIfAnalysis.best_move}</strong></div>
                                </div>
                              </div>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>

                    <form
                      className="chat-input-form"
                      onSubmit={(e) => {
                        e.preventDefault();
                        sendTrainingChatMessage(chatInput);
                      }}
                    >
                      <input
                        type="text"
                        placeholder="e.g. 'What if I play Nf3?'"
                        value={chatInput}
                        onChange={(e) => setChatInput(e.target.value)}
                        disabled={chatLoading}
                      />
                      <button type="submit" className="btn-aura-action" disabled={chatLoading || !chatInput.trim()}>
                        Send
                      </button>
                    </form>
                  </div>
                </div>
              )}

              {/* Analyze Mode: Stockfish Review */}
              {mode === 'analysis' && (
                <div className="panel-mode-view">
                  <div className="analysis-sub-tabs">
                    <button
                      className={`sub-tab-btn ${analysisSubMode === 'move' ? 'active' : ''}`}
                      onClick={() => setAnalysisSubMode('move')}
                    >🔍 Live Stockfish Analysis</button>
                    <button
                      className={`sub-tab-btn ${analysisSubMode === 'review' ? 'active' : ''}`}
                      onClick={() => setAnalysisSubMode('review')}
                    >📋 PGN Game Review</button>
                  </div>

                  {analysisSubMode === 'move' && (
                    <>
                      {/* Eval Sparkline */}
                      {evalHistory.length >= 2 && (() => {
                        const W = 300, H = 80, PAD = 8;
                        const vals = evalHistory.map((e) => e.cp);
                        const minV = Math.max(-800, Math.min(...vals));
                        const maxV = Math.min(800, Math.max(...vals));
                        const range = Math.max(200, maxV - minV);
                        const toX = (i: number) => PAD + (i / (vals.length - 1)) * (W - PAD * 2);
                        const toY = (v: number) => PAD + (1 - (Math.max(minV, Math.min(maxV, v)) - minV) / range) * (H - PAD * 2);
                        const zeroY = toY(0);
                        const pts = vals.map((v, i) => `${toX(i)},${toY(v)}`).join(' ');
                        const area = `${toX(0)},${H - PAD} ${pts} ${toX(vals.length - 1)},${H - PAD}`;
                        return (
                          <div className="eval-sparkline-wrap">
                            <span className="eval-sparkline-label">Eval Curve</span>
                            <svg viewBox={`0 0 ${W} ${H}`} className="eval-sparkline-svg" preserveAspectRatio="none">
                              <line x1={PAD} y1={zeroY} x2={W - PAD} y2={zeroY} stroke="rgba(255,255,255,0.12)" strokeWidth="1" strokeDasharray="3,3" />
                              <polygon points={area} fill="rgba(99,102,241,0.12)" />
                              <polyline points={pts} fill="none" stroke="rgba(139,92,246,0.85)" strokeWidth="1.5" strokeLinejoin="round" />
                            </svg>
                          </div>
                        );
                      })()}

                      {!response && !error && (
                        <div className="empty-analysis">
                          <div className="empty-icon">🔍</div>
                          <h3>Make a Move on the Board</h3>
                          <p>Stockfish evaluates the position and Gemini provides grounded coaching notes.</p>
                        </div>
                      )}

                      {response && (
                        <div className="analysis-results">
                          <div className="eval-summary-header">
                            <span className={`badge ${getBadgeClass(response.analysis.classification)}`}>
                              {response.analysis.classification.toUpperCase()}
                            </span>
                            <div className="move-summary-title">"{response.coaching.summary}"</div>
                          </div>

                          <div className="eval-stats-row">
                            <div className="eval-stat-box">
                              <span>Evaluation Before</span>
                              <strong>{formatEval(response.analysis.evaluation_before_cp)}</strong>
                            </div>
                            <div className="eval-stat-box">
                              <span>Evaluation After</span>
                              <strong>{formatEval(response.analysis.evaluation_after_cp)}</strong>
                            </div>
                            <div className="eval-stat-box">
                              <span>Position Loss</span>
                              <strong className="loss">-{response.analysis.centipawn_loss} pts</strong>
                            </div>
                          </div>

                          <div className="coaching-cards">
                            {response.analysis.player_move !== response.analysis.best_move && response.coaching.why_played_move_is_weaker && (
                              <div className="coach-card weaker">
                                <h4>Why Played Move is Weaker</h4>
                                <p>{response.coaching.why_played_move_is_weaker}</p>
                              </div>
                            )}

                            <div className="coach-card better">
                              <h4>Why Engine Move is Better</h4>
                              <p>{response.coaching.why_best_move_is_better}</p>
                            </div>

                            <div className="coach-card concept">
                              <h4>💡 Key Concept</h4>
                              <p>{response.coaching.key_concept}</p>
                            </div>
                          </div>
                        </div>
                      )}
                    </>
                  )}

                  {analysisSubMode === 'review' && (
                    <GameReviewPanel apiBaseUrl={API_BASE_URL} difficulty={difficulty} userId={userId} />
                  )}
                </div>
              )}
            </aside>
          </div>
        )}
      </main>

      {/* Collapsible Coach Drawer for Play & Train Modes */}
      {(mode === 'play' || mode === 'train') && (
        <CoachDrawer
          isOpen={isCoachDrawerOpen}
          onToggleOpen={() => setIsCoachDrawerOpen(!isCoachDrawerOpen)}
          chatHistory={chatHistory}
          chatInput={chatInput}
          onChatInputChange={setChatInput}
          onSendMessage={sendTrainingChatMessage}
          chatLoading={chatLoading || coachAnalysisPending}
          difficulty={difficulty}
          latestResponse={response}
        />
      )}
    </div>
  );
}

export default App;
