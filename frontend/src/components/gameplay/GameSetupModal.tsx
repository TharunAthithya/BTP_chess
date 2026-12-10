import React, { useState } from 'react';
import './GameSetupModal.css';

export interface GameSetupConfig {
  opponent: 'ai' | 'sandbox';
  difficulty: string;
  playerColor: 'white' | 'black' | 'both';
  timeSeconds: number;
  incrementSeconds: number;
}

interface GameSetupModalProps {
  onStartGame: (config: GameSetupConfig) => void;
  onCancel?: () => void;
  initialConfig?: Partial<GameSetupConfig>;
}

export const GameSetupModal: React.FC<GameSetupModalProps> = ({
  onStartGame,
  onCancel,
  initialConfig,
}) => {
  const [difficulty, setDifficulty] = useState(initialConfig?.difficulty || 'intermediate');
  const [playerColor, setPlayerColor] = useState<'white' | 'black' | 'both'>(
    initialConfig?.playerColor || 'white'
  );
  const [timeControl, setTimeControl] = useState<string>('300_0'); // default 5|0

  const handleStart = () => {
    let sec = 300;
    let inc = 0;

    if (timeControl === '180_0') {
      sec = 180;
      inc = 0;
    } else if (timeControl === '300_0') {
      sec = 300;
      inc = 0;
    } else if (timeControl === '600_0') {
      sec = 600;
      inc = 0;
    } else if (timeControl === '900_10') {
      sec = 900;
      inc = 10;
    } else if (timeControl === 'unlimited') {
      sec = 0;
      inc = 0;
    }

    onStartGame({
      opponent: playerColor === 'both' ? 'sandbox' : 'ai',
      difficulty,
      playerColor,
      timeSeconds: sec,
      incrementSeconds: inc,
    });
  };

  return (
    <div className="setup-modal-overlay">
      <div className="setup-modal-card">
        <div className="setup-header">
          <span className="setup-header-icon">⚔️</span>
          <h2>New Game Setup</h2>
          <p>Configure your match settings before taking the board.</p>
        </div>

        <div className="setup-body">
          {/* Opponent & Mode */}
          <div className="setup-group">
            <label className="setup-label">Opponent Mode</label>
            <div className="setup-buttons-grid">
              <button
                type="button"
                className={`setup-choice-btn ${playerColor !== 'both' ? 'active' : ''}`}
                onClick={() => setPlayerColor(playerColor === 'both' ? 'white' : playerColor)}
              >
                <span className="choice-icon">🤖</span>
                <span>Aura AI Coach</span>
              </button>
              <button
                type="button"
                className={`setup-choice-btn ${playerColor === 'both' ? 'active' : ''}`}
                onClick={() => setPlayerColor('both')}
              >
                <span className="choice-icon">👥</span>
                <span>Self-Play / Sandbox</span>
              </button>
            </div>
          </div>

          {/* AI Difficulty (only if playing vs AI) */}
          {playerColor !== 'both' && (
            <div className="setup-group">
              <label className="setup-label">AI Difficulty Level</label>
              <div className="setup-buttons-grid col-3">
                <button
                  type="button"
                  className={`setup-choice-btn ${difficulty === 'beginner' ? 'active' : ''}`}
                  onClick={() => setDifficulty('beginner')}
                >
                  <span className="choice-level">Beginner</span>
                  <span className="choice-sub">Tactical Help</span>
                </button>
                <button
                  type="button"
                  className={`setup-choice-btn ${difficulty === 'intermediate' ? 'active' : ''}`}
                  onClick={() => setDifficulty('intermediate')}
                >
                  <span className="choice-level">Intermediate</span>
                  <span className="choice-sub">Balanced GM</span>
                </button>
                <button
                  type="button"
                  className={`setup-choice-btn ${difficulty === 'advanced' ? 'active' : ''}`}
                  onClick={() => setDifficulty('advanced')}
                >
                  <span className="choice-level">Advanced</span>
                  <span className="choice-sub">Deep Calculation</span>
                </button>
              </div>
            </div>
          )}

          {/* Side Choice (White / Black / Random) */}
          {playerColor !== 'both' && (
            <div className="setup-group">
              <label className="setup-label">Choose Side</label>
              <div className="setup-buttons-grid col-3">
                <button
                  type="button"
                  className={`setup-choice-btn ${playerColor === 'white' ? 'active' : ''}`}
                  onClick={() => setPlayerColor('white')}
                >
                  <span className="choice-icon">♔</span>
                  <span>Play as White</span>
                </button>
                <button
                  type="button"
                  className={`setup-choice-btn ${playerColor === 'black' ? 'active' : ''}`}
                  onClick={() => setPlayerColor('black')}
                >
                  <span className="choice-icon">♚</span>
                  <span>Play as Black</span>
                </button>
                <button
                  type="button"
                  className={`setup-choice-btn ${playerColor === 'white' && Math.random() > 0.5 ? 'active' : ''}`}
                  onClick={() => setPlayerColor(Math.random() > 0.5 ? 'white' : 'black')}
                >
                  <span className="choice-icon">🎲</span>
                  <span>Random Side</span>
                </button>
              </div>
            </div>
          )}

          {/* Time Controls */}
          <div className="setup-group">
            <label className="setup-label">Time Control</label>
            <div className="setup-buttons-grid col-3">
              <button
                type="button"
                className={`setup-choice-btn ${timeControl === '180_0' ? 'active' : ''}`}
                onClick={() => setTimeControl('180_0')}
              >
                <span className="choice-level">3 Min</span>
                <span className="choice-sub">Blitz (3|0)</span>
              </button>
              <button
                type="button"
                className={`setup-choice-btn ${timeControl === '300_0' ? 'active' : ''}`}
                onClick={() => setTimeControl('300_0')}
              >
                <span className="choice-level">5 Min</span>
                <span className="choice-sub">Rapid (5|0)</span>
              </button>
              <button
                type="button"
                className={`setup-choice-btn ${timeControl === '600_0' ? 'active' : ''}`}
                onClick={() => setTimeControl('600_0')}
              >
                <span className="choice-level">10 Min</span>
                <span className="choice-sub">Standard (10|0)</span>
              </button>
              <button
                type="button"
                className={`setup-choice-btn ${timeControl === '900_10' ? 'active' : ''}`}
                onClick={() => setTimeControl('900_10')}
              >
                <span className="choice-level">15 | 10</span>
                <span className="choice-sub">Incremental</span>
              </button>
              <button
                type="button"
                className={`setup-choice-btn ${timeControl === 'unlimited' ? 'active' : ''}`}
                onClick={() => setTimeControl('unlimited')}
              >
                <span className="choice-level">Unlimited</span>
                <span className="choice-sub">No Clock</span>
              </button>
            </div>
          </div>
        </div>

        <div className="setup-footer">
          {onCancel && (
            <button type="button" className="btn-cancel" onClick={onCancel}>
              Cancel
            </button>
          )}
          <button type="button" className="btn-start-game" onClick={handleStart}>
            🚀 Start Match
          </button>
        </div>
      </div>
    </div>
  );
};
