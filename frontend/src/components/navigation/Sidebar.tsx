import React from 'react';
import { Tooltip } from '../ui/Tooltip';
import './Sidebar.css';

export type MainNavMode = 'play' | 'learn' | 'train' | 'analysis' | 'progress' | 'mentor' | 'improve';

interface SidebarProps {
  mode: MainNavMode;
  onSelectMode: (mode: MainNavMode) => void;
  userId: string;
  onChangeUser: () => void;
  difficulty: string;
  onDifficultyChange: (diff: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  mode,
  onSelectMode,
  userId,
  onChangeUser,
  difficulty,
  onDifficultyChange,
}) => {
  return (
    <aside className="aura-sidebar">
      {/* Brand Header */}
      <div className="brand-container">
        <div className="brand-logo-icon">⚡</div>
        <div className="brand-info">
          <span className="brand-title">Aura Chess</span>
          <span className="brand-subtitle">AI COACHING PLATFORM</span>
        </div>
      </div>

      {/* Primary Player Navigation */}
      <nav className="sidebar-nav">
        <Tooltip content="Play chess against Aura AI with real-time feedback." position="right">
          <button
            className={`aura-nav-item ${mode === 'play' ? 'active' : ''}`}
            onClick={() => onSelectMode('play')}
          >
            <span className="nav-icon">🎮</span>
            <span className="nav-label">PLAY</span>
          </button>
        </Tooltip>

        <Tooltip content="Explore candidate moves and positional explanations." position="right">
          <button
            className={`aura-nav-item ${mode === 'learn' ? 'active' : ''}`}
            onClick={() => onSelectMode('learn')}
          >
            <span className="nav-icon">🎓</span>
            <span className="nav-label">LEARN</span>
          </button>
        </Tooltip>

        <Tooltip content="Practice tactics & ask hypothetical what-if questions." position="right">
          <button
            className={`aura-nav-item ${mode === 'train' ? 'active' : ''}`}
            onClick={() => onSelectMode('train')}
          >
            <span className="nav-icon">🏋️</span>
            <span className="nav-label">TRAIN</span>
          </button>
        </Tooltip>

        <Tooltip content="Adaptive positional training targeted at your specific weaknesses." position="right">
          <button
            className={`aura-nav-item ${mode === 'improve' ? 'active' : ''}`}
            onClick={() => onSelectMode('improve')}
          >
            <span className="nav-icon">🎯</span>
            <span className="nav-label">IMPROVE</span>
          </button>
        </Tooltip>

        <Tooltip content="Stockfish live analysis, PV evaluation, & PGN game reviews." position="right">
          <button
            className={`aura-nav-item ${mode === 'analysis' ? 'active' : ''}`}
            onClick={() => onSelectMode('analysis')}
          >
            <span className="nav-icon">🔍</span>
            <span className="nav-label">ANALYZE</span>
          </button>
        </Tooltip>

        <Tooltip content="View player DNA, rating trends, and persistent game history." position="right">
          <button
            className={`aura-nav-item ${mode === 'progress' ? 'active' : ''}`}
            onClick={() => onSelectMode('progress')}
          >
            <span className="nav-icon">📊</span>
            <span className="nav-label">PROGRESS</span>
          </button>
        </Tooltip>
      </nav>

      {/* Secondary / Mentor & Research Section */}
      <div className="sidebar-mentor-section">
        <span className="section-label">RESEARCH & OBSERVATORY</span>
        <Tooltip content="Inspect Engine Telemetry, Grounding Decision Traces, Player DNA Models & Cache Metrics." position="right">
          <button
            className={`aura-nav-item mentor-item ${mode === 'mentor' ? 'active' : ''}`}
            onClick={() => onSelectMode('mentor')}
          >
            <span className="nav-icon">🔬</span>
            <span className="nav-label">Mentor Lab</span>
          </button>
        </Tooltip>
      </div>

      {/* Footer Profile & Settings */}
      <div className="sidebar-footer">
        <div className="sidebar-user-pill">
          <span className="user-pill-icon">👤</span>
          <span className="user-pill-name">{userId || 'Guest'}</span>
          <button className="user-pill-change" onClick={onChangeUser} title="Change player ID">
            ✎
          </button>
        </div>

        <div className="sidebar-control-group">
          <label>Coach Profile:</label>
          <select
            value={difficulty}
            onChange={(e) => onDifficultyChange(e.target.value)}
            className="aura-select"
          >
            <option value="beginner">Beginner (Tactical Guidance)</option>
            <option value="intermediate">Intermediate (Balanced GM)</option>
            <option value="advanced">Advanced (Deep Calculation)</option>
          </select>
        </div>
      </div>
    </aside>
  );
};
