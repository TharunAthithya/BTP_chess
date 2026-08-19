import React from 'react';
import './ChessClock.css';

interface ChessClockProps {
  whiteTime: number;
  blackTime: number;
  activeTurn: 'w' | 'b';
  increment: number;
  isMuted: boolean;
  onToggleMute: () => void;
  onPresetChange: (seconds: number, increment: number) => void;
}

export const ChessClock: React.FC<ChessClockProps> = ({
  whiteTime,
  blackTime,
  activeTurn,
  increment,
  isMuted,
  onToggleMute,
  onPresetChange,
}) => {
  const formatTime = (totalSec: number) => {
    const min = Math.floor(totalSec / 60);
    const sec = totalSec % 60;
    return `${min}:${sec < 10 ? '0' : ''}${sec}`;
  };

  const getWarningClass = (sec: number, isActive: boolean) => {
    if (!isActive) return '';
    if (sec <= 5) return 'time-danger pulse';
    if (sec <= 10) return 'time-warning pulse';
    if (sec <= 30) return 'time-caution';
    return '';
  };

  return (
    <div className="chess-clock-card" aria-label="Chess Clocks">
      <div className="clock-bar">
        {/* Black Clock */}
        <div className={`clock-box black ${activeTurn === 'b' ? 'active' : ''} ${getWarningClass(blackTime, activeTurn === 'b')}`}>
          <span className="clock-label">♚ Black</span>
          <span className="clock-time">{formatTime(blackTime)}</span>
        </div>

        {/* Control bar */}
        <div className="clock-presets-bar">
          <select
            className="clock-preset-select"
            onChange={(e) => {
              const [m, inc] = e.target.value.split('+').map(Number);
              onPresetChange(m * 60, inc);
            }}
            defaultValue="5+0"
          >
            <option value="1+0">1 min (Bullet)</option>
            <option value="3+0">3 min (Blitz)</option>
            <option value="3+2">3+2 (Blitz)</option>
            <option value="5+0">5 min (Blitz)</option>
            <option value="5+3">5+3 (Blitz)</option>
            <option value="10+0">10 min (Rapid)</option>
            <option value="15+10">15+10 (Rapid)</option>
          </select>

          <button className="btn-mute-toggle" onClick={onToggleMute} aria-label={isMuted ? 'Unmute Audio' : 'Mute Audio'}>
            {isMuted ? '🔇' : '🔔'}
          </button>
        </div>

        {/* White Clock */}
        <div className={`clock-box white ${activeTurn === 'w' ? 'active' : ''} ${getWarningClass(whiteTime, activeTurn === 'w')}`}>
          <span className="clock-label">♔ White</span>
          <span className="clock-time">{formatTime(whiteTime)}</span>
        </div>
      </div>
      {increment > 0 && <div className="clock-inc-tag">+{increment}s increment</div>}
    </div>
  );
};
