import React, { useState } from 'react';
import { CacheDashboard } from '../CacheDashboard';
import { CoachLabDashboard } from '../coach-lab/CoachLabDashboard';
import { PlayerDashboard } from '../PlayerDashboard';
import { Tooltip, InfoPopover } from '../ui/Tooltip';
import './MentorDashboard.css';

interface MentorDashboardProps {
  userId: string;
  apiBaseUrl: string;
}

export const MentorDashboard: React.FC<MentorDashboardProps> = ({ userId, apiBaseUrl }) => {
  const [activeSubTab, setActiveSubTab] = useState<'cache' | 'coach_lab' | 'player_model'>('coach_lab');

  return (
    <div className="mentor-showcase-container">
      {/* Top Header */}
      <div className="mentor-header">
        <div>
          <div className="mentor-title-row">
            <h2>🔬 Mentor & Research Observatory</h2>
            <span className="mentor-badge">TECHNICAL INSPECTION LAYER</span>
          </div>
          <p className="mentor-description">
            Full operational transparency for technical reviewers & researchers. Every metric is live and directly traced to underlying algorithms, backend services, engine calculations, and persistent state.
          </p>
        </div>

        {/* Tab Selection Navigation */}
        <div className="mentor-tabs">
          <Tooltip content="Inspect multi-level caching performance, hit ratios, saved tokens, and cost savings." position="bottom">
            <button
              className={`mentor-tab-btn ${activeSubTab === 'cache' ? 'active' : ''}`}
              onClick={() => setActiveSubTab('cache')}
            >
              ⚡ Engine & Cache Telemetry
            </button>
          </Tooltip>

          <Tooltip content="View grounding decision traces, validation attempts, and coaching session logs." position="bottom">
            <button
              className={`mentor-tab-btn ${activeSubTab === 'coach_lab' ? 'active' : ''}`}
              onClick={() => setActiveSubTab('coach_lab')}
            >
              🧠 Coach Intel Observatory
            </button>
          </Tooltip>

          <Tooltip content="Explore Bayesian Player DNA traits, skill ratings, SRS schedule, and game records." position="bottom">
            <button
              className={`mentor-tab-btn ${activeSubTab === 'player_model' ? 'active' : ''}`}
              onClick={() => setActiveSubTab('player_model')}
            >
              🧬 Player Model & DNA
            </button>
          </Tooltip>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="mentor-content-body">
        {activeSubTab === 'cache' && (
          <div className="mentor-subpanel">
            <div className="subpanel-intro">
              <div className="intro-title">
                <h3>Multi-Level Caching & Computational Telemetry</h3>
                <InfoPopover
                  title="Cache Hit Ratio"
                  description="Percentage of engine/coaching evaluations served directly from memory/database instead of invoking Stockfish or LLM APIs."
                />
              </div>
              <p>Monitors hardware resource optimization, saved Stockfish cycles, and reduced API latency.</p>
            </div>
            <CacheDashboard apiBaseUrl={apiBaseUrl} />
          </div>
        )}

        {activeSubTab === 'coach_lab' && (
          <div className="mentor-subpanel">
            <div className="subpanel-intro">
              <div className="intro-title">
                <h3>Coach Intelligence & Decision Trace Pipeline</h3>
                <InfoPopover
                  title="Grounding Validation"
                  description="Rule-based chess board verification validating LLM natural language claims against calculated engine PVs to eliminate hallucinations."
                />
              </div>
              <p>Live event logs, Pydantic validation retries, and step-by-step coaching decision traces.</p>
            </div>
            <CoachLabDashboard userId={userId} apiBaseUrl={apiBaseUrl} />
          </div>
        )}

        {activeSubTab === 'player_model' && (
          <div className="mentor-subpanel">
            <div className="subpanel-intro">
              <div className="intro-title">
                <h3>Bayesian Player Skill Model & Spaced Repetition (SRS)</h3>
                <InfoPopover
                  title="Player DNA"
                  description="Bayesian confidence-weighted skill estimates across tactical, opening, middlegame, and endgame categories updated after each game."
                />
              </div>
              <p>Detailed trait profiles, forgetting-curve SRS schedules, and historical game records.</p>
            </div>
            <PlayerDashboard userId={userId} apiBaseUrl={apiBaseUrl} />
          </div>
        )}
      </div>
    </div>
  );
};
