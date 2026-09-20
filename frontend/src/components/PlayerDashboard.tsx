import React, { useEffect, useState } from 'react';
import type { PlayerProfile, CoachMemory } from '../types';
import './PlayerDashboard.css';

interface SkillState {
  player_id: string;
  skill_id: string;
  confidence: number;
  score: number;
  mastery: number;
  evidence_count: number;
  status: string;
  last_evidence_at: string | null;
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
  next_review_at: string | null;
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

interface PlayerDashboardProps {
  userId: string;
  apiBaseUrl: string;
}

const interpretSkill = (score: number) => {
  if (score < 40) return { label: 'Needs Practice', cls: 'score-needs-practice' };
  if (score < 60) return { label: 'Developing', cls: 'score-developing' };
  if (score < 75) return { label: 'Good', cls: 'score-good' };
  if (score < 90) return { label: 'Strong', cls: 'score-strong' };
  return { label: 'Excellent', cls: 'score-excellent' };
};

const getPerformanceLevel = (accuracy: number, games: number) => {
  if (games === 0) return 'Needs Games';
  if (accuracy < 50) return 'Beginner';
  if (accuracy < 65) return 'Developing';
  if (accuracy < 80) return 'Solid';
  return 'Advanced';
};

const formatSkillName = (str: string) => {
  return str.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
};

const getConfidenceLabel = (conf: number, count: number) => {
  if (count === 0) return 'No Signal Yet';
  if (conf < 0.3) return 'Low Confidence';
  if (conf < 0.7) return 'Medium Confidence';
  return 'High Confidence';
};

export const PlayerDashboard: React.FC<PlayerDashboardProps> = ({ userId, apiBaseUrl }) => {
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [memories, setMemories] = useState<CoachMemory[]>([]);
  const [skillsData, setSkillsData] = useState<SkillState[]>([]);
  const [gameHistory, setGameHistory] = useState<GameRecord[]>([]);
  const [srsItems, setSrsItems] = useState<SrsItem[]>([]);
  
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchPlayerData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [profRes, memRes, skillsRes, gamesRes, srsRes] = await Promise.all([
        fetch(`${apiBaseUrl}/api/player/${userId}`, { headers: { 'X-User-Id': userId } }),
        fetch(`${apiBaseUrl}/api/player/${userId}/memories?limit=10`, { headers: { 'X-User-Id': userId } }),
        fetch(`${apiBaseUrl}/api/player/${userId}/skills`, { headers: { 'X-User-Id': userId } }),
        fetch(`${apiBaseUrl}/api/player/${userId}/games?limit=10`, { headers: { 'X-User-Id': userId } }),
        fetch(`${apiBaseUrl}/api/player/${userId}/srs`, { headers: { 'X-User-Id': userId } }),
      ]);

      if (!profRes.ok) throw new Error('Failed to load player profile overview.');
      
      const profData: PlayerProfile = await profRes.json();
      setProfile(profData);
      
      if (memRes.ok) {
        const memData: CoachMemory[] = await memRes.json();
        setMemories(memData);
      }
      
      if (skillsRes.ok) {
        const pSkills = await skillsRes.json();
        setSkillsData(pSkills.skills || []);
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
      <div className="empty-state" style={{ marginTop: '20vh' }}>
        <div className="empty-state-icon">⏳</div>
        <h3>Loading your profile...</h3>
        <p>Crunching the latest statistics from the Chess Coach brain.</p>
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className="empty-state" style={{ marginTop: '20vh' }}>
        <div className="empty-state-icon">⚠️</div>
        <h3>Unable to load your chess profile.</h3>
        <p>{error || 'An unexpected error occurred.'}</p>
        <button className="btn-action" style={{ marginTop: '16px' }} onClick={fetchPlayerData}>Try Again</button>
      </div>
    );
  }

  const { games_played } = profile;

