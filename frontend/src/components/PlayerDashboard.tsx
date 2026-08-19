import React, { useEffect, useState } from 'react';
import type { PlayerProfile, CoachMemory } from '../types';

interface DnaTrait {
  trait_name: string;
  value: number;
  confidence: number;
  trend: string;
  evidence_count: number;
}

interface PlayerDashboardProps {
  userId: string;
  apiBaseUrl: string;
}

interface GameRecord {
  id: number;
  user_id: string;
  pgn: string;
  accuracy: number;
  average_acpl: number;
  move_count: number;
  played_at: string;
}

interface SrsItem {
  trait_name: string;
  display_name: string;
  value: number;
  confidence: number;
  trend: string;
  interval_days: number;
  priority: string;
  recommended_drill: string;
}

export const PlayerDashboard: React.FC<PlayerDashboardProps> = ({ userId, apiBaseUrl }) => {
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [memories, setMemories] = useState<CoachMemory[]>([]);
  const [dnaTraits, setDnaTraits] = useState<DnaTrait[]>([]);
  const [gameHistory, setGameHistory] = useState<GameRecord[]>([]);
  const [srsItems, setSrsItems] = useState<SrsItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchPlayerData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [profRes, memRes, dnaRes, gamesRes, srsRes] = await Promise.all([
        fetch(`${apiBaseUrl}/api/player/${userId}`),
        fetch(`${apiBaseUrl}/api/player/${userId}/memories?limit=10`),
        fetch(`${apiBaseUrl}/api/player/${userId}/dna`),
        fetch(`${apiBaseUrl}/api/player/${userId}/games?limit=10`),
        fetch(`${apiBaseUrl}/api/player/${userId}/srs`),
      ]);

      if (!profRes.ok) throw new Error('Failed to load player profile');
      const profData: PlayerProfile = await profRes.json();
      setProfile(profData);

      if (memRes.ok) {
        const memData: CoachMemory[] = await memRes.json();
        setMemories(memData);
      }

      if (dnaRes.ok) {
        const dnaData = await dnaRes.json();
        setDnaTraits(dnaData.traits || []);
      }

      if (gamesRes.ok) {
        const gamesData = await gamesRes.json();
        setGameHistory(gamesData.games || []);
      }

      if (srsRes.ok) {
        const srsData = await srsRes.json();
        setSrsItems(srsData.srs_schedule || []);
      }
    } catch (err: any) {
      console.error(err);
      setError(err.message || 'Error fetching player stats');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPlayerData();
  }, [userId, apiBaseUrl]);

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner"></div>
        <p>Loading Player Profile & Coaching Memory...</p>
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className="error-card">
        <h4>⚠️ Failed to load Player Profile</h4>
        <p>{error || 'No data found'}</p>
        <button className="btn-secondary" style={{ marginTop: '12px' }} onClick={fetchPlayerData}>Retry</button>
      </div>
    );
  }

  // Derive Recommended Training Areas dynamically
  const recommendedAreas: string[] = [];
  if (profile.opening_accuracy < 65) recommendedAreas.push('Opening Theory & Center Control');
  if (profile.middlegame_accuracy < 65) recommendedAreas.push('Middlegame Tactics & Outposts');
  if (profile.endgame_accuracy < 65) recommendedAreas.push('Endgame Conversion & Pawn Escort');
  if (profile.piece_safety < 0.6) recommendedAreas.push('Tactical Blunder Prevention & Hanging Pieces');
  if (profile.queen_safety < 0.6) recommendedAreas.push('Queen Safety & Proactive Defense');
  if (recommendedAreas.length === 0) recommendedAreas.push('Complex Calculation & Positional Strategy');

  // Calculate overall learning progress index (0 - 100%)
  const progressIndex = Math.min(100, Math.round(
    (profile.overall_accuracy * 0.4) +
    (profile.piece_safety * 30) +
    ((profile.rating - 800) / 20)
  ));

  return (
    <div className="dashboard-container">
      <div className="dashboard-header-row">
        <div>
          <h2>👤 Player Dashboard</h2>
          <span className="dashboard-subtitle">User ID: {profile.user_id} | Level: {profile.learning_level} | Style: {profile.difficulty}</span>
        </div>
        <button className="btn-secondary" onClick={fetchPlayerData}>↺ Refresh Statistics</button>
      </div>

      {/* Top Level Summary Cards */}
      <div className="stats-grid dashboard-summary-grid">
        <div className="stat-card">
          <span className="stat-label">Games Played</span>
          <span className="stat-value">{profile.games_played}</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">Accuracy</span>
          <span className="stat-value" style={{ color: 'var(--accent-emerald)' }}>{profile.overall_accuracy}%</span>
        </div>
        <div className="stat-card">
          <span className="stat-label">ACPL</span>
          <span className="stat-value highlight-loss">{profile.average_acpl} cp</span>
        </div>
      </div>

      {/* Ratings Breakdown Grid */}
      <div className="exp-card">
        <h3>🏆 Phase & Skill Ratings</h3>
        <div className="ratings-grid">
          <div className="rating-pill">
            <span className="rating-label">Opening Rating</span>
            <span className="rating-score">{profile.opening_rating}</span>
            <span className="rating-acc">({profile.opening_accuracy}% Acc)</span>
          </div>
          <div className="rating-pill">
            <span className="rating-label">Middlegame Rating</span>
            <span className="rating-score">{profile.middlegame_rating}</span>
            <span className="rating-acc">({profile.middlegame_accuracy}% Acc)</span>
          </div>
          <div className="rating-pill">
            <span className="rating-label">Endgame Rating</span>
            <span className="rating-score">{profile.endgame_rating}</span>
            <span className="rating-acc">({profile.endgame_accuracy}% Acc)</span>
          </div>
          <div className="rating-pill">
            <span className="rating-label">Tactical Rating</span>
            <span className="rating-score">{profile.tactical_rating}</span>
          </div>
        </div>
      </div>

      {/* Safety & Aggression Index */}
      <div className="exp-card">
        <h3>🛡️ Safety & Style Index</h3>
        <div className="safety-grid">
          <div className="safety-item">
            <span>Aggression Score</span>
            <div className="progress-bar-bg">
              <div className="progress-bar-fill aggression" style={{ width: `${Math.round(profile.aggression_score * 100)}%` }} />
            </div>
            <strong>{Math.round(profile.aggression_score * 100)}%</strong>
          </div>
          <div className="safety-item">
            <span>Piece Safety</span>
            <div className="progress-bar-bg">
              <div className="progress-bar-fill safety" style={{ width: `${Math.round(profile.piece_safety * 100)}%` }} />
            </div>
            <strong>{Math.round(profile.piece_safety * 100)}%</strong>
          </div>
          <div className="safety-item">
            <span>King Safety</span>
            <div className="progress-bar-bg">
              <div className="progress-bar-fill king" style={{ width: `${Math.round(profile.king_safety * 100)}%` }} />
            </div>
            <strong>{Math.round(profile.king_safety * 100)}%</strong>
          </div>
          <div className="safety-item">
            <span>Queen Safety</span>
            <div className="progress-bar-bg">
              <div className="progress-bar-fill queen" style={{ width: `${Math.round(profile.queen_safety * 100)}%` }} />
            </div>
            <strong>{Math.round(profile.queen_safety * 100)}%</strong>
          </div>
        </div>
      </div>

      {/* Strengths & Weaknesses */}
      <div className="concept-advice-row">
        <div className="exp-card better">
          <h3>💪 Strengths</h3>
          {profile.strengths && profile.strengths.length > 0 ? (
            <ul className="bullet-list">
              {profile.strengths.map((st, i) => (
                <li key={i}>{st}</li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">Play more games to reveal your tactical & strategic strengths.</p>
          )}
        </div>

        <div className="exp-card weaker">
          <h3>🎯 Weaknesses</h3>
          {profile.weaknesses && profile.weaknesses.length > 0 ? (
            <ul className="bullet-list">
              {profile.weaknesses.map((wk, i) => (
                <li key={i}>{wk}</li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">No critical weaknesses detected yet!</p>
          )}
        </div>
      </div>

      {/* Learning Progress & Recommended Training Areas */}
      <div className="exp-card">
        <h3>📈 Learning Progress & Recommended Training Areas</h3>
        <div className="progress-section">
          <div className="progress-header">
            <span>Learning Progress</span>
            <strong>{progressIndex}%</strong>
          </div>
          <div className="progress-bar-bg large">
            <div className="progress-bar-fill main" style={{ width: `${progressIndex}%` }} />
          </div>
        </div>
        <div className="training-recommendations" style={{ marginTop: '16px' }}>
          <strong>Recommended Training Areas:</strong>
          <ul className="bullet-list">
            {recommendedAreas.map((area, idx) => (
              <li key={idx}>📌 {area}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Spaced Repetition (SRS) Adaptive Schedule */}
      {srsItems.length > 0 && (
        <div className="exp-card srs-card">
          <h3>🎯 Spaced Repetition (SRS) Review Schedule</h3>
          <p className="panel-sub" style={{ marginBottom: '14px', fontSize: '0.8rem', opacity: 0.7 }}>
            Ebbinghaus forgetting-curve scheduled drills tailored to your confidence & performance.
          </p>
          <div className="ratings-grid">
            {srsItems.map((item) => {
              const pillCls = item.priority === 'High' ? 'loss' : item.priority === 'Medium' ? 'highlight-loss' : '';
              return (
                <div key={item.trait_name} className="rating-pill">
                  <span className="rating-label">{item.display_name}</span>
                  <span className={`rating-score ${pillCls}`}>
                    {item.priority === 'High' ? '🔴 Due Today' : item.priority === 'Medium' ? '🟡 Due in 3d' : '🟢 Mastered'}
                  </span>
                  <span className="rating-acc">({item.recommended_drill})</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* DNA Traits Profile */}
      <div className="exp-card dna-card">
        <h3>🧬 DNA Skill Profile</h3>
        <p className="panel-sub" style={{ marginBottom: '16px', fontSize: '0.8rem', opacity: 0.7 }}>
          Bayesian confidence-weighted skill estimates — updated after every game.
        </p>
        {dnaTraits.length === 0 ? (
          <p className="text-muted">No DNA data yet. Play games to build your skill profile.</p>
        ) : (
          <div className="dna-traits-grid">
            {dnaTraits.map((trait) => {
              const trendIcon = trait.trend === 'improving' ? '↑' : trait.trend === 'declining' ? '↓' : '→';
              const trendCls = trait.trend === 'improving' ? 'trend-up' : trait.trend === 'declining' ? 'trend-down' : 'trend-stable';
              const label = trait.trait_name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
              return (
                <div key={trait.trait_name} className="dna-trait-row">
                  <div className="dna-trait-header">
                    <span className="dna-trait-name">{label}</span>
                    <span className={`dna-trend ${trendCls}`}>{trendIcon}</span>
                    <span className="dna-evidence">n={trait.evidence_count}</span>
                  </div>
                  <div className="dna-bars">
                    <div className="dna-bar-wrap" title={`Skill: ${trait.value.toFixed(1)}`}>
                      <div className="dna-bar-label">Skill</div>
                      <div className="dna-bar-bg">
                        <div className="dna-bar-fill skill" style={{ width: `${trait.value}%` }} />
                      </div>
                      <span className="dna-bar-val">{trait.value.toFixed(0)}</span>
                    </div>
                    <div className="dna-bar-wrap" title={`Confidence: ${trait.confidence.toFixed(1)}%`}>
                      <div className="dna-bar-label">Confidence</div>
                      <div className="dna-bar-bg">
                        <div className="dna-bar-fill confidence" style={{ width: `${trait.confidence}%` }} />
                      </div>
                      <span className="dna-bar-val">{trait.confidence.toFixed(0)}%</span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Game History & Performance Trend */}
      <div className="exp-card history-card">
        <h3>📜 Game History & Performance Trend</h3>
        {gameHistory.length === 0 ? (
          <p className="text-muted">No game history recorded yet. Review games in Analysis Mode to build your performance history.</p>
        ) : (
          <div className="game-history-section">
            <div className="move-table-wrap" style={{ marginTop: '12px' }}>
              <table className="move-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Date</th>
                    <th>Moves</th>
                    <th>Accuracy</th>
                    <th>Avg ACPL</th>
                  </tr>
                </thead>
                <tbody>
                  {gameHistory.map((g, idx) => (
                    <tr key={g.id || idx}>
                      <td>#{gameHistory.length - idx}</td>
                      <td>{g.played_at ? g.played_at.slice(0, 10) : 'Recent'}</td>
                      <td>{g.move_count} moves</td>
                      <td><strong style={{ color: 'var(--accent-emerald)' }}>{g.accuracy.toFixed(1)}%</strong></td>
                      <td className={g.average_acpl > 50 ? 'loss' : ''}>{g.average_acpl.toFixed(1)} cp</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {/* Coach Memories */}
      <div className="exp-card memories-card">
        <h3>🧠 Coach Memories</h3>
        {memories.length > 0 ? (
          <div className="memories-list">
            {memories.map((mem) => (
              <div key={mem.id} className="memory-item">
                <div className="memory-badge-row">
                  <span className={`badge-memory cat-${mem.category.toLowerCase().replace(/\s+/g, '-')}`}>
                    {mem.category}
                  </span>
                  <span className="memory-occurrences">
                    Seen {mem.occurrence_count}x
                  </span>
                  <span className="memory-importance">
                    Importance: {Math.round(mem.importance_score * 100)}%
                  </span>
                </div>
                <p className="memory-text">"{mem.memory_text}"</p>
                <span className="memory-date">Updated: {mem.last_updated}</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-muted">No long-term memories recorded yet. Play and review games to build persistent coaching notes.</p>
        )}
      </div>
    </div>
  );
};
