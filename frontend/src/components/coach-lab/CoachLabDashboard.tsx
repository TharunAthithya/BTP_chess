import { useState, useEffect } from 'react';
import { CoachLabApi } from '../../services/coach-lab-api';
import type { PlayerHistoryProfile, HistoryEvent, CoachingSessionHistory } from '../../services/coach-lab-api';
import './CoachLabDashboard.css';

interface CoachLabDashboardProps {
  userId: string;
  apiBaseUrl: string;
}

export function CoachLabDashboard({ userId, apiBaseUrl }: CoachLabDashboardProps) {
  const [activeTab, setActiveTab] = useState('Overview');
  const [profile, setProfile] = useState<PlayerHistoryProfile | null>(null);
  const [events, setEvents] = useState<HistoryEvent[]>([]);
  const [sessions, setSessions] = useState<CoachingSessionHistory[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const api = new CoachLabApi(apiBaseUrl);

  const TABS = [
    'Overview',
    'Global History',
    'Sessions',
    'Decision Trace',
    'Demo Scenarios'
  ];

  useEffect(() => {
    let mounted = true;
    async function fetchData() {
      if (!userId) return;
      setLoading(true);
      setError('');
      try {
        const [dashData, evtData, sessData] = await Promise.all([
          api.getDashboard(userId),
          api.getEvents(userId, 50),
          api.getSessions(userId, 20)
        ]);
        if (!mounted) return;
        setProfile(dashData);
        setEvents(evtData);
        setSessions(sessData);
      } catch (err: any) {
        if (mounted) setError(err.message || 'Failed to fetch Coach Lab data');
      } finally {
        if (mounted) setLoading(false);
      }
    }
    fetchData();
    return () => { mounted = false; };
  }, [userId]);

  function renderOverview() {
    if (!profile) return <EmptyState />;
    const { stats, skill_stats } = profile;
    return (
      <div className="coach-lab-overview">
        <h3>Performance Overview</h3>
        <div className="stat-cards">
          <StatCard label="Total Ops" value={stats.total_opportunities} />
          <StatCard label="Resolved Ops" value={stats.resolved_opportunities} />
          <StatCard label="Recognition %" value={(stats.recognition_rate * 100).toFixed(1) + '%'} trend="+2.3%" />
          <StatCard label="Interventions" value={stats.interventions_count} />
          <StatCard label="Retry Success" value={(stats.retry_success_rate * 100).toFixed(1) + '%'} />
        </div>
        
        <h3>Skill Breakdown</h3>
        <table className="aura-table">
          <thead>
            <tr>
              <th>Skill ID</th>
              <th>Opportunities</th>
              <th>Recognition %</th>
              <th>Retries</th>
              <th>Retry Success</th>
            </tr>
          </thead>
          <tbody>
            {skill_stats.map(s => (
              <tr key={s.skill_id}>
                <td>{s.skill_id}</td>
                <td>{s.opportunity_count}</td>
                <td>{(s.recognition_rate * 100).toFixed(1)}%</td>
                <td>{s.retry_count}</td>
                <td>{(s.retry_success_rate * 100).toFixed(1)}%</td>
              </tr>
            ))}
            {skill_stats.length === 0 && (
              <tr><td colSpan={5}>No skill data recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    );
  }

  function renderGlobalHistory() {
    if (events.length === 0) return <EmptyState />;
    return (
      <div className="coach-lab-history">
        <h3>Global Event Pipeline Trace</h3>
        <div className="vertical-timeline">
          {events.map(ev => {
            let badgeCls = 'badge-neutral';
            if (ev.summary === 'CORRECT' || ev.event_type.includes('COMPLETED')) badgeCls = 'badge-success';
            if (ev.summary === 'MISSED') badgeCls = 'badge-danger';
            
            return (
              <div key={ev.event_id} className="timeline-node">
                <div className="timeline-timestamp">{new Date(ev.timestamp).toLocaleTimeString()}</div>
                <div className="timeline-content">
                  <div className="timeline-header">
                    <strong>{ev.event_type.replace(/_/g, ' ')}</strong>
                    <span className={`badge ${badgeCls}`}>{ev.summary || 'INFO'}</span>
                  </div>
                  <div className="timeline-body">
                    {ev.skill_id && <span className="meta-tag">Skill: {ev.skill_id}</span>}
                    {ev.related_entity_id && <span className="meta-tag">ID: {ev.related_entity_id}</span>}
                  </div>
                  <details className="timeline-raw-details">
                    <summary>Raw JSON</summary>
                    <pre>{JSON.stringify(ev.payload, null, 2)}</pre>
                  </details>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  function renderSessions() {
    return (
      <div className="coach-lab-sessions">
        <h3>Coaching Sessions</h3>
        <table className="aura-table">
          <thead>
            <tr>
              <th>Started At</th>
              <th>Mode</th>
              <th>Status</th>
              <th>Duration (s)</th>
              <th>Interventions</th>
            </tr>
          </thead>
          <tbody>
            {sessions.map(s => {
               const summary = s.session_summary || {};
               return (
                 <tr key={s.session_id}>
                   <td>{new Date(s.started_at).toLocaleString()}</td>
                   <td><span className="badge badge-info">{s.game_mode}</span></td>
                   <td><span className="badge badge-neutral">{s.status}</span></td>
                   <td>{summary.session_duration_seconds ? summary.session_duration_seconds.toFixed(0) : '-'}</td>
                   <td>{summary.interventions_count || '-'}</td>
                 </tr>
               );
            })}
          </tbody>
        </table>
      </div>
    );
  }

  if (loading) return <div className="skeleton-panel">Loading Observatory Data...</div>;
  if (error) return <div className="error-panel">⚠️ {error}</div>;

  return (
    <div className="coach-lab-container">
      <div className="coach-lab-sidebar">
        <h4>Intelligence Observatory</h4>
        <ul>
          {TABS.map(t => (
            <li 
               key={t} 
               className={activeTab === t ? 'active' : ''} 
               onClick={() => setActiveTab(t)}>
              {t}
            </li>
          ))}
        </ul>
      </div>
      <div className="coach-lab-main">
        {activeTab === 'Overview' && renderOverview()}
        {activeTab === 'Global History' && renderGlobalHistory()}
        {activeTab === 'Sessions' && renderSessions()}
        {activeTab === 'Decision Trace' && renderGlobalHistory()}
        {activeTab === 'Demo Scenarios' && (
           <div className="coach-lab-demos">
             <h3>Demo Verification & Sandbox</h3>
             <p>Use the main Play vs AI board to trigger scenarios and observe their full decision trace in this Lab.</p>
           </div>
        )}
      </div>
    </div>
  );
}

function StatCard({ label, value, trend }: { label: string, value: string|number, trend?: string }) {
  return (
    <div className="stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      {trend && <div className="stat-trend">{trend}</div>}
    </div>
  );
}

function EmptyState() {
  return <div className="empty-panel">No historical coaching data found.</div>;
}
