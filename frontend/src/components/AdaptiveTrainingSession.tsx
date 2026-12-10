// @ts-nocheck
import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Chess } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import './AdaptiveTrainingSession.css';

interface AdaptiveTrainingProps {
  userId: string;
  sessionData: any;
  onExit: () => void;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export const AdaptiveTrainingSession: React.FC<AdaptiveTrainingProps> = ({ userId, sessionData, onExit }) => {
  const sessionId = sessionData.session_id;

  const [loading, setLoading] = useState(true);
  const [positionLoaded, setPositionLoaded] = useState(false);
  const [currentPosition, setCurrentPosition] = useState<any>(null);
  const [fen, setFen] = useState<string>('start');

  const [feedback, setFeedback] = useState<string | null>(null);
  const [evaluating, setEvaluating] = useState(false);
  const [hintsUsed, setHintsUsed] = useState(0);
  const [sessionCompleted, setSessionCompleted] = useState(false);
  const [mastery, setMastery] = useState(sessionData.objective.initial_mastery || 0);

  const moveStartTime = useRef<number>(Date.now());
  const moveSubmittedRef = useRef<boolean>(false);
  const cancelPollRef = useRef<boolean>(false);

  useEffect(() => {
    cancelPollRef.current = false;
    fetchNextPosition();
    return () => {
      cancelPollRef.current = true;
    };
  }, [sessionId]);

  const fetchNextPosition = async () => {
    setLoading(true);
    setPositionLoaded(false);
    setFeedback(null);
    setHintsUsed(0);
    setEvaluating(false);
    moveSubmittedRef.current = false;

    let attempts = 0;
    const maxAttempts = 15;

    const poll = async () => {
      if (cancelPollRef.current) return;

      try {
        const res = await fetch(`${API_BASE_URL}/api/training/sessions/${sessionId}/current`, {
          headers: { 'X-User-Id': userId }
        });
        const data = await res.json();

        if (cancelPollRef.current) return;

        if (res.status === 200 && data.position) {
          const positionFen = data.position.fen;
          setCurrentPosition(data);
          setFen(positionFen);
          setPositionLoaded(true);
          moveStartTime.current = Date.now();
          setLoading(false);
        } else if (data.status === 'GENERATING') {
          attempts++;
          if (attempts < maxAttempts) {
            setTimeout(poll, 2000);
          } else {
            setFeedback("Position generation is taking too long. Please try again.");
            setLoading(false);
          }
        } else {
          setFeedback("Error loading position: " + JSON.stringify(data));
          setLoading(false);
        }
      } catch (e) {
        if (cancelPollRef.current) return;
        console.error('[Training] fetch error:', e);
        setFeedback("Network error loading position.");
        setLoading(false);
      }
    };

    await poll();
  };

  const onPieceDrop = useCallback((sourceSquare: string, targetSquare: string, piece: any): boolean => {
    if (evaluating || sessionCompleted || loading || !positionLoaded || moveSubmittedRef.current) {
      return false;
    }

    try {
      const pieceStr = typeof piece === 'string' ? piece : piece?.pieceType;
      const pType = pieceStr ? pieceStr[1].toLowerCase() : 'q';
      const gameCopy = new Chess(fen);
      const moveResult = gameCopy.move({
        from: sourceSquare,
        to: targetSquare,
        promotion: pType
      });

      if (!moveResult) return false;

      const newFen = gameCopy.fen();
      setFen(newFen);
      
      const uciMove = moveResult.lan || moveResult.from + moveResult.to + (moveResult.promotion || '');
      submitAttempt(uciMove);
      return true;
    } catch (e) {
      console.warn("Invalid move attempted", e);
      return false;
    }
  }, [fen, evaluating, sessionCompleted, loading, positionLoaded, currentPosition, sessionId, userId, hintsUsed, mastery]);

  const submitAttempt = async (uciMove: string) => {
    if (!currentPosition?.position?.id || moveSubmittedRef.current) return;
    
    moveSubmittedRef.current = true;
    setEvaluating(true);
    setFeedback(null);
    
    const timeSpentMs = Date.now() - moveStartTime.current;
    
    try {
      const res = await fetch(`${API_BASE_URL}/api/training/sessions/${sessionId}/attempt`, {
        method: 'POST',
        headers: {
          'X-User-Id': userId,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          position_id: currentPosition.position.id,
          move_uci: uciMove,
          time_spent_ms: timeSpentMs,
          hints_used: hintsUsed,
          is_legal: true
        })
      });
      
      const data = await res.json();
      
      if (res.status === 200) {
        if (data.result_status === "SEQUENCE_CONTINUES") {
          setFeedback(data.feedback);
          if (data.mastery_updates) {
             setMastery(data.mastery_updates.new_mastery);
          }
          // Animating the opponent move by letting the player sit in the new state, waiting for their next move
          setTimeout(() => {
            setFen(data.new_fen);
            moveSubmittedRef.current = false;
            setEvaluating(false);
          }, 1000);
        } else if (data.is_best_move || data.is_acceptable || data.result_status === "SUCCESS") {
          setFeedback("Great move! " + (data.feedback || ''));
          setTimeout(() => {
            if (data.session_completed) {
              setSessionCompleted(true);
              setFeedback(`Curriculum Complete! Final Mastery: ${data.current_mastery.toFixed(1)}%`);
              setMastery(data.current_mastery);
            } else {
              if (data.current_mastery) {
                setMastery(data.current_mastery);
              }
              fetchNextPosition();
            }
          }, 2000);
        } else {
          setFeedback("Not the best move. " + (data.feedback || 'Try again.'));
          if (data.current_mastery) {
            setMastery(data.current_mastery);
          }
          setTimeout(() => {
            setFen(currentPosition.position.fen);
            moveSubmittedRef.current = false;
            setEvaluating(false);
          }, 1500);
        }
      } else {
        setFeedback("Error submitting attempt: " + JSON.stringify(data));
        setFen(currentPosition.position.fen);
        moveSubmittedRef.current = false;
        setEvaluating(false);
      }
    } catch (err) {
      console.error(err);
      setFeedback("Network error submitting move.");
      setFen(currentPosition.position.fen);
      moveSubmittedRef.current = false;
      setEvaluating(false);
    }
  };

