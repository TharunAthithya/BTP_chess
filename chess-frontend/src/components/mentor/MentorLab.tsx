import { useCallback, useEffect, useRef, useState } from 'react';
import './MentorLab.css';

const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
type Metric = { key: string; name: string; value: number | null; unit: string; source: string; meaning: string; formula: string; sample: number | null; kind: string; limitation: string };
type Event = { event_id?: number; timestamp: string; event_type: string; skill_id: string; facts?: Record<string, string | number | boolean> };
type Snapshot = { generated_at: string; instrumented_at: string; from_at: string; window: string; metrics: Metric[];
  caches: { name: string; records: number; expired: number; requests: number; errors: number; hits: number }[];
  skills: { skill_id: string; score: number; confidence: number; evidence_count: number; status: string; last_evidence_at: string | null }[];
  traits: { trait_name: string; value: number; confidence: number; last_updated: string }[];
  events: Event[]; audits: { at: string; action: string; affected: number }[]; warnings: string[]; limitations: string[];
  model_method: { source: string; meaning: string; score: string; weight: string; confidence: string }; actions_enabled: boolean; practice: { completed: number; independent: number; assisted: number; reviewed: number } };
const readable = (text: string) => text.replaceAll('_', ' ').toLowerCase();
const date = (value: string | null) => value ? new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value.replace(' ', 'T')}Z`).toLocaleString() : 'Not recorded';

export function MentorLab() {
  const [tab, setTab] = useState('Overview');
  const [windowKey, setWindow] = useState('7d');
  const [paused, setPaused] = useState(false);
  const [data, setData] = useState<Snapshot | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [trace, setTrace] = useState<Event[] | null>(null);
  const [traceError, setTraceError] = useState('');
  const [traceBusy, setTraceBusy] = useState(false);
  const [action, setAction] = useState('cleanup');
  const [confirmation, setConfirmation] = useState('');
  const [token, setToken] = useState('');
  const [actionBusy, setActionBusy] = useState(false);
  const [exportBusy, setExportBusy] = useState(false);
  const [user] = useState(() => localStorage.getItem('aura_user_id') || 'default_user');
  const [session] = useState(() => new Date().toISOString());
  const controller = useRef<AbortController | null>(null);
  const traceController = useRef<AbortController | null>(null);
  const query = `window=${windowKey}&since=${encodeURIComponent(session)}`;
  const headers = { 'X-User-Id': user };
  const load = useCallback(async () => {
    controller.current?.abort();
    const current = new AbortController(); controller.current = current;
    setBusy(true);
    const timeout = window.setTimeout(() => current.abort(), 15000);
    try {
      const response = await fetch(`${BASE}/api/mentor/snapshot?window=${windowKey}&since=${encodeURIComponent(session)}`, { headers: { 'X-User-Id': user }, signal: current.signal });
      if (!response.ok) throw new Error('Mentor Lab could not load its data. Please retry.');
      const snapshot: Snapshot = await response.json();
      if (controller.current === current) { setData(snapshot); setError(''); }
    } catch (err) {
      if (controller.current === current) setError(err instanceof Error && err.name !== 'AbortError' ? err.message : 'The data request timed out. Please retry.');
    } finally { window.clearTimeout(timeout); if (controller.current === current) setBusy(false); }
  }, [user, windowKey, session]);
  useEffect(() => { setData(null); void load(); return () => { controller.current?.abort(); controller.current = null; }; }, [load]);
  useEffect(() => {
    if (paused) return;
    const tick = () => { if (document.visibilityState === 'visible') void load(); };
    const timer = window.setInterval(tick, 30000);
    document.addEventListener('visibilitychange', tick);
    return () => { window.clearInterval(timer); document.removeEventListener('visibilitychange', tick); };
  }, [paused, load]);
  useEffect(() => () => traceController.current?.abort(), []);

  const inspect = async (id: number) => {
    traceController.current?.abort();
    const current = new AbortController(); traceController.current = current;
    setTrace(null); setTraceError(''); setTraceBusy(true);
    try {
      const response = await fetch(`${BASE}/api/mentor/trace/${id}`, { headers, signal: AbortSignal.any([current.signal, AbortSignal.timeout(15000)]) });
      if (!response.ok) throw new Error('This trace could not be loaded.');
      const events: Event[] = await response.json();
      if (traceController.current === current) setTrace(events);
    } catch { if (!current.signal.aborted) setTraceError('Trace unavailable. Try again.'); }
    finally { if (traceController.current === current) setTraceBusy(false); }
  };
  const download = async (format: string) => {
    setExportBusy(true); setNotice('');
    try {
      const response = await fetch(`${BASE}/api/mentor/export?${query}&format=${format}`, { headers, signal: AbortSignal.timeout(15000) });
      if (!response.ok) throw new Error('Export failed. Please retry.');
      const url = URL.createObjectURL(await response.blob()); const a = document.createElement('a'); a.href = url; a.download = `mentor-${windowKey}.${format}`; a.click(); window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setNotice('Redacted export downloaded. CSV contains metrics; JSON also contains model snapshots and recent events.');
    } catch { setNotice('Export failed. Please retry.'); } finally { setExportBusy(false); }
  };
  const maintain = async () => {
    setActionBusy(true); setNotice('');
    try {
      const response = await fetch(`${BASE}/api/mentor/maintenance`, { method: 'POST', headers: { ...headers, 'Content-Type': 'application/json', 'X-Mentor-Token': token }, body: JSON.stringify({ action, confirmation }), signal: AbortSignal.timeout(15000) });
      if (!response.ok) throw new Error('Maintenance rejected. Check configuration, token and confirmation.');
      const result = await response.json(); setNotice(`Maintenance completed: ${result.affected} cache entries removed. Audit saved.`); setConfirmation(''); setToken(''); await load();
    } catch (err) { setNotice(err instanceof Error ? err.message : 'Maintenance failed.'); } finally { setActionBusy(false); }
  };
  const cards = (keys: string[]) => <div className="mentor-metrics">{data?.metrics.filter(m => keys.includes(m.key)).map(m => <article className="mentor-card" key={m.key}>
    <h3>{m.name}</h3><strong className="mentor-value">{m.value === null ? 'Not measured' : `${m.value.toLocaleString()}${m.unit ? ` ${m.unit}` : ''}`}</strong><span className="mentor-tag">{m.kind}</span>
    <details className="mentor-help"><summary aria-describedby={`mentor-tip-${m.key}`}><span>About this metric</span><span role="tooltip" id={`mentor-tip-${m.key}`} className="mentor-tooltip">{m.meaning}</span></summary><p>{m.meaning}</p><p><b>Calculation:</b> {m.formula}</p><p><b>Source:</b> {m.source}</p>{m.sample !== null && <p>Sample: {m.sample.toLocaleString()}</p>}{m.limitation && <p>{m.limitation}</p>}</details>
  </article>)}</div>;
  return <main className="mentor-page">
    <nav aria-label="Main navigation"><a href="#play" className="mentor-brand">AURA CHESS</a><a href="#play">Play</a><a href="#improve">Improve</a><a href="#mentor" aria-current="page">Mentor Lab</a></nav>
    <header><p className="mentor-eyebrow">Developer insight layer</p><h1>Mentor Lab</h1><p>Understand the system, its coaching decisions, and the evidence behind the player model.</p><small>Current shared player: {user}. Account permissions are not yet implemented.</small></header>
    <div className="mentor-tabs" aria-label="Mentor Lab sections">{['Overview', 'System Health', 'Coach Decisions', 'Player Intelligence'].map(t => <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>{t}</button>)}</div>
    <div className="mentor-toolbar"><label>Time window <select value={windowKey} onChange={e => { setWindow(e.target.value); setTrace(null); }}>{[['session','This visit'],['24h','24 hours'],['7d','7 days'],['30d','30 days'],['all','All stored history']].map(([v,l]) => <option value={v} key={v}>{l}</option>)}</select></label><button onClick={() => setPaused(p => !p)}>{paused ? 'Resume refresh' : 'Pause refresh'}</button><button disabled={busy} onClick={() => void load()}>{busy ? 'Refreshing…' : 'Refresh now'}</button><button disabled={!data || exportBusy} onClick={() => void download('csv')}>Export CSV</button><button disabled={!data || exportBusy} onClick={() => void download('json')}>Export JSON</button></div>
    <p className="mentor-freshness">{paused ? 'Automatic refresh paused.' : 'Refreshes every 30 seconds while visible.'} {data && `Last successful snapshot: ${date(data.generated_at)}.`}</p>
    {error && <p role="alert" className="mentor-alert">{error} {data && 'Showing the last successful snapshot; values may be stale.'}</p>}{notice && <p role="status" className="mentor-alert">{notice}</p>}
    {!data && <section className="mentor-card" aria-live="polite">{busy ? 'Loading recorded evidence…' : 'No snapshot available. Use Refresh now to retry.'}</section>}
    {data && <>
      {tab === 'Overview' && <>{cards(['games','evidence','events','independent'])}<div className="mentor-grid"><section className="mentor-card"><h2>What needs attention</h2>{data.warnings.length ? data.warnings.map(w => <p key={w}>{w}</p>) : <p>No errors recorded by the instrumented services in this window. This is not a health check of every service.</p>}<button onClick={() => setTab('System Health')}>Open System Health →</button></section><section className="mentor-card"><h2>Understand every number</h2><p>Open “About this metric” for its meaning, calculation, source and limitations. Hover or focus for a short explanation.</p><p>Measured values come from recorded activity. Model estimates are explicitly marked. Missing measurements stay empty.</p><p>Instrumentation began {date(data.instrumented_at)}.</p></section></div></>}
      {tab === 'System Health' && <>{cards(['engine_cache','general_cache','personalized_cache','engine_latency','engine_cache_latency','general_cache_latency','personalized_cache_latency'])}<section className="mentor-card"><h2>Cache inventory</h2><p>Current contents across the shared application; inventory is not filtered by time.</p><div className="mentor-table"><table><thead><tr><th>Cache</th><th>Stored</th><th>Expired</th><th>Recorded requests</th><th>Errors</th></tr></thead><tbody>{data.caches.map(c => <tr key={c.name}><th>{c.name}</th><td>{c.records}</td><td>{c.expired}</td><td>{c.requests}</td><td>{c.errors}</td></tr>)}</tbody></table></div></section><section className="mentor-card"><h2>Protected system actions</h2><p>Scope: the three shared caches only. Saved games and player models are not included.</p>{!data.actions_enabled ? <p>Maintenance is disabled. The server requires an explicit maintenance switch and a private administrator token.</p> : <form onSubmit={e => { e.preventDefault(); void maintain(); }}><label>Action<select value={action} onChange={e => { setAction(e.target.value); setConfirmation(''); }}><option value="cleanup">Remove expired cache entries</option><option value="clear">Clear all cache entries</option></select></label><label>Administrator token<input type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} required /></label><label>Type {action === 'clear' ? 'CLEAR ALL CACHES' : 'REMOVE EXPIRED CACHES'}<input value={confirmation} onChange={e => setConfirmation(e.target.value)} required /></label><button disabled={actionBusy || confirmation !== (action === 'clear' ? 'CLEAR ALL CACHES' : 'REMOVE EXPIRED CACHES')}>{actionBusy ? 'Applying…' : 'Confirm maintenance'}</button></form>}<details><summary>Recent maintenance audit</summary>{data.audits.length ? data.audits.map((a,i) => <p key={i}>{date(a.at)} · {a.action} · {a.affected} entries</p>) : <p>No audited maintenance has been recorded.</p>}</details></section></>}
      {tab === 'Coach Decisions' && <>{cards(['events','independent'])}<section className="mentor-card"><h2>Practice evidence</h2><p>{data.practice.completed} completed exercises: {data.practice.independent} independent, {data.practice.assisted} assisted, {data.practice.reviewed} after seeing a solution.</p><p>This measures saved completions, not a success rate across all attempts. Older outcomes without dates are included only in all time.</p></section><div className="mentor-grid"><section className="mentor-card"><h2>Recent coaching activity</h2><p>Latest 50 events in the selected window. Open an event to follow its related entity or session.</p>{data.events.length ? data.events.map(e => <button className="mentor-event" key={e.event_id} onClick={() => void inspect(e.event_id!)}><b>{readable(e.event_type)}</b><span>{date(e.timestamp)}{e.skill_id && ` · ${readable(e.skill_id)}`}</span></button>) : <p>No coaching events recorded in this period.</p>}</section><section className="mentor-card" aria-live="polite"><h2>Decision trace</h2>{traceBusy ? <p>Loading trace…</p> : traceError ? <p role="alert">{traceError}</p> : trace ? <><p>Chronological related events, up to 200. Raw player text is redacted.</p><ol>{trace.map((e,i) => <li key={i}><b>{readable(e.event_type)}</b><p>{date(e.timestamp)} · {readable(e.skill_id)}</p>{e.facts && Object.entries(e.facts).map(([key,value]) => <p key={key}>{readable(key)}: {typeof value === 'boolean' ? (value ? 'Yes' : 'No') : String(value)}</p>)}</li>)}</ol></> : <p>Select an event to inspect its recorded sequence.</p>}</section></div></>}
      {tab === 'Player Intelligence' && <>{cards(['games','evidence'])}<section className="mentor-card"><h2>Current skill model</h2><details><summary>How the skill model calculates these estimates</summary>{Object.entries(data.model_method).map(([key, value]) => <p key={key}><b>{readable(key)}:</b> {value}</p>)}</details><p>These are current heuristic estimates, not percentages of mastery. Evidence count is the model’s stored count; the time filter applies to observations above.</p>{data.skills.length ? <div className="mentor-table"><table><thead><tr><th>Skill</th><th>Score / 100</th><th>Confidence / 1</th><th>Model evidence count</th><th>Last evidence</th></tr></thead><tbody>{data.skills.map(s => <tr key={s.skill_id}><th>{readable(s.skill_id)}</th><td>{s.evidence_count ? s.score.toFixed(1) : 'Prior only'}</td><td>{s.confidence.toFixed(2)}</td><td>{s.evidence_count}</td><td>{date(s.last_evidence_at)}</td></tr>)}</tbody></table></div> : <p>No skill model saved yet. Complete and analyze a game to build evidence.</p>}</section><section className="mentor-card"><h2>Player DNA <span className="mentor-tag">Experimental</span></h2><p>The existing model does not reliably distinguish seeded priors from observations. Values below are stored hypotheses, not verified traits or a personality label.</p>{data.traits.length ? data.traits.map(t => <details key={t.trait_name}><summary>{readable(t.trait_name)}</summary><p>Stored estimate: {t.value.toFixed(1)} / 100 · Heuristic confidence: {t.confidence.toFixed(1)} / 100</p><p>Updated {date(t.last_updated)}. Source: player_dna_traits. Provenance incomplete; no trend is claimed.</p></details>) : <p>No DNA estimates saved. This page does not create default traits just to fill the panel.</p>}</section></>}
      <details className="mentor-card"><summary>Data coverage, privacy and limitations</summary>{data.limitations.map(l => <p key={l}>{l}</p>)}</details>
    </>}
  </main>;
}
