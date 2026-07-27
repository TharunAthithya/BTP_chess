import { useState, useRef, useEffect } from 'react';
import { Chess } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { AnalyzeMoveResponse } from './types';
import './App.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  whatIfMove?: string | null;
  whatIfAnalysis?: any;
  confidence_note?: string;
}

function App() {
  const gameRef = useRef(new Chess());
  const [gameFen, setGameFen] = useState(gameRef.current.fen());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<AnalyzeMoveResponse | null>(null);
  const [boardOrientation, setBoardOrientation] = useState<'white' | 'black'>('white');
  const [difficulty, setDifficulty] = useState<string>('intermediate');

  // Phase 7D Training Mode States
  const [mode, setMode] = useState<'normal' | 'training'>('normal');
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);

  const chatEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll chat to bottom
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory, chatLoading]);

  // Trigger POST /api/analyze-move (Normal Mode)
  async function triggerAnalysis(fenBefore: string, sanMove: string) {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/analyze-move`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fen: fenBefore,
          move: sanMove,
          difficulty: difficulty,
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
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to the analysis backend.');
      // Roll back
      const tempChess = new Chess();
      tempChess.load(fenBefore);
      gameRef.current = tempChess;
      setGameFen(tempChess.fen());
      setBoardOrientation(tempChess.turn() === 'w' ? 'white' : 'black');
    } finally {
      setLoading(false);
    }
  }

  // Trigger POST /api/training/chat (Training Mode)
  async function sendTrainingChatMessage(messageText: string) {
    if (!messageText.trim() || chatLoading) return;

    const currentHistory = [...chatHistory];
    const newUserMsg: ChatMessage = { role: 'user', content: messageText };
    setChatHistory(prev => [...prev, newUserMsg]);
    setChatInput('');
    setChatLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fen: gameRef.current.fen(),
          message: messageText,
          history: currentHistory.map(m => ({ role: m.role, content: m.content })),
          difficulty: difficulty,
        }),
      });

      if (!res.ok) {
        throw new Error('Failed to get training coach response.');
      }

      const data = await res.json();
      const newCoachMsg: ChatMessage = {
        role: 'assistant',
        content: data.answer,
        whatIfMove: data.what_if_move,
        whatIfAnalysis: data.what_if_analysis,
        confidence_note: data.confidence_note
      };
      setChatHistory(prev => [...prev, newCoachMsg]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to the training assistant.');
    } finally {
      setChatLoading(false);
    }
  }

  // Trigger Training Move Analysis (auto-appended to chat)
  async function triggerTrainingMove(fenBefore: string, sanMove: string) {
    setChatLoading(true);
    setError(null);
    const userMsgText = `I played the move ${sanMove}.`;
    const currentHistory = [...chatHistory];
    setChatHistory(prev => [...prev, { role: 'user', content: userMsgText }]);

    try {
      const res = await fetch(`${API_BASE_URL}/api/training/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          fen: fenBefore,
          message: userMsgText,
          history: currentHistory.map(m => ({ role: m.role, content: m.content })),
          difficulty: difficulty,
        }),
      });

      if (!res.ok) {
        throw new Error('Failed to get move analysis from training coach.');
      }

      const data = await res.json();
      setChatHistory(prev => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          whatIfMove: data.what_if_move,
          whatIfAnalysis: data.what_if_analysis,
          confidence_note: data.confidence_note
        }
      ]);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to analyze move.');
    } finally {
      setChatLoading(false);
    }
  }

  // Handle Chessboard move drops
  function onDrop(sourceSquare: string, targetSquare: string, piece: string) {
    if (loading || chatLoading) return false;

    const game = gameRef.current;
    const fenBefore = game.fen();

    const isPromotion =
      piece.toLowerCase() === 'p' &&
      ((sourceSquare[1] === '7' && targetSquare[1] === '8') ||
        (sourceSquare[1] === '2' && targetSquare[1] === '1'));

    try {
      const move = game.move({
        from: sourceSquare,
        to: targetSquare,
        promotion: isPromotion ? 'q' : undefined,
      });

      if (!move) return false;

      setGameFen(game.fen());
      setBoardOrientation(game.turn() === 'w' ? 'white' : 'black');

      if (mode === 'training') {
        triggerTrainingMove(fenBefore, move.san);
      } else {
        triggerAnalysis(fenBefore, move.san);
      }
      return true;
    } catch {
      return false;
    }
  }

  // Reset function
  function handleReset() {
    gameRef.current = new Chess();
    setGameFen(gameRef.current.fen());
    setResponse(null);
    setError(null);
    setLoading(false);
    setChatLoading(false);
    setBoardOrientation('white');
    if (mode === 'training') {
      setChatHistory([
        {
          role: 'assistant',
          content: "Welcome to Interactive Training Mode! Try playing any move on the board, or type a what-if question in the box below (e.g., 'What if I play Nf3?' or 'Why is e4 good?')."
        }
      ]);
    } else {
      setChatHistory([]);
    }
  }

  // Helper to format evaluation score
  function formatEval(cp: number) {
    const pawns = (cp / 100).toFixed(2);
    return cp >= 0 ? `+${pawns}` : pawns;
  }

  // Determine badge colors based on classification
  function getClassificationBadgeClass(cls: string) {
    const normal = cls.toLowerCase();
    if (['best', 'excellent', 'good'].includes(normal)) return 'badge-success';
    if (['book', 'forced'].includes(normal)) return 'badge-info';
    if (['inaccuracy'].includes(normal)) return 'badge-warning';
    if (['mistake', 'blunder'].includes(normal)) return 'badge-danger';
    return 'badge-neutral';
  }

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-logo">
          <span className="logo-icon">♔</span>
          <h1>Chess Coach AI</h1>
          <span className="badge-prototype">Prototype</span>
        </div>
        
        {/* Mode Toggle Switch */}
        <div className="mode-toggle">
          <button
            className={`btn-mode ${mode === 'normal' ? 'active' : ''}`}
            onClick={() => { setMode('normal'); handleReset(); }}
          >
            📊 Game Review
          </button>
          <button
            className={`btn-mode ${mode === 'training' ? 'active' : ''}`}
            onClick={() => { setMode('training'); handleReset(); }}
          >
            🎓 Training Mode
          </button>
        </div>

        <div className="header-actions">
          <div className="difficulty-selector">
            <label htmlFor="difficulty-select">Coach Style:</label>
            <select
              id="difficulty-select"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="select-premium"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <button className="btn-secondary" onClick={() => setBoardOrientation(prev => prev === 'white' ? 'black' : 'white')}>
            ⇄ Flip Board
          </button>
          <button className="btn-danger" onClick={handleReset}>
            ↺ Reset
          </button>
        </div>
      </header>

      <main className="main-content">
        {/* Left Side: Chessboard Section */}
        <section className="board-section">
          <div className="board-wrapper">
            <Chessboard
              options={{
                position: gameFen,
                boardOrientation: boardOrientation,
                allowDragging: !loading && !chatLoading,
                boardStyle: {
                  borderRadius: '8px',
                  boxShadow: '0 8px 30px rgba(0, 0, 0, 0.3)',
                },
                darkSquareStyle: { backgroundColor: '#779952' },
                lightSquareStyle: { backgroundColor: '#edeed1' },
                onPieceDrop: ({ piece, sourceSquare, targetSquare }) => {
                  if (!targetSquare) return false;
                  const pType = piece.pieceType.charAt(1).toLowerCase();
                  return onDrop(sourceSquare, targetSquare, pType);
                }
              }}
            />
            {(loading || chatLoading) && (
              <div className="board-overlay">
                <div className="spinner"></div>
                <p>{loading ? 'Analyzing with Stockfish & Gemini...' : 'Coach is thinking...'}</p>
              </div>
            )}
          </div>
          <div className="game-status">
            <p>
              Active Turn:{' '}
              <strong>
                {gameRef.current.turn() === 'w' ? 'White' : 'Black'}
              </strong>
            </p>
          </div>
        </section>

        {/* Right Side: Interactive Panel */}
        <section className="coaching-panel">
          {error && (
            <div className="error-card">
              <h4>⚠️ Connection Error</h4>
              <p>{error}</p>
            </div>
          )}

          {mode === 'normal' ? (
            /* Game Review / Normal Mode Panel */
            <>
              {!response && !error && (
                <div className="empty-state">
                  <div className="empty-illustration">🗲</div>
                  <h3>AI Coaching Assistant</h3>
                  <p>Make a legal move on the chessboard to trigger Stockfish analysis and receive natural-language explanations from Gemini.</p>
                </div>
              )}

              {response && (
                <div className="coaching-results">
                  <div className="result-header">
                    <div className="badge-row">
                      <span className={`badge ${getClassificationBadgeClass(response.analysis.classification)}`}>
                        {response.analysis.classification.toUpperCase()}
                      </span>
                      <span className="badge-move-spec">
                        Played: <strong>{response.analysis.player_move}</strong>
                      </span>
                      {response.analysis.player_move !== response.analysis.best_move && (
                        <span className="badge-move-best">
                          Best: <strong>{response.analysis.best_move}</strong>
                        </span>
                      )}
                    </div>
                    <h2 className="summary-text">"{response.coaching.summary}"</h2>
                  </div>

                  <div className="stats-grid">
                    <div className="stat-card">
                      <span className="stat-label">Eval Before</span>
                      <span className="stat-value">{formatEval(response.analysis.evaluation_before_cp)}</span>
                    </div>
                    <div className="stat-card">
                      <span className="stat-label">Eval After</span>
                      <span className="stat-value">{formatEval(response.analysis.evaluation_after_cp)}</span>
                    </div>
                    <div className="stat-card">
                      <span className="stat-label">Centipawn Loss</span>
                      <span className="stat-value highlight-loss">{response.analysis.centipawn_loss} cp</span>
                    </div>
                  </div>

                  <div className="explanation-section">
                    {response.analysis.player_move !== response.analysis.best_move && response.coaching.why_played_move_is_weaker && (
                      <div className="exp-card weaker">
                        <h3>Why Your Move is Weaker</h3>
                        <p>{response.coaching.why_played_move_is_weaker}</p>
                      </div>
                    )}

                    <div className="exp-card better">
                      <h3>Why the Best Move is Better</h3>
                      <p>{response.coaching.why_best_move_is_better}</p>
                    </div>

                    <div className="concept-advice-row">
                      <div className="exp-card concept">
                        <h3>💡 Key Concept</h3>
                        <p>{response.coaching.key_concept}</p>
                      </div>

                      <div className="exp-card advice">
                        <h3>🎯 Practical Advice</h3>
                        <p>{response.coaching.practical_advice}</p>
                      </div>
                    </div>

                    <div className="exp-card secondary-lines">
                      <h3>Engine continuations</h3>
                      <div className="line-item">
                        <strong>Engine best line:</strong>
                        <div className="moves-flow">
                          {response.analysis.best_line.map((m, i) => (
                            <span key={i} className="move-tag">{m}</span>
                          ))}
                        </div>
                      </div>
                      <div className="line-item">
                        <strong>Played move continuation:</strong>
                        <div className="moves-flow">
                          {response.analysis.played_move_line.map((m, i) => (
                            <span key={i} className="move-tag played">{m}</span>
                          ))}
                        </div>
                      </div>
                    </div>

                    {response.coaching.confidence_note && (
                      <div className="confidence-footer">
                        <strong>Note:</strong> {response.coaching.confidence_note}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          ) : (
            /* Interactive Training Mode Panel (Chat Interface) */
            <div className="chat-interface">
              <div className="chat-header">
                <h3>💬 Interactive Coach Q&A</h3>
                <span className="chat-subtitle">Ask questions about alternative continuations or principles.</span>
              </div>

              <div className="chat-messages-container">
                {chatHistory.map((msg, index) => (
                  <div key={index} className={`chat-bubble-wrapper ${msg.role}`}>
                    <div className="chat-bubble">
                      <p className="bubble-content">{msg.content}</p>

                      {/* Display What-if analysis details if present inside a coach response */}
                      {msg.whatIfAnalysis && (
                        <div className="what-if-widget">
                          <div className="what-if-header">
                            <span className={`badge ${getClassificationBadgeClass(msg.whatIfAnalysis.classification || 'neutral')}`}>
                              {msg.whatIfAnalysis.classification?.toUpperCase()}
                            </span>
                            <span className="what-if-label">
                              Hypothetical: <strong>{msg.whatIfMove}</strong> (CP Loss: {msg.whatIfAnalysis.centipawn_loss} cp)
                            </span>
                          </div>
                          <div className="what-if-details">
                            <div className="what-if-stat">
                              <span>Before: <strong>{formatEval(msg.whatIfAnalysis.evaluation_before_cp)}</strong></span>
                              <span>After: <strong>{formatEval(msg.whatIfAnalysis.evaluation_after_cp)}</strong></span>
                            </div>
                            <div className="what-if-lines">
                              <div><strong>Best choice:</strong> {msg.whatIfAnalysis.best_move}</div>
                              <div><strong>Hypothetical Line:</strong> {msg.whatIfAnalysis.played_move_line?.join(' ')}</div>
                            </div>
                          </div>
                        </div>
                      )}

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
                  placeholder="e.g. 'What if I play Nf3?' or 'Why is my bishop trapped?'"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  disabled={chatLoading}
                />
                <button type="submit" disabled={chatLoading || !chatInput.trim()}>
                  Send
                </button>
              </form>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default App;