  // Deriving Strengths & Weaknesses dynamically from Live Backend Model
  const validSkills = skillsData.filter(s => s.evidence_count >= 1);
  const strengths = validSkills.filter(s => s.score >= 55).sort((a, b) => b.score - a.score);
  const weaknesses = validSkills.filter(s => s.score < 50 && s.confidence >= 0.3).sort((a, b) => a.score - b.score);

  const strongestArea = strengths.length > 0 ? formatSkillName(strengths[0].skill_id) : 'Play more games';
  const mainFocus = weaknesses.length > 0 ? formatSkillName(weaknesses[0].skill_id) : 'Keep Playing';

  // Setup historic charts
  const reversedHistory = [...gameHistory].reverse();
  const getProgressMsg = () => {
    if (reversedHistory.length < 2) return { text: 'More games needed', cls: 'text-muted' };
    const latestAcc = reversedHistory[reversedHistory.length - 1].accuracy;
    const prevAcc = reversedHistory[reversedHistory.length - 2].accuracy;
    const diff = (latestAcc - prevAcc).toFixed(1);
    if (latestAcc > prevAcc) return { text: `Improved by ${diff}% in latest game`, cls: 'metric-positive' };
    return { text: `Dropped by ${Math.abs(parseFloat(diff))}% in latest game`, cls: 'metric-warning' };
  };