  const handleHint = async () => {
    if (evaluating || sessionCompleted || loading) return;
    setHintsUsed(h => h + 1);
    setEvaluating(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/training/sessions/${sessionId}/hint`, {
        headers: { 'X-User-Id': userId }
      });
      if (res.ok) {
        const data = await res.json();
        setFeedback(`💡 Hint: ${data.hint}`);
      }
    } catch (err) {
      console.error('Failed to get hint', err);
    } finally {
      setEvaluating(false);
    }
  };

  const boardOrientation = currentPosition?.position?.side_to_move === 'black' ? 'black' : 'white';

  const currentStage = currentPosition?.position?.training_stage || 'LEARN';
  
  let sourceMeta: any = {};
  try {
    if (currentPosition?.position?.source_metadata) {
      sourceMeta = JSON.parse(currentPosition.position.source_metadata);
    }
  } catch (e) {}

  const ladder = ["LEARN", "RECOGNIZE", "CALCULATE", "APPLY", "PROVE"];
  const currentStageIdx = ladder.indexOf(currentStage);

  const getStageMessage = () => {
    switch(currentStage) {
      case "LEARN": return "Let's focus on the idea. Find the square...";
      case "RECOGNIZE": return "Your Knight can win material here. Can you spot it with more pieces?";
      case "CALCULATE": return "Calculate the sequence! Multi-move variations depend on your setup.";
      case "APPLY": return "Can you find the same idea with distractions on a realistic board?";
      case "PROVE": return "Training complete! It's time to play a real game to prove this skill transfers.";
      default: return "What is the best move to achieve your objective?";
    }
  };

  const renderLadder = () => (
    <div className="train-ladder-ui" style={{ display: 'flex', gap: '10px', margin: '20px 0', alignItems: 'center', justifyContent: 'center' }}>
      {ladder.map((s, idx) => {
        const isPast = idx < currentStageIdx;
        const isCurrent = idx === currentStageIdx;
        return (
          <div key={s} style={{ display: 'flex', alignItems: 'center', opacity: isPast || isCurrent ? 1 : 0.4 }}>
            <div style={{
              width: '24px', height: '24px', borderRadius: '12px', 
              background: isPast ? '#00e676' : isCurrent ? '#0070f3' : '#444',
              color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: '12px', fontWeight: 'bold'
            }}>
              {isPast ? '✓' : idx + 1}
            </div>
            <span style={{ fontSize: '12px', marginLeft: '6px', color: isCurrent ? '#fff' : '#aaa' }}>
              {s.replace('_', ' ')}
            </span>
            {idx < ladder.length - 1 && <div style={{ width: '20px', height: '2px', background: '#444', margin: '0 8px' }} />}
          </div>
        );
      })}
    </div>
  );

  const renderMasteryDisplay = () => (
    <div className="train-mastery">
      <div className="mastery-label">
        <span>Session {mastery.toFixed(0)}% Mastery</span>
      </div>
      <div className="w-progress-bg">
        <div className="w-progress-fill" style={{ width: `${mastery}%` }} />
      </div>
      <div className="mastery-hint">Reach ~80% across consecutive puzzles to finish tracking this skill.</div>
    </div>
  );

  return (
    <div className="training-session-container">
      <div className="train-header">
        <button className="train-back-btn" onClick={onExit}>← Back to Weaknesses</button>
        <h2>Practicing: <span className="highlight-text">{sessionData.objective.skill}</span></h2>

        {sessionData.objective.weakness_description && (
          <div className="train-description">{sessionData.objective.weakness_description}</div>
        )}

        {sourceMeta.source === 'historical_mistake' && (
          <div className="train-provenance" style={{ fontStyle: 'italic', color: '#ffb86c', marginTop: '10px' }}>
            You're practicing this because you missed a pattern in Game #{sourceMeta.game_id} (Move {sourceMeta.move_number}).
          </div>
        )}
        
        {renderLadder()}

        <div className="train-goal">{sessionData.objective.training_goal}</div>
      </div>

      <div className="train-layout">
        <div className="board-container">
          {loading || !positionLoaded ? (
            <div className="train-spinner">
              <div className="spinner-ring"></div>
              <p>Generating appropriate position...</p>
            </div>
          ) : (
            <Chessboard
              options={{
                position: fen,
                boardOrientation,
                onPieceDrop: ({ piece, sourceSquare, targetSquare }) => onPieceDrop(sourceSquare, targetSquare, piece),
                allowDragging: !evaluating && !sessionCompleted,
                darkSquareStyle: { backgroundColor: '#4a6080' },
                lightSquareStyle: { backgroundColor: '#ced6e3' },
                animationDuration: 200
              }}
            />
          )}
        </div>

        <div className="train-panel">
          {renderMasteryDisplay()}

          <div className="train-coach-box">
            <div className="coach-avatar">♟️ Aura Coach</div>
            <div className="coach-message">
              {loading && "Thinking of the next scenario..."}
              {!loading && !feedback && getStageMessage()}
              {evaluating && !feedback && "Analyzing your move..."}
              {feedback && (
                <span className={feedback.includes("Great") || feedback.includes("Hint") || feedback.includes("Skill") ? "text-success" : "text-error"}>
                  {feedback}
                </span>
              )}
            </div>
            
            <div className="coach-actions">
              <button 
                className="btn-aura-action" 
                onClick={handleHint}
                disabled={evaluating || sessionCompleted || loading || hintsUsed >= 2}
              >
                {hintsUsed >= 2 ? "No more hints" : "💡 Need a hint?"}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
