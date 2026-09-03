import { useState, useRef, useEffect, useCallback } from 'react';
import { Chess } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { AnalyzeMoveResponse, LearningExplainResponse, CandidateMoveExplanation } from './types';
import { PlayerDashboard } from './components/PlayerDashboard';
import { CacheDashboard } from './components/CacheDashboard';
import { CoachLabDashboard } from './components/coach-lab/CoachLabDashboard';
import { PromotionModal, type PendingPromotion } from './components/PromotionModal';
import { GameControls } from './components/GameControls';
import { MoveList } from './components/MoveList';
import { ChessClock } from './components/ChessClock';
import { GameReviewPanel } from './components/GameReviewPanel';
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

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  whatIfMove?: string | null;
  whatIfAnalysis?: any;
  confidence_note?: string;
}

type AppMode = 'play' | 'learn' | 'train' | 'analysis' | 'insights' | 'performance' | 'coach-lab';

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

  // Application Modes
  const [mode, setMode] = useState<AppMode>('play');
  // Analysis sub-mode: 'move' for live analysis, 'review' for PGN review
  const [analysisSubMode, setAnalysisSubMode] = useState<'move' | 'review'>('move');

  // Learning Mode State
  const [learningData, setLearningData] = useState<LearningExplainResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<CandidateMoveExplanation | null>(null);
  const [learningLoading, setLearningLoading] = useState(false);

  // Training Player Color
  const [playerColor, setPlayerColor] = useState<'white' | 'black' | 'both'>('white');

  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);

  // State for last move highlight (Features 10 & 11)
  const [lastMove, setLastMove] = useState<{ from: string; to: string } | null>(null);

  // State for pending promotion (Feature 4)
  const [pendingPromotion, setPendingPromotion] = useState<PendingPromotion | null>(null);

  // State for manual game end (Resign / Draw / Time Forfeit)
  const [manualGameEnd, setManualGameEnd] = useState<{ isEnded: boolean; title: string; subtitle: string } | null>(null);

  // Move list for PGN notation panel
  const [moveList, setMoveList] = useState<string[]>([]);

  // Eval history for analysis mode chart
  const [evalHistory, setEvalHistory] = useState<{ move: string; cp: number }[]>([]);

  // History FEN array & Step index for move stepping & replay
  const [historyFens, setHistoryFens] = useState<string[]>([gameRef.current.fen()]);
  const [currentStep, setCurrentStep] = useState<number>(0);

  function stepTo(targetStep: number) {
    if (targetStep < 0 || targetStep >= historyFens.length) return;
    setCurrentStep(targetStep);
    setGameFen(historyFens[targetStep]);
  }

  const chatEndRef = useRef<HTMLDivElement>(null);

  // Game status calculations
  const isEngineGameOver = gameRef.current.isGameOver();
  const isGameOver = isEngineGameOver || (manualGameEnd?.isEnded ?? false);
  const isCheckmate = gameRef.current.isCheckmate();
  const isStalemate = gameRef.current.isStalemate();
  const isDraw = gameRef.current.isDraw();
  const activeTurn = gameRef.current.turn(); // 'w' or 'b'
  const winnerColor = isCheckmate ? (activeTurn === 'w' ? 'Black' : 'White') : null;

  // Move History Hook (Tier 5 - Features 17 & 18)
  const { history, previewIndex, addMove, resetHistory, rewindToMove, popLastMove } = useMoveHistory(gameRef);

  // Annotations Hook (Tier 4 - Features 14, 15, 16)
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

  // Clock Hook (Tier 6 - Features 19, 20, 21)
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

  // Auto-scroll chat to bottom
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory, chatLoading]);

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

  function resetBoard() {
    gameRef.current = new Chess();
    setGameFen(gameRef.current.fen());
    setMoveList([]);
    setEvalHistory([]);
    setResponse(null);
    setError(null);
  }

  // Keyboard Navigation Shortcuts (Arrows to step moves, F to flip, R to reset)
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement)?.tagName)) {
        return;
      }
      if (e.key === 'ArrowLeft') {
        setCurrentStep(prev => {
          const next = Math.max(0, prev - 1);
          setGameFen(historyFens[next] || gameRef.current.fen());
          return next;
        });
      } else if (e.key === 'ArrowRight') {
        setCurrentStep(prev => {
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
        setBoardOrientation(prev => prev === 'white' ? 'black' : 'white');
      } else if (e.key === 'r' || e.key === 'R') {
        handleReset();
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [historyFens]);

  // Username confirmation
  function confirmUsername() {
    const name = usernameInput.trim().replace(/\s+/g, '_').toLowerCase() || 'player';
    localStorage.setItem('aura_user_id', name);
    setUserId(name);
    setShowUsernameModal(false);
  }

  // PGN export helper
  function exportPGN() {
    const pgn = gameRef.current.pgn();
    navigator.clipboard.writeText(pgn).catch(() => {
      const el = document.createElement('textarea');
      el.value = pgn;
      document.body.appendChild(el);
      el.select();
      document.execCommand('copy');
      document.body.removeChild(el);
    });
  }

  // Complete promotion after piece selection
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
        setMoveList(prev => [...prev, move.san]);
        setHistoryFens(prev => [...prev, postFen]);
        setCurrentStep(prev => prev + 1);
        if (mode === 'play' || mode === 'train') {
          triggerTrainingMove(game.fen(), move.san);
        } else if (mode === 'analysis') {
          setBoardOrientation(game.turn() === 'w' ? 'white' : 'black');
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
        body: JSON.stringify({
          fen: fen,
          difficulty: difficulty,
          user_id: userId,
        }),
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

  // Load Learning Data on mode or difficulty change
  useEffect(() => {
    if (mode === 'learn') {
      triggerLearningExplanation(gameRef.current.fen());
    }
  }, [mode, difficulty]);

  // Trigger Move Analysis (Analysis / Game Review Mode)
  async function triggerAnalysis(fenBefore: string, sanMove: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/analyze-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: fenBefore,
          move: sanMove,
          difficulty: difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) {
        let errMsg = 'An unexpected server error occurred.';
        try {
          const errData = await res.json();
          errMsg = errData.detail || errMsg;
        } catch {
          // ignore
        }
        throw new Error(errMsg);
      }

      const data: AnalyzeMoveResponse = await res.json();
      setResponse(data);
      // Track eval history for chart
      setEvalHistory(prev => [...prev, { move: sanMove, cp: data.analysis.evaluation_after_cp }]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to the analysis backend.');
      const tempChess = new Chess();
      tempChess.load(fenBefore);
      gameRef.current = tempChess;
      setGameFen(tempChess.fen());
    } finally {
      setLoading(false);
    }
  }

  // Trigger First Move from AI Coach (When playing Black)
  async function triggerCoachFirstMove() {
    setChatLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: gameRef.current.fen(),
          message: "What is the recommended opening move for White?",
          history: [],
          difficulty: difficulty,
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

            setChatHistory((prev) => [
              ...prev,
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

  // Send Training Chat message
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
          difficulty: difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) throw new Error('Failed to get training coach response.');

      const data = await res.json();
      const newCoachMsg: ChatMessage = {
        role: 'assistant',
        content: data.answer,
        whatIfMove: data.what_if_move,
        whatIfAnalysis: data.what_if_analysis,
        confidence_note: data.confidence_note,
      };
      setChatHistory((prev) => [...prev, newCoachMsg]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to the training assistant.');
    } finally {
      setChatLoading(false);
    }
  }

  // Trigger Training Move Analysis & AI Response
  async function triggerTrainingMove(fenAfter: string, sanMove: string) {
    setChatLoading(true);
    setError(null);
    const userMsgText = `I played ${sanMove}.`;
    const currentHistory = [...chatHistory];
    setChatHistory((prev) => [...prev, { role: 'user', content: userMsgText }]);

    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          fen: fenAfter,
          message: userMsgText,
          history: currentHistory.map((m) => ({ role: m.role, content: m.content })),
          difficulty: difficulty,
          user_id: userId,
        }),
      });

      if (!res.ok) throw new Error('Failed to get response from training coach.');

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

      if (gameRef.current.isCheckmate()) {
        const winner = gameRef.current.turn() === 'w' ? 'Black' : 'White';
        setChatHistory((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: `🏆 **CHECKMATE!** ${winner} wins the game!`,
          },
        ]);
        return;
      }

      if (playerColor !== 'both' && data.coach_move && !gameRef.current.isGameOver()) {
        setTimeout(() => {
          try {
            const coachMoveObj = gameRef.current.move(data.coach_move);
            if (coachMoveObj) {
              triggerMoveAudio(coachMoveObj.san);
              const postCoachFen = gameRef.current.fen();
              setGameFen(postCoachFen);
              setLastMove({ from: coachMoveObj.from, to: coachMoveObj.to });
              addMove(coachMoveObj.san, coachMoveObj.from, coachMoveObj.to, postCoachFen);
              setHistoryFens(prev => [...prev, postCoachFen]);
              setCurrentStep(prev => prev + 1);
              
              if (gameRef.current.isCheckmate()) {
                setChatHistory((prev) => [
                  ...prev,
                  {
                    role: 'assistant',
                    content: `🤖 AI Coach played **${coachMoveObj.san}** delivering **CHECKMATE!**`,
                  },
                ]);
              } else {
                setChatHistory((prev) => [
                  ...prev,
                  {
                    role: 'assistant',
                    content: `🤖 AI Coach played **${coachMoveObj.san}**. It's your turn!`,
                  },
                ]);
              }
            }
          } catch (err) {
            console.error('Failed to apply coach move:', err);
          }
        }, 700);
      }
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to analyze move.');
    } finally {
      setChatLoading(false);
    }
  }

  // Unified Centralized Move Execution Handler
  const executeMove = useCallback(
    (sourceSquare: string, targetSquare: string, promotionPiece?: string) => {
      if (loading || chatLoading || learningLoading || isGameOver) return false;

      const game = gameRef.current;
      const fenBefore = game.fen();
      const currentTurn = game.turn();

      const pieceOnSource = game.get(sourceSquare as any);
      const isPawn = pieceOnSource && pieceOnSource.type === 'p';
      const isPromotionRank =
        (currentTurn === 'w' && targetSquare[1] === '8') ||
        (currentTurn === 'b' && targetSquare[1] === '1');

      if (isPawn && isPromotionRank && !promotionPiece) {
        setPendingPromotion({
          sourceSquare,
          targetSquare,
          color: currentTurn,
        });
        return true;
      }

      try {
        const move = game.move({
          from: sourceSquare,
          to: targetSquare,
          promotion: promotionPiece || 'q',
        });

        if (!move) return false;

        triggerMoveAudio(move.san);
        const fenAfter = game.fen();
        setGameFen(fenAfter);
        setLastMove({ from: sourceSquare, to: targetSquare });
        addMove(move.san, sourceSquare, targetSquare, fenAfter);
        setMoveList(prev => [...prev, move.san]);
        setHistoryFens(prev => [...prev, fenAfter]);
        setCurrentStep(prev => prev + 1);

        if (mode === 'play' || mode === 'train') {
          triggerTrainingMove(fenAfter, move.san);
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
    [loading, chatLoading, learningLoading, isGameOver, mode, addMove]
  );

  // Modular Hooks Integration
  const { canDragPiece, handlePieceDrop } = useDragAndDrop({
    gameRef,
    playerColor,
    isGameOver,
    loading,
    chatLoading,
    learningLoading,
    onExecuteMove: executeMove,
  });

  const { selectedSquare, handleSquareClick } = useClickToMove({
    gameRef,
    playerColor,
    isGameOver,
    loading,
    chatLoading,
    learningLoading,
    onExecuteMove: executeMove,
    onCheckPromotion: (src, tgt) => {
      const game = gameRef.current;
      const p = game.get(src as any);
      if (p && p.type === 'p') {
        const turn = game.turn();
        if ((turn === 'w' && tgt[1] === '8') || (turn === 'b' && tgt[1] === '1')) {
          setPendingPromotion({ sourceSquare: src, targetSquare: tgt, color: turn });
          return true;
        }
      }
      return false;
    },
  });

  const { premove, premoveSource, clearPremove, handlePremoveSquareClick } = usePremove({
    gameRef,
    gameFen,
    playerColor,
    isGameOver,
    onExecuteMove: executeMove,
  });

  const {
    boardOrientation,
    setBoardOrientation,
    toggleBoardOrientation,
    showNotation,
    toggleShowNotation,
    squareStyles,
  } = useBoardPresentation({
    gameRef,
    gameFen,
    selectedSquare,
    premove,
    premoveSource,
    lastMove,
    customHighlights: squareHighlights,
  });

  // Feature 7: Takeback Handler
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
      console.error('Failed to takeback move:', e);
    }
  }, [popLastMove]);

  // Handle Training/Play Color selection
  function handlePlayerColorChange(newColor: 'white' | 'black' | 'both') {
    setPlayerColor(newColor);
    gameRef.current = new Chess();
    setGameFen(gameRef.current.fen());
    setResponse(null);
    setError(null);
    setLoading(false);
    setChatLoading(false);
    setLastMove(null);
    resetHistory();
    clearPremove();
    clearAllAnnotations();
    setManualGameEnd(null);
    resetClock();

    if (newColor === 'black') {
      setBoardOrientation('black');
      setChatHistory([
        {
          role: 'assistant',
          content: "You are playing as Black against Aura AI Coach. AI Coach is making White's first move...",
        },
      ]);
      triggerCoachFirstMove();
    } else if (newColor === 'white') {
      setBoardOrientation('white');
      setChatHistory([
        {
          role: 'assistant',
          content: 'You are playing as White against Aura AI Coach. Make your opening move on the board!',
        },
      ]);
    } else {
      setBoardOrientation('white');
      setChatHistory([
        {
          role: 'assistant',
          content: 'Sandbox Mode active! You can play moves for both White and Black.',
        },
      ]);
    }
  }

  // Reset board
  function handleReset() {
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
    setMoveList([]);
    setEvalHistory([]);
    setPendingPromotion(null);

    if (mode === 'learn') {
      triggerLearningExplanation(gameRef.current.fen());
    } else if (mode === 'play' || mode === 'train') {
      if (playerColor === 'black') {
        setBoardOrientation('black');
        setChatHistory([
          {
            role: 'assistant',
            content: 'Board reset! Playing as Black against Aura AI Coach...',
          },
        ]);
        triggerCoachFirstMove();
      } else {
        setBoardOrientation('white');
        setChatHistory([
          {
            role: 'assistant',
            content: 'Board reset! Make your move on the board to begin.',
          },
        ]);
      }
    } else {
      setChatHistory([]);
      setBoardOrientation('white');
    }
  }

  function formatEval(cp: number) {
    const pawns = (cp / 100).toFixed(2);
    return cp >= 0 ? `+${pawns}` : pawns;
  }

  function getClassificationBadgeClass(cls: string) {
    const normal = cls.toLowerCase();
    if (['best', 'excellent', 'good'].includes(normal)) return 'badge-success';
    if (['book', 'forced'].includes(normal)) return 'badge-info';
    if (['inaccuracy'].includes(normal)) return 'badge-warning';
    if (['mistake', 'blunder'].includes(normal)) return 'badge-danger';
    return 'badge-neutral';
  }

  function renderFormattedBubble(content: string) {
    const lines = content.split('\n');
    return lines.map((line, idx) => {
      const parts = line.split(/(\*\*.*?\*\*)/g);
      return (
        <div key={idx} className="bubble-line">
          {parts.map((part, pIdx) => {
            if (part.startsWith('**') && part.endsWith('**')) {
              return <strong key={pIdx} className="bubble-strong">{part.slice(2, -2)}</strong>;
            }
            return part;
          })}
        </div>
      );
    });
  }

  return (
    <div className="aura-layout">
      {/* Username Setup Modal */}
      {showUsernameModal && (
        <div className="modal-overlay">
          <div className="username-modal">
            <div className="username-modal-icon">⚡</div>
            <h2>Welcome to Aura Chess AI</h2>
            <p>Enter your player name to get personalized coaching and track your progress.</p>
            <input
              type="text"
              className="username-input"
              placeholder="e.g. Magnus, knight_rider, player1..."
              value={usernameInput}
              onChange={e => setUsernameInput(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && confirmUsername()}
              autoFocus
            />
            <button className="btn-aura-action" onClick={confirmUsername}>
              🚀 Start Playing
            </button>
          </div>
        </div>
      )}

      {/* Pawn Promotion Dialog */}
      {pendingPromotion && (
        <div className="modal-overlay">
          <div className="promotion-modal">
            <h3>♟️ Pawn Promotion</h3>
            <p>Choose a piece to promote to:</p>
            <div className="promotion-choices">
              {(['q', 'r', 'b', 'n'] as const).map(p => {
                const icons: Record<string, string> = { q: '♛', r: '♜', b: '♝', n: '♞' };
                const names: Record<string, string> = { q: 'Queen', r: 'Rook', b: 'Bishop', n: 'Knight' };
                return (
                  <button key={p} className="promotion-piece-btn" onClick={() => completePromotion(p)}>
                    <span className="promo-icon">{icons[p]}</span>
                    <span>{names[p]}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      )}

      {/* Backend Offline Banner */}
      {!backendOnline && (
        <div className="backend-offline-banner">
          ⚠️ Backend server is offline — start the FastAPI server to enable AI coaching.
        </div>
      )}

      {/* 1. Left Navigation Sidebar */}
      <aside className="aura-sidebar">
        <div className="brand-container">
          <div className="brand-logo-icon">⚡</div>
          <div className="brand-info">
            <span className="brand-title">Aura Chess</span>
            <span className="brand-subtitle">AI GRANDMASTER</span>
          </div>
        </div>

        <nav className="sidebar-nav">
          <button
            className={`aura-nav-item ${mode === 'play' ? 'active' : ''}`}
            onClick={() => { setMode('play'); handleReset(); }}
          >
            <span className="nav-icon">🎮</span>
            <span className="nav-label">Play vs AI</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'learn' ? 'active' : ''}`}
            onClick={() => { setMode('learn'); handleReset(); }}
          >
            <span className="nav-icon">🎓</span>
            <span className="nav-label">Learn & Explore</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'train' ? 'active' : ''}`}
            onClick={() => { setMode('train'); handleReset(); }}
          >
            <span className="nav-icon">🏋️</span>
            <span className="nav-label">Train & Practice</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'analysis' ? 'active' : ''}`}
            onClick={() => { setMode('analysis'); handleReset(); }}
          >
            <span className="nav-icon">🔍</span>
            <span className="nav-label">Stockfish Review</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'insights' ? 'active' : ''}`}
            onClick={() => { setMode('insights'); }}
          >
            <span className="nav-icon">📊</span>
            <span className="nav-label">Player Insights</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'performance' ? 'active' : ''}`}
            onClick={() => { setMode('performance'); }}
          >
            <span className="nav-icon">⚡</span>
            <span className="nav-label">Cache Telemetry</span>
          </button>

          <button
            className={`aura-nav-item ${mode === 'coach-lab' ? 'active' : ''}`}
            onClick={() => { setMode('coach-lab'); }}
          >
            <span className="nav-icon">🔬</span>
            <span className="nav-label">Coach Intel Lab</span>
          </button>
        </nav>

        {/* Bottom Controls */}
        <div className="sidebar-footer">
          <div className="sidebar-user-pill">
            <span className="user-pill-icon">👤</span>
            <span className="user-pill-name">{userId || 'Guest'}</span>
            <button className="user-pill-change" onClick={() => setShowUsernameModal(true)} title="Change player">✎</button>
          </div>
          <div className="sidebar-control-group">
            <label>Coach Personality:</label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="aura-select"
            >
              <option value="beginner">Beginner (Tactical Advice)</option>
              <option value="intermediate">Intermediate (Balanced GM)</option>
              <option value="advanced">Advanced (Master Calculation)</option>
            </select>
          </div>
          <div className="sidebar-actions-grid">
            <button className="btn-ghost-action" onClick={toggleBoardOrientation}>
              ⇄ Flip ({boardOrientation})
            </button>
            <button className="btn-ghost-action" onClick={toggleShowNotation}>
              🏷️ Labels ({showNotation ? 'On' : 'Off'})
            </button>
            <button className="btn-reset-action" onClick={handleReset}>
              ↺ Reset
            </button>
            <button className="btn-ghost-action" onClick={exportPGN} title="Copy PGN to clipboard" style={{ gridColumn: '1 / -1' }}>
              📋 Copy PGN
            </button>
          </div>
        </div>
      </aside>

      {/* 2. Main Workspace Content Area */}
      <main className="aura-main">
        {mode === 'insights' ? (
          <div className="full-width-panel">
            <PlayerDashboard userId={userId} apiBaseUrl={API_BASE_URL} />
          </div>
        ) : mode === 'performance' ? (
          <div className="full-width-panel">
            <CacheDashboard apiBaseUrl={API_BASE_URL} />
          </div>
        ) : mode === 'coach-lab' ? (
          <div className="full-width-panel">
            <CoachLabDashboard userId={userId} apiBaseUrl={API_BASE_URL} />
          </div>
        ) : (
          <div className="stage-container">
            {/* Center Stage: Board Area */}
            <section className="board-stage">
              {/* Chess Clock (Tier 6 - Features 19, 20, 21) */}
              <ChessClock
                whiteTime={whiteTime}
                blackTime={blackTime}
                activeTurn={activeTurn}
                increment={increment}
                isMuted={isMuted}
                onToggleMute={() => setIsMuted(!isMuted)}
                onPresetChange={(sec, inc) => resetClock(sec, inc)}
              />

              {(mode === 'play' || mode === 'train') && (
                <div className="color-bar-container">
                  <span className="color-bar-label">Side:</span>
                  <button
                    className={`btn-side-choice ${playerColor === 'white' ? 'active' : ''}`}
                    onClick={() => handlePlayerColorChange('white')}
                  >
                    ♔ White
                  </button>
                  <button
                    className={`btn-side-choice ${playerColor === 'black' ? 'active' : ''}`}
                    onClick={() => handlePlayerColorChange('black')}
                  >
                    ♚ Black
                  </button>
                  <button
                    className={`btn-side-choice ${playerColor === 'both' ? 'active' : ''}`}
                    onClick={() => handlePlayerColorChange('both')}
                  >
                    👥 Sandbox
                  </button>
                </div>
              )}

              {/* Annotation Control Bar (Tier 4 - Features 14, 15, 16) */}
              <div className="annotation-control-bar">
                <span className="annotation-label">🎨 Annotate:</span>
                <div className="color-palette">
                  {colorPalette.map((c) => (
                    <button
                      key={c}
                      className={`color-dot ${currentColor === c ? 'active' : ''}`}
                      style={{ backgroundColor: c }}
                      onClick={() => setCurrentColor(c)}
                    />
                  ))}
                </div>
                <button className="btn-annotation-action" onClick={undoLastAnnotation}>
                  ↩ Undo
                </button>
                <button className="btn-annotation-action" onClick={clearAllAnnotations}>
                  🗑️ Clear
                </button>
              </div>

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
                        ? `${activeTurn === 'w' ? 'White' : 'Black'} King is checkmated. Victory for ${winnerColor}!`
                        : isStalemate
                        ? 'Stalemate reached. No legal moves remaining.'
                        : isDraw
                        ? 'Draw condition met.'
                        : 'Game ended.'}
                    </p>
                    <button className="btn-aura-action" onClick={handleReset}>
                      ↺ Rematch / Play Again
                    </button>
                  </div>
                </div>
              )}

              <div className="board-halo-wrapper">
                <div className="board-frame">
                  <Chessboard
                    options={{
                      position: previewIndex !== null && history[previewIndex] ? history[previewIndex].fen : gameFen,
                      boardOrientation: boardOrientation,
                      allowDragging: !loading && !chatLoading && !learningLoading && !isGameOver && previewIndex === null,
                      showNotation: showNotation,
                      squareStyles: squareStyles,
                      arrows: arrows,
                      canDragPiece: canDragPiece,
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
                        transition: 'transform 0.4s ease',
                      },
                      darkSquareStyle: { backgroundColor: '#b58863' },
                      lightSquareStyle: { backgroundColor: '#f0d9b5' },
                    }}
                  />
                  {(loading || chatLoading || learningLoading) && (
                    <div className="board-loading-overlay">
                      <div className="gold-spinner"></div>
                      <p>
                        {loading
                          ? 'Evaluating position...'
                          : learningLoading
                          ? 'Calculating candidate moves...'
                          : 'Aura Coach thinking...'}
                      </p>
                    </div>
                  )}
                </div>
              </div>

              <div className="turn-bar">
                <div className="turn-bar-info">
                  <div className="turn-pulse-dot" />
                  <span>
                    Turn: <strong>{gameRef.current.turn() === 'w' ? 'White' : 'Black'}</strong>
                  </span>
                </div>
                {isCheckmate && <span className="tag-checkmate">CHECKMATE</span>}
                {isStalemate && <span className="tag-draw">STALEMATE</span>}
              </div>

              {/* Game Controls (Tier 2 - Features 5, 6, 7) */}
              <GameControls
                isGameOver={isGameOver}
                playerColor={playerColor}
                canTakeback={mode === 'play' || mode === 'train' || playerColor === 'both'}
                onOfferDraw={() => console.log('Draw offered')}
                onAcceptDraw={() => console.log('Draw accepted')}
                onDeclineDraw={() => console.log('Draw declined')}
                onResign={() => console.log('Resign initiated')}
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

              {/* Move Stepping & History Replay Bar */}
              <div className="stepping-bar">
                <button
                  className="step-btn"
                  onClick={() => stepTo(0)}
                  disabled={currentStep <= 0}
                  title="First position (Home)"
                >
                  ⏮
                </button>
                <button
                  className="step-btn"
                  onClick={() => stepTo(currentStep - 1)}
                  disabled={currentStep <= 0}
                  title="Previous move (← Left Arrow)"
                >
                  ◀
                </button>
                <div className="step-indicator">
                  <span>
                    {currentStep === 0 ? 'Start' : `Move ${currentStep} / ${historyFens.length - 1}`}
                  </span>
                </div>
                <button
                  className="step-btn"
                  onClick={() => stepTo(currentStep + 1)}
                  disabled={currentStep >= historyFens.length - 1}
                  title="Next move (→ Right Arrow)"
                >
                  ▶
                </button>
                <button
                  className="step-btn"
                  onClick={() => stepTo(historyFens.length - 1)}
                  disabled={currentStep >= historyFens.length - 1}
                  title="Latest move (End)"
                >
                  ⏭
                </button>
              </div>
            </section>

            {/* Right Stage: Interactive Action & Coaching Panel */}
            <aside className="aura-panel">
              {error && (
                <div className="panel-error">
                  <h4>⚠️ Connection Alert</h4>
                  <p>{error}</p>
                </div>
              )}

              {/* Move List Component (Tier 5 - Features 17, 18) */}
              <MoveList
                history={history}
                previewIndex={previewIndex}
                onSelectMove={(idx) => rewindToMove(idx)}
              />

              {/* Mode: Play (Vs AI Coach Bot) */}
              {mode === 'play' && (
                <div className="panel-mode-view">
                  <div className="bot-profile-card">
                    <div className="bot-avatar">⚡</div>
                    <div className="bot-details">
                      <h3>Aura AI Grandmaster</h3>
                      <span className="bot-difficulty">{difficulty.toUpperCase()} • Neural Engine Active</span>
                    </div>
                  </div>

                  <div className="chat-interface">
                    <div className="chat-messages-container">
                      {chatHistory.map((msg, index) => (
                        <div key={index} className={`chat-bubble-wrapper ${msg.role}`}>
                          <div className="chat-bubble">
                            <div className="bubble-content">{renderFormattedBubble(msg.content)}</div>
                            {msg.confidence_note && (
                              <span className="bubble-confidence">💡 {msg.confidence_note}</span>
                            )}
                          </div>
                        </div>
                      ))}
                      {chatLoading && (
                        <div className="chat-bubble-wrapper assistant">
                          <div className="chat-bubble thinking">
                            <div className="typing-dots">
                              <span></span>
                              <span></span>
                              <span></span>
                            </div>
                          </div>
                        </div>
                      )}
                      <div ref={chatEndRef} />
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
                        placeholder="Ask your coach anything..."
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

              {/* Mode: Learn (Candidate Move Explainer) */}
              {mode === 'learn' && (
                <div className="panel-mode-view">
                  <div className="panel-header">
                    <h3>🎓 Candidate Move Explainer</h3>
                    <p className="panel-sub">Explore and evaluate all candidate legal moves in the current position.</p>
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
                              <span className={`badge ${getClassificationBadgeClass(cand.classification)}`}>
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
                            <span className={`badge ${getClassificationBadgeClass(selectedCandidate.classification)}`}>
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
                            <h4>📊 Engine Line</h4>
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

              {/* Mode: Train (Practice & What-If Sandbox) */}
              {mode === 'train' && (
                <div className="panel-mode-view">
                  <div className="panel-header">
                    <h3>🏋️ Practice & What-If Sandbox</h3>
                    <p className="panel-sub">Ask hypothetical questions or test alternative variations with your coach.</p>
                  </div>

                  <div className="chat-interface">
                    <div className="chat-messages-container">
                      {chatHistory.map((msg, index) => (
                        <div key={index} className={`chat-bubble-wrapper ${msg.role}`}>
                          <div className="chat-bubble">
                            <div className="bubble-content">{renderFormattedBubble(msg.content)}</div>
                            {msg.whatIfAnalysis && (
                              <div className="what-if-card">
                                <div className="what-if-top">
                                  <span className={`badge ${getClassificationBadgeClass(msg.whatIfAnalysis.classification || 'neutral')}`}>
                                    {msg.whatIfAnalysis.classification?.toUpperCase()}
                                  </span>
                                  <span>Hypothetical: <strong>{msg.whatIfMove}</strong></span>
                                </div>
                                <div className="what-if-body">
                                  <div>Before: {formatEval(msg.whatIfAnalysis.evaluation_before_cp)} | After: {formatEval(msg.whatIfAnalysis.evaluation_after_cp)}</div>
                                  <div>Recommended: <strong>{msg.whatIfAnalysis.best_move}</strong></div>
                                </div>
                              </div>
                            )}
                          </div>
                        </div>
                      ))}
                      {chatLoading && (
                        <div className="chat-bubble-wrapper assistant">
                          <div className="chat-bubble thinking">
                            <div className="typing-dots">
                              <span></span>
                              <span></span>
                              <span></span>
                            </div>
                          </div>
                        </div>
                      )}
                      <div ref={chatEndRef} />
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

              {/* Mode: Analysis (Stockfish Review) */}
              {mode === 'analysis' && (
                <div className="panel-mode-view">
                  {/* Sub-mode tabs */}
                  <div className="analysis-sub-tabs">
                    <button
                      className={`sub-tab-btn ${analysisSubMode === 'move' ? 'active' : ''}`}
                      onClick={() => setAnalysisSubMode('move')}
                    >🔍 Live Analysis</button>
                    <button
                      className={`sub-tab-btn ${analysisSubMode === 'review' ? 'active' : ''}`}
                      onClick={() => setAnalysisSubMode('review')}
                    >📋 Game Review</button>
                  </div>

                  {/* Live Move Analysis sub-mode */}
                  {analysisSubMode === 'move' && (
                    <>
                      <div className="panel-header" style={{ marginTop: '12px' }}>
                        <p className="panel-sub">Make moves on board for instant Stockfish evaluation & AI coaching.</p>
                      </div>

                      {/* Eval chart */}
                      {evalHistory.length >= 2 && (() => {
                        const W = 300, H = 80, PAD = 8;
                        const vals = evalHistory.map(e => e.cp);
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
                              {vals.map((v, i) => evalHistory[i] && ['blunder', 'mistake'].includes((response?.analysis?.classification || '')) && i === vals.length - 1 ? (
                                <circle key={i} cx={toX(i)} cy={toY(v)} r={3} fill="#ef4444" opacity={0.9} />
                              ) : null)}
                            </svg>
                          </div>
                        );
                      })()}

                      {!response && !error && (
                        <div className="empty-analysis">
                          <div className="empty-icon">🔍</div>
                          <h3>Make a Move on the Board</h3>
                          <p>Stockfish will evaluate the move and Gemini will generate coaching takeaways.</p>
                        </div>
                      )}

                      {response && (
                        <div className="analysis-results">
                          <div className="eval-summary-header">
                            <span className={`badge ${getClassificationBadgeClass(response.analysis.classification)}`}>
                              {response.analysis.classification.toUpperCase()}
                            </span>
                            <div className="move-summary-title">"{response.coaching.summary}"</div>
                          </div>

                          <div className="eval-stats-row">
                            <div className="eval-stat-box">
                              <span>Before</span>
                              <strong>{formatEval(response.analysis.evaluation_before_cp)}</strong>
                            </div>
                            <div className="eval-stat-box">
                              <span>After</span>
                              <strong>{formatEval(response.analysis.evaluation_after_cp)}</strong>
                            </div>
                            <div className="eval-stat-box">
                              <span>Loss</span>
                              <strong className="loss">{response.analysis.centipawn_loss} cp</strong>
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

                  {/* PGN Game Review sub-mode */}
                  {analysisSubMode === 'review' && (
                    <GameReviewPanel apiBaseUrl={API_BASE_URL} difficulty={difficulty} userId={userId} />
                  )}
                </div>
              )}

            </aside>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