  return (
    <div className="dashboard-container-v2">
      <div className="dashboard-header-v2">
        <div>
          <h1>My Chess Profile</h1>
          <div className="dashboard-subtitle-v2">
            Understand your game, improve your weaknesses, and track your progress.
          </div>
          <div style={{ marginTop: '12px' }}>
            <span className="player-info-pill">Player: {profile.user_id}</span>
            <span className="player-info-pill">{games_played} Analyzed {games_played === 1 ? 'Game' : 'Games'}</span>
            <span className="player-info-pill">Level: {profile.learning_level}</span>
          </div>
        </div>
        <button className="btn-outline btn-action" onClick={fetchPlayerData}>↺ Refresh</button>
      </div>

      {games_played === 0 ? (
        <div className="empty-state">
          <div className="empty-state-icon">♟️</div>
          <h3>Play your first game to start building your chess profile.</h3>
          <p>The AI Coach needs game data to personalize your training and skill assessments.</p>
        </div>
      ) : (
        <>
          <section className="section-v2">
            <h2>Your Chess at a Glance</h2>
            <div className="glance-grid">
              <div className="glance-card primary">
                <span className="glance-label">Overall Accuracy</span>
                <span className="glance-value">{profile.overall_accuracy.toFixed(1)}%</span>
              </div>
              <div className="glance-card">
                <span className="glance-label">Average Move Loss</span>
                <span className="glance-value metric-warning">{profile.average_acpl.toFixed(1)} cp</span>
                <span className="glance-sub">Lower is better</span>
              </div>
              <div className="glance-card">
                <span className="glance-label">Performance Level</span>
                <span className="glance-value">{getPerformanceLevel(profile.overall_accuracy, games_played)}</span>
              </div>
              <div className="glance-card">
                <span className="glance-label">Strongest Area</span>
                <span className="glance-value metric-positive">{strongestArea}</span>
              </div>
              <div className="glance-card">
                <span className="glance-label">Main Focus</span>
                <span className="glance-value metric-danger">{mainFocus}</span>
              </div>
            </div>
          </section>

          <section className="section-v2">
            <h2>Your Chess Skills</h2>
            {skillsData.length === 0 ? (
              <p className="text-muted">No skills assessed yet. Play a game to assess tactical, strategic and endgame fundamentals.</p>
            ) : (
              <div className="skills-grid">
                {skillsData.map((skill) => (
                  <div className="skill-card" key={skill.skill_id}>
                    <div className="skill-header">
                      <span className="skill-title">{formatSkillName(skill.skill_id)}</span>
                      {skill.evidence_count > 0 ? (
                        <span className={`skill-score-badge ${interpretSkill(skill.score).cls}`}>
                          {skill.score.toFixed(0)} • {interpretSkill(skill.score).label}
                        </span>
                      ) : (
                        <span className="skill-score-badge text-muted">Awaiting Data</span>
                      )}
                    </div>
                    <div className="skill-meta" style={{ marginTop: '12px' }}>
                      <span style={{ fontSize: '0.8rem', color: '#94a3b8' }}>
                         {getConfidenceLabel(skill.confidence, skill.evidence_count)} 
                         {skill.evidence_count > 0 ? ` (based on ${skill.evidence_count} observations)` : ''}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="section-v2">
            <div className="sw-grid">
              <div className="sw-section strengths">
                <h2>Your Strengths</h2>
                {strengths.length === 0 ? (
                  <p className="text-muted">More games needed to reliably identify consistent strengths.</p>
                ) : (
                  <ul className="sw-list">
                    {strengths.slice(0, 3).map((str) => (
                      <li key={str.skill_id} className="sw-item">
                        <div className="sw-item-title">✧ {formatSkillName(str.skill_id)}</div>
                        <div className="sw-item-desc">Demonstrating solid mastery across recent data.</div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="sw-section weaknesses">
                <h2>Areas That Need Work</h2>
                {weaknesses.length === 0 ? (
                  <p className="text-muted">No major critical weaknesses confidently detected in recent history.</p>
                ) : (
                  <ul className="sw-list">
                    {weaknesses.slice(0, 3).map((wk) => (
                      <li key={wk.skill_id} className="sw-item">
                        <div className="sw-item-title">⚠️ {formatSkillName(wk.skill_id)}</div>
                        <div className="sw-item-desc">High priority target based on {wk.evidence_count} evaluated moments.</div>
                        <button className="btn-action btn-outline" style={{marginTop: '8px', padding: '4px 8px', fontSize: '0.8rem'}} onClick={() => alert('Redirecting to Training Mode...')}>Start Training</button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>

          <section className="section-v2">
            <h2>What Your Coach Has Noticed</h2>
            {memories.length === 0 ? (
               <p className="text-muted">No specific recurring patterns noticed by the coach yet. Keep playing!</p>
            ) : (
              <div>
                {memories.map(mem => (
                  <div key={mem.id} className="coach-memory-card">
                    <p className="coach-memory-quote">"{mem.memory_text}"</p>
                    <div className="coach-memory-meta">
                      <strong>Pattern: </strong> {mem.category} • Seen {mem.occurrence_count} time(s) • Last seen {mem.last_updated?.slice(0, 10)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="section-v2">
            <h2>Your Review Plan</h2>
            <p className="dashboard-subtitle-v2" style={{marginBottom: '20px', fontSize: '0.95rem'}}>
              Review important skills at the right time to help you remember them permanently. Powered by our Smart Review System.
            </p>
            {srsItems.length === 0 ? (
               <p className="text-muted">No skills are currently scheduled in your review pipeline.</p>
            ) : (
              <div>
                {srsItems.map(srs => {
                  const isHigh = srs.priority === 'High';
                  const isMastered = srs.value === 5; // Assumed System Mastered or Graduated State
                  return (
                    <div key={srs.trait_name} className={`srs-item ${isHigh ? 'srs-due-now' : isMastered ? '' : 'srs-due-soon'}`}>
                      <div>
                        <div style={{fontWeight: 600, color: '#f1f5f9'}}>{srs.display_name}</div>
                        <div style={{fontSize: '0.85rem', color: '#94a3b8', marginTop: '4px'}}>
                          {isHigh ? 'Due for review today to reinforce the habit.' : 
                           isMastered ? 'Currently consistently strong. Ready for a later review.' : 
                           `Scheduled to review in ${srs.interval_days} days.`}
                        </div>
                      </div>
                      {!isMastered && (
                        <button className="btn-action" onClick={() => alert('Starting Practice Drill...')}>Review Now</button>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </section>

          <section className="section-v2">
            <h2>Performance Over Time</h2>
            {reversedHistory.length < 2 ? (
              <p className="text-muted">Play at least 2 analyzed games to reveal your performance trend.</p>
            ) : (
              <div style={{background: '#1e293b', border: '1px solid #334155', borderRadius: '12px', padding: '24px'}}>
                <div style={{marginBottom: '16px'}}>
                   <strong>Accuracy Trend: </strong> <span className={getProgressMsg().cls}>{getProgressMsg().text}</span>
                </div>
                <div style={{ position: 'relative', width: '100%', maxWidth: '600px', height: '150px' }}>
                  <svg viewBox="0 0 600 150" style={{ width: '100%', height: '100%', overflow: 'visible' }}>
                    {/* Background Grid Lines */}
                    <line x1="0" y1="0" x2="600" y2="0" stroke="#334155" strokeDasharray="4 4" />
                    <line x1="0" y1="75" x2="600" y2="75" stroke="#334155" strokeDasharray="4 4" />
                    <line x1="0" y1="150" x2="600" y2="150" stroke="#334155" strokeDasharray="4 4" />

                    {/* Data Line */}
                    <polyline
                      fill="none"
                      stroke="#38bdf8"
                      strokeWidth="3"
                      points={reversedHistory.map((g, i) => `${(i / (reversedHistory.length - 1)) * 600},${150 - (g.accuracy / 100 * 150)}`).join(' ')}
                    />

                    {/* Data Points */}
                    {reversedHistory.map((g, i) => {
                      const x = (i / (reversedHistory.length - 1)) * 600;
                      const y = 150 - (g.accuracy / 100 * 150);
                      return (
                        <circle key={i} cx={x} cy={y} r="5" fill="#0f172a" stroke="#38bdf8" strokeWidth="2">
                          <title>{g.played_at?.slice(0, 10)} - {g.accuracy.toFixed(1)}%</title>
                        </circle>
                      );
                    })}
                  </svg>
                  <div style={{display: 'flex', justifyContent: 'space-between', marginTop: '12px', fontSize: '0.75rem', color: '#64748b'}}>
                    <span>Earliest</span>
                    <span>Latest</span>
                  </div>
                </div>
              </div>
            )}
          </section>

          <section className="section-v2">
            <h2>Recent Games</h2>
            {gameHistory.length === 0 ? (
              <p className="text-muted">No analyzed games yet.</p>
            ) : (
              <div style={{overflowX: 'auto', borderRadius: '8px', border: '1px solid #334155'}}>
                <table className="history-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Moves</th>
                      <th>Your Accuracy</th>
                      <th>Avg Move Loss</th>
                    </tr>
                  </thead>
                  <tbody>
                    {gameHistory.map(g => (
                      <tr key={g.id}>
                        <td>{g.played_at ? g.played_at.slice(0, 10) : 'Recent'}</td>
                        <td>{g.move_count}</td>
                        <td className={g.accuracy < 50 ? 'metric-warning' : 'metric-positive'}>{g.accuracy.toFixed(1)}%</td>
                        <td>{g.average_acpl.toFixed(1)} cp</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <details className="technical-accordion">
            <summary className="technical-summary">
              Technical Analysis & Research Insights
            </summary>
            <div className="technical-content">
              <div><strong>EMA Skill Math System:</strong></div>
              {skillsData.length === 0 ? (
                <div>No raw EMA arrays populated.</div>
              ) : (
                skillsData.map(s => (
                  <div key={s.skill_id} style={{marginBottom: '4px'}}>
                    - {s.skill_id}: score={s.score.toFixed(4)}, conf={s.confidence.toFixed(4)}, ev_count={s.evidence_count}, status={s.status}
                  </div>
                ))
              )}
              
              <div style={{marginTop: '16px'}}><strong>System Debug Info:</strong></div>
              <div>- Backend Storage ID: {profile.user_id}</div>
              <div>- Total Analyzed Payload Size: {gameHistory.reduce((acc, g) => acc + (g.pgn?.length || 0), 0)} characters</div>
              <div>- Sourced from active SQlite Stateful Memory Store.</div>
            </div>
          </details>
        </>
      )}
    </div>
  );
};
