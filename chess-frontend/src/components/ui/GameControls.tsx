import React from 'react';
import { useGameStore } from '../../store/gameStore';
import { MatchSetupModal } from './MatchSetupModal';

export const GameControls: React.FC = () => {
  const {
    currentTurn,
    status,
    moveHistory,
    resetGame,
    matchActive,
    viewIndex,
    setViewIndex,
    promotionMove,
    confirmPromotion,
    aiThinking,
    engineError,
    matchConfig,
    requestBotMove,
  } = useGameStore();

  const isGameOver = status === 'checkmate' || status === 'stalemate' || status === 'draw' || status === 'timeout';
  const playerColor = matchConfig?.actualPlayerColor;
  const playerLabel = playerColor === 'w' ? 'White' : playerColor === 'b' ? 'Black' : '';

  // Human-readable status
  const statusText = (() => {
    if (status === 'checkmate') {
      // The player whose king is mated = currentTurn. The winner is the other.
      return `${currentTurn === 'w' ? 'Black' : 'White'} wins by Checkmate!`;
    }
    if (status === 'stalemate') return 'Stalemate — Draw';
    if (status === 'draw') return 'Draw';
    if (status === 'timeout') return `${currentTurn === 'w' ? 'White' : 'Black'} ran out of time`;
    if (status === 'check') {
      return `${currentTurn === 'w' ? 'White' : 'Black'} — Check!`;
    }
    if (engineError) return 'Game paused — bot move unavailable';
    if (aiThinking) return `${currentTurn === 'w' ? 'White' : 'Black'} (Bot) thinking…`;
    return `${currentTurn === 'w' ? 'White' : 'Black'} to move`;
  })();

  return (
    <>
      <MatchSetupModal />
      
      {/* Promotion picker */}
      {promotionMove && (
        <div className="promotion-modal-overlay">
          <div className="promotion-modal">
            <h3>Promote Pawn ({playerLabel})</h3>
            <div className="promotion-options">
              <button onClick={() => confirmPromotion('q')}>♛ Queen</button>
              <button onClick={() => confirmPromotion('r')}>♜ Rook</button>
              <button onClick={() => confirmPromotion('b')}>♝ Bishop</button>
              <button onClick={() => confirmPromotion('n')}>♞ Knight</button>
            </div>
          </div>
        </div>
      )}

      {/* Engine error banner */}
      {engineError && matchActive && (
        <div style={{
          position: 'absolute',
          top: '4rem',
          left: '50%',
          transform: 'translateX(-50%)',
          background: 'rgba(180, 40, 40, 0.9)',
          color: '#fff',
          padding: '0.6rem 1.4rem',
          borderRadius: '8px',
          fontSize: '0.82rem',
          fontWeight: 600,
          zIndex: 30,
          backdropFilter: 'blur(8px)',
        }}>
          Bot move unavailable. Clock paused.
          <button type="button" onClick={() => void requestBotMove()} style={{ marginLeft: 12 }}>Retry move</button>
          <button type="button" onClick={resetGame} style={{ marginLeft: 8 }}>New game</button>
        </div>
      )}

      {(matchActive || isGameOver) && (
        <>
          {/* Turn / Status indicator */}
          <div className="game-hud">
            <div className="turn-indicator" role="status" aria-live="polite">
              <span
                className={`turn-indicator__dot turn-indicator__dot--${currentTurn === 'w' ? 'white' : 'black'}`}
                aria-hidden="true"
              />
              {statusText}
            </div>
            
            {/* Nav controls after game over */}
            {isGameOver && moveHistory.length > 0 && (
              <div className="history-nav-controls">
                <button
                  onClick={() => setViewIndex(Math.max((viewIndex ?? moveHistory.length) - 1, 0))}
                  disabled={(viewIndex ?? moveHistory.length) <= 0}
                  className="nav-btn"
                >
                  ◄
                </button>
                <button
                  onClick={() => setViewIndex(Math.min((viewIndex ?? moveHistory.length) + 1, moveHistory.length))}
                  disabled={(viewIndex ?? moveHistory.length) >= moveHistory.length}
                  className="nav-btn"
                >
                  ►
                </button>
                <button onClick={() => setViewIndex(null)} className="nav-btn">Live</button>
              </div>
            )}
          </div>

          {/* Move history panel */}
          {moveHistory.length > 0 && (
            <div className="move-history" role="log" aria-label="Move history">
              <div className="move-history__title">Moves</div>
              <ol className="move-history__list" aria-label="Move list">
                {moveHistory.map((san, idx) => (
                  <li
                    key={idx}
                    className={`move-history__move ${
                      (viewIndex !== null ? viewIndex === idx + 1 : idx === moveHistory.length - 1)
                        ? 'move-history__move--last'
                        : ''
                    }`}
                    onClick={() => isGameOver && setViewIndex(idx + 1)}
                  >
                    {idx % 2 === 0 && (
                      <span style={{ opacity: 0.35, marginRight: '0.2rem' }}>
                        {Math.floor(idx / 2) + 1}.
                      </span>
                    )}
                    {san}
                  </li>
                ))}
              </ol>
            </div>
          )}

          {/* Game over / check badge */}
          {(status === 'check' || status === 'checkmate' || status === 'stalemate' || status === 'draw' || status === 'timeout') && (
            <div className="status-overlay" aria-live="assertive" role="alert">
              <div className="status-badge">
                {status === 'checkmate'
                  ? `Checkmate — ${currentTurn === 'w' ? 'Black' : 'White'} Wins`
                  : status === 'stalemate'
                  ? 'Stalemate'
                  : status === 'draw'
                  ? 'Draw'
                  : status === 'timeout'
                  ? statusText
                  : 'Check!'}
                {isGameOver && (
                  <div style={{ marginTop: '1rem', textAlign: 'center' }}>
                    <button
                      id="btn-new-game"
                      className="control-btn"
                      onClick={() => resetGame()}
                      type="button"
                      style={{ fontSize: '0.9rem', padding: '0.6rem 1.6rem' }}
                    >
                      New Game
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {/* New game button when not active (shouldn't normally show — Modal covers it) */}
      {!matchActive && !isGameOver && (
        <div className="game-hud">
          <div className="game-controls">
            <button
              id="btn-new-game"
              className="control-btn"
              onClick={() => resetGame()}
              type="button"
            >
              New Game
            </button>
          </div>
        </div>
      )}
    </>
  );
};
