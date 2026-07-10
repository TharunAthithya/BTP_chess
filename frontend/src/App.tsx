import { useState, useRef } from 'react';
import { Chess } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { AnalyzeMoveResponse } from './types';
import './App.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

function App() {
  const gameRef = useRef(new Chess());
  const [gameFen, setGameFen] = useState(gameRef.current.fen());
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<AnalyzeMoveResponse | null>(null);
  const [boardOrientation, setBoardOrientation] = useState<'white' | 'black'>('white');

  // Trigger POST /api/analyze-move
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
        }),
      });

      if (!res.ok) {
        let errMsg = 'An unexpected server error occurred.';
        try {
          const errData = await res.json();
          errMsg = errData.detail || errMsg;
        } catch {
          // ignore parsing error, use default message
        }
        throw new Error(errMsg);
      }

      const data: AnalyzeMoveResponse = await res.json();
      setResponse(data);
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Failed to connect to the analysis backend.');
      // Roll back the move visually to keep it synced
      const tempChess = new Chess();
      tempChess.load(fenBefore);
      gameRef.current = tempChess;
      setGameFen(tempChess.fen());
      setBoardOrientation(tempChess.turn() === 'w' ? 'white' : 'black');
    } finally {
      setLoading(false);
    }
  }

  // Handle Chessboard move drops
  function onDrop(sourceSquare: string, targetSquare: string, piece: string) {
    if (loading) return false;

    const game = gameRef.current;
    const fenBefore = game.fen();

    // Auto-promote pawns reaching the end rank to Queen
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

      // Update state to trigger visual chessboard update
      setGameFen(game.fen());

      // Flip board orientation based on the next turn
      setBoardOrientation(game.turn() === 'w' ? 'white' : 'black');

      // Trigger analysis in backend
      triggerAnalysis(fenBefore, move.san);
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
    setBoardOrientation('white');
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
        <div className="header-actions">
          <button className="btn-secondary" onClick={() => setBoardOrientation(prev => prev === 'white' ? 'black' : 'white')}>
            ⇄ Flip Board
          </button>
          <button className="btn-danger" onClick={handleReset}>
            ↺ Reset Game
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
                allowDragging: !loading,
                boardStyle: {
                  borderRadius: '8px',
                  boxShadow: '0 8px 30px rgba(0, 0, 0, 0.3)',
                },
                darkSquareStyle: { backgroundColor: '#779952' },
                lightSquareStyle: { backgroundColor: '#edeed1' },
                onPieceDrop: ({ piece, sourceSquare, targetSquare }) => {
                  if (!targetSquare) return false;
                  // piece.pieceType is 'wP', 'bP', 'wN', etc. In chess.js, we only need 'p', 'n', etc.
                  // The third letter is the type or the piece is e.g. "wP" -> pieceType is "p" in react-chessboard v5?
                  // Let's grab the actual piece type (second char of piece.pieceType or similar)
                  const pType = piece.pieceType.charAt(1).toLowerCase();
                  return onDrop(sourceSquare, targetSquare, pType);
                }
              }}
            />
            {loading && (
              <div className="board-overlay">
                <div className="spinner"></div>
                <p>Analyzing position with Stockfish & Gemini...</p>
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

        {/* Right Side: Coaching Panel */}
        <section className="coaching-panel">
          {error && (
            <div className="error-card">
              <h4>⚠️ Analysis Failed</h4>
              <p>{error}</p>
            </div>
          )}

          {!response && !error && (
            <div className="empty-state">
              <div className="empty-illustration">🗲</div>
              <h3>AI Coaching Assistant</h3>
              <p>Make a legal move on the chessboard to trigger Stockfish analysis and receive natural-language explanations from Gemini.</p>
            </div>
          )}

          {response && (
            <div className="coaching-results">
              {/* Summary and Move Badges */}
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

              {/* Stats Grid */}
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

              {/* Main Explanations */}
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
        </section>
      </main>
    </div>
  );
}

export default App;
