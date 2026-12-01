import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { LabError, labRequest, labToken } from '../../services/lab-api';
import { LearnNav } from '../learn/LearnNav';
import { MiniBoard } from '../learn/MiniBoard';
import '../learn/LearnHome.css';
import './DevLab.css';

type Tab = 'decisions' | 'engine' | 'cache' | 'model' | 'health' | 'tools';
type Row = Record<string, unknown>;
const TABS: [Tab, string][] = [['decisions', 'Decision explorer'], ['engine', 'Engine'], ['cache', 'Caches'], ['model', 'Model'], ['health', 'System health'], ['tools', 'Testing tools']];

function show(v: unknown): string {
  if (v === null || v === undefined) return '—';
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(2);
  if (typeof v === 'boolean') return v ? 'yes' : 'no';
  if (typeof v === 'string') return v;
  return JSON.stringify(v);
}
function stamp(v: unknown): string {
  if (typeof v === 'number') return new Date(v * 1000).toLocaleString();
  if (typeof v === 'string' && /^\d{4}-\d\d-\d\d/.test(v)) return new Date(v.includes('T') || v.includes('Z') ? v : v.replace(' ', 'T') + 'Z').toLocaleString();
  return show(v);
}

function Table({ rows, columns, onPick, empty = 'Nothing recorded.' }: { rows: Row[]; columns?: string[]; onPick?: (r: Row) => void; empty?: string }) {
  if (!rows.length) return <p className="dl-empty">{empty}</p>;
  const cols = columns ?? Array.from(new Set(rows.flatMap(r => Object.keys(r)))).slice(0, 9);
  return <div className="dl-table-wrap"><table className="dl-table">
    <thead><tr>{cols.map(c => <th key={c}>{c.replaceAll('_', ' ')}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className={onPick ? 'is-clickable' : ''} onClick={onPick ? () => onPick(r) : undefined}
      tabIndex={onPick ? 0 : undefined} onKeyDown={onPick ? e => { if (e.key === 'Enter') onPick(r); } : undefined}>
      {cols.map(c => <td key={c} title={show(r[c])}>{/(^at$|_at$|^last|created|completed|played)/.test(c) ? stamp(r[c]) : show(r[c])}</td>)}
    </tr>)}</tbody>
  </table></div>;
}

function KeyValues({ data }: { data: Row }) {
  return <dl className="dl-kv">{Object.entries(data).map(([k, v]) => <div key={k}><dt>{k.replaceAll('_', ' ')}</dt><dd>{typeof v === 'object' && v !== null ? <pre>{JSON.stringify(v, null, 2)}</pre> : show(v)}</dd></div>)}</dl>;
}

type LiveState = { loading: boolean; updatedAt: number | null; error: string; every?: number };

/** Small, quiet freshness marker: a dot while fetching, then how long ago the data was read. */
function Live({ live }: { live?: LiveState }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const t = window.setInterval(() => setNow(Date.now()), 1000); return () => window.clearInterval(t); }, []);
  if (!live) return null;
  const ago = live.updatedAt ? Math.max(0, Math.round((now - live.updatedAt) / 1000)) : null;
  return <span className={`dl-live${live.loading ? ' is-loading' : ''}${live.error ? ' is-error' : ''}`} role="status" aria-live="polite"
    title={live.every ? `Refreshes every ${live.every / 1000}s while this tab is open` : undefined}>
    <i aria-hidden="true" />{live.error ? 'refresh failed' : live.loading && ago === null ? 'loading' : live.loading ? 'updating' : ago === null ? '' : ago < 2 ? 'just now' : `${ago}s ago`}
  </span>;
}

function Panel({ title, children, note, live }: { title: string; children: ReactNode; note?: string; live?: LiveState }) {
  return <section className="dl-panel"><div className="dl-panel-head"><h3>{title}</h3><Live live={live} /></div>{note && <p className="dl-note">{note}</p>}{children}</section>;
}

/** Fetches a lab view and keeps it current: background refresh on an interval (paused while the tab is hidden),
 *  without clearing what is on screen. Changing the path loads the new resource from scratch. */
function useLab<T>(path: string | null, every = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => { setData(null); setUpdatedAt(null); setError(''); }, [path]);
  useEffect(() => {
    if (!path) return;
    let live = true;
    setLoading(true);
    labRequest<T>(path)
      .then(d => { if (live) { setData(d); setError(''); setUpdatedAt(Date.now()); } })
      .catch(e => { if (live) setError(e.message); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [path, tick]);
  useEffect(() => {
    if (!path || !every) return;
    const timer = window.setInterval(() => { if (document.visibilityState === 'visible') setTick(t => t + 1); }, every);
    return () => window.clearInterval(timer);
  }, [path, every]);
  const live: LiveState = { loading, updatedAt, error: data ? error : '', every };
  return { data, error: data ? '' : error, live, refresh: () => setTick(t => t + 1) };
}

function Loading({ error }: { error: string }) {
  return error ? <div className="lx-alert" role="alert">{error}</div> : <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />Loading recorded data…</div>;
}

// ── Decision explorer ─────────────────────────────────────────────────────────────────────────

type Roots = { games: Row[]; exercises: Row[]; tutor: Row[] };
function Decisions({ player }: { player: string }) {
  const roots = useLab<Roots>(player ? `/decisions?player=${encodeURIComponent(player)}` : null, 15000);
  const [pick, setPick] = useState<{ type: string; id: unknown } | null>(null);
  useEffect(() => setPick(null), [player]);
  const trace = useLab<Row>(pick ? `/trace/${pick.type}/${encodeURIComponent(String(pick.id))}?player=${encodeURIComponent(player)}` : null, 15000);
  if (!roots.data) return <Loading error={roots.error} />;
  const r = roots.data;
  return <div className="dl-split">
    <aside className="dl-roots">
      <div className="dl-roots-head"><span>Recorded for {player}</span><Live live={roots.live} /></div>
      {([['games', 'Analysed games', 'game'], ['exercises', 'Practice boards', 'exercise'], ['tutor', 'Coach answers', 'tutor']] as const).map(([k, label, type]) =>
        <div key={k}><h4>{label} ({r[k].length})</h4>
          {r[k].length ? <ul>{r[k].map(item => <li key={`${type}${String(item.id)}`}>
            <button className={pick?.type === type && pick.id === item.id ? 'is-on' : ''} onClick={() => setPick({ type, id: item.id })}>
              <span>{show(item.label)}</span><small>{stamp(item.at)}{item.traced === false ? ' · stored result only' : ''}</small>
            </button></li>)}</ul> : <p className="dl-empty">None recorded.</p>}
        </div>)}
    </aside>
    <div className="dl-trace">
      {!pick ? <p className="dl-empty">Choose a game, practice board or coach answer to follow one real decision step by step.</p>
        : !trace.data ? <Loading error={trace.error} /> : <><div className="dl-roots-head"><span>Trace</span><Live live={trace.live} /></div><TraceView trace={trace.data} /></>}
    </div>
  </div>;
}

function TraceView({ trace }: { trace: Row }) {
  if (trace.kind === 'game') {
    const steps = trace.steps as { step: string; source: string; summary: string; items: Row[] }[];
    return <ol className="dl-steps">{steps.map((s, i) => <li key={s.step}>
      <span className="dl-step-no">{i + 1}</span>
      <div><h4>{s.step}</h4><p className="dl-source">source: {s.source}</p><p>{s.summary}</p>
        {s.items.length > 0 && <details open={i < 2}><summary>{s.items.length} record(s)</summary><Table rows={s.items} /></details>}</div>
    </li>)}</ol>;
  }
  if (trace.kind === 'tutor') {
    const d = trace.decision as Row;
    return <div className="dl-stack">
      <Panel title="How Aura answered" note="Recorded at the moment of the answer: understanding, facts used, safety checks and the reply."><KeyValues data={d.data as Row} /></Panel>
      {trace.board ? <Panel title="Board it was asked about"><KeyValues data={trace.board as Row} /></Panel> : null}
    </div>;
  }
  const steps = (trace.steps as Row[]) ?? [];
  const selected = steps.find(s => s.step === 'exercise_selected')?.data as Row | undefined;
  return <div className="dl-stack">
    {trace.note ? <p className="dl-note">{show(trace.note)}</p> : null}
    {selected?.fen ? <div className="dl-board"><MiniBoard fen={String(selected.fen)} label="Selected practice position" caption={{ title: 'SELECTED POSITION', text: show(selected.why) }} /></div> : null}
    <ol className="dl-steps">{steps.map((s, i) => <li key={String(s.id)}><span className="dl-step-no">{i + 1}</span>
      <div><h4>{show(s.step).replaceAll('_', ' ')}</h4><p className="dl-source">{stamp(s.at)} · lab_decisions #{show(s.id)}</p><KeyValues data={s.data as Row} /></div></li>)}</ol>
    {trace.stored_result ? <Panel title="Stored result" note="From the saved session (improve_sessions)."><KeyValues data={trace.stored_result as Row} /></Panel> : null}
    <Panel title="Engine requests during this board" note="Recorded Stockfish calls from training code between selection and the last step.">
      <Table rows={(trace.engine_requests_in_window as Row[]) ?? []} empty="No engine requests were recorded in that window." /></Panel>
    <Panel title="Evidence written"><Table rows={(trace.evidence_written as Row[]) ?? []} empty="No practice evidence row was written for this board." /></Panel>
  </div>;
}

// ── Engine, caches, model, health, tools ──────────────────────────────────────────────────────

function Engine() {
  const [outcome, setOutcome] = useState('');
  const list = useLab<{ requests: Row[]; callers: Row[] }>(`/engine?limit=150${outcome ? `&outcome=${outcome}` : ''}`, 5000);
  const [pick, setPick] = useState<number | null>(null);
  const detail = useLab<Row>(pick ? `/engine/${pick}` : null);
  if (!list.data) return <Loading error={list.error} />;
  return <div className="dl-stack">
    <Panel title="Callers" live={list.live} note="Every real Stockfish call (analyse and play), grouped by the code that made it (last 30 days)."><Table rows={list.data.callers} /></Panel>
    <div className="dl-split">
      <Panel title="Recent requests" live={list.live}>
        <div className="lx-segment dl-filter">{[['', 'All'], ['success', 'Succeeded'], ['error', 'Failed']].map(([v, l]) =>
          <button key={l} className={outcome === v ? 'is-on' : ''} onClick={() => setOutcome(v)}>{l}</button>)}</div>
        <Table rows={list.data.requests} columns={['id', 'at', 'kind', 'caller', 'depth', 'time_limit', 'multipv', 'duration_ms', 'outcome']} onPick={r => setPick(Number(r.id))} empty="No engine requests recorded yet." />
      </Panel>
      <Panel title={pick ? `Request #${pick}` : 'Request detail'}>
        {!pick ? <p className="dl-empty">Select a request.</p> : !detail.data ? <Loading error={detail.error} /> : <div className="dl-stack">
          <div className="dl-board"><MiniBoard fen={String(detail.data.fen)} label="Analysed position" /></div>
          <KeyValues data={Object.fromEntries(Object.entries(detail.data).filter(([k]) => !['candidates', 'fen'].includes(k)))} />
          <Table rows={(detail.data.candidates as Row[]) ?? []} empty="No candidate moves (the request failed)." />
        </div>}
      </Panel>
    </div>
  </div>;
}

function Caches() {
  const c = useLab<{ caches: (Row & { recent_entries: Row[] })[]; note: string }>('/cache', 10000);
  if (!c.data) return <Loading error={c.error} />;
  return <div className="dl-stack"><p className="dl-note">{c.data.note}</p>
    {c.data.caches.map(cache => <Panel key={String(cache.name)} title={String(cache.name).replaceAll('_', ' ')} live={c.live}>
      <div className="dl-metrics">{(['records', 'expired', 'lookups', 'hits', 'misses', 'errors', 'hit_rate', 'lookup_ms_p50', 'lookup_ms_p95', 'stored_hit_counter'] as const).map(k =>
        <div key={k}><strong>{show(cache[k])}{k === 'hit_rate' && cache[k] !== null ? '%' : ''}</strong><span>{k.replaceAll('_', ' ')}</span></div>)}</div>
      <details><summary>Most recently used entries</summary><Table rows={cache.recent_entries} /></details>
    </Panel>)}</div>;
}

function Model({ player }: { player: string }) {
  const m = useLab<Row>(player ? `/model?player=${encodeURIComponent(player)}` : null, 30000);
  if (!m.data) return <Loading error={m.error} />;
  const d = m.data;
  return <div className="dl-stack">
    <Panel title="How scores are calculated" live={m.live}><KeyValues data={d.methods as Row} /></Panel>
    <Panel title="Skill states (player_skills)" note="Heuristic moving estimates; rows with 0 observations are still at the prior."><Table rows={d.skills as Row[]} empty="No skill state rows for this player." /></Panel>
    <Panel title="Source observations (skill_evidence)" note="computed_weight is calculated now with skills/state.calculate_evidence_weight."><Table rows={d.observations as Row[]} empty="No coached-play observations for this player." /></Panel>
    <Panel title="Practice readiness (skill_mastery)"><Table rows={d.practice_mastery as Row[]} empty="No practice observations." /></Panel>
    <Panel title="Player DNA (experimental)" note="Not shown to players. Rows cannot separate seeded priors from observations."><Table rows={d.dna_traits as Row[]} empty="No DNA traits for this player." /></Panel>
    <Panel title="Known limitations"><ul className="dl-list">{(d.limitations as string[]).map(l => <li key={l}>{l}</li>)}</ul></Panel>
  </div>;
}

function Health() {
  const h = useLab<Row>('/health', 5000);
  if (!h.data) return <Loading error={h.error} />;
  const d = h.data;
  return <div className="dl-stack">
    <Panel title="Measured operations" live={h.live} note={`Instrumented since ${stamp(d.instrumented_since)}. Latency percentiles from recorded calls.`}><Table rows={d.operations as Row[]} /></Panel>
    <Panel title="Engine requests"><KeyValues data={(d.engine_requests as Row) ?? { requests: 0 }} /></Panel>
    <div className="dl-split">
      <Panel title="Data coverage" live={h.live}><KeyValues data={d.coverage as Row} /></Panel>
      <Panel title="Last successful activity"><dl className="dl-kv">{Object.entries(d.last_activity as Row).map(([k, v]) => <div key={k}><dt>{k.replaceAll('_', ' ')}</dt><dd>{stamp(v)}</dd></div>)}</dl></Panel>
    </div>
    <ul className="dl-list">{(d.notes as string[]).map(n => <li key={n}>{n}</li>)}</ul>
  </div>;
}

function Tools({ player, onSignOut }: { player: string; onSignOut: () => void }) {
  const audit = useLab<Row[]>('/audit', 15000);
  const [action, setAction] = useState<'cleanup' | 'clear'>('cleanup');
  const [confirm, setConfirm] = useState('');
  const [result, setResult] = useState('');
  const phrase = action === 'clear' ? 'CLEAR ALL CACHES' : 'REMOVE EXPIRED CACHES';
  async function run() {
    try {
      const r = await labRequest<{ affected: number }>('/cache/maintenance', { body: { action, confirmation: confirm } });
      setResult(`${r.affected} cache entries removed. The action was recorded in the audit log.`); setConfirm(''); audit.refresh();
    } catch (e) { setResult(e instanceof Error ? e.message : 'Failed.'); }
  }
  async function exportData() {
    const data = await labRequest<Row>(`/export?player=${encodeURIComponent(player)}`);
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = `aura-lab-${String(data.player)}.json`; a.click(); URL.revokeObjectURL(url);
  }
  return <div className="dl-stack">
    <Panel title="Redacted export" note="The player id is replaced with a pseudonym; questions and answers written by the player or the coach are removed.">
      <button className="lx-btn lx-btn-light" disabled={!player} onClick={() => void exportData()}>Download export for {player || '…'}</button>
    </Panel>
    <Panel title="Cache cleanup" note="Removes cache entries. Requires the exact phrase and is written to the audit log.">
      <div className="lx-segment dl-filter">{(['cleanup', 'clear'] as const).map(a => <button key={a} className={action === a ? 'is-on' : ''} onClick={() => { setAction(a); setConfirm(''); }}>{a === 'cleanup' ? 'Remove expired entries' : 'Clear all caches'}</button>)}</div>
      <label className="dl-field">Type <code>{phrase}</code> to confirm<input value={confirm} onChange={e => setConfirm(e.target.value)} /></label>
      <button className="lx-btn lx-btn-amber" disabled={confirm !== phrase} onClick={() => void run()}>Run</button>
      {result && <p className="dl-note" role="status">{result}</p>}
    </Panel>
    <Panel title="Audit log" live={audit.live}>{audit.data ? <Table rows={audit.data} empty="No maintenance actions yet." /> : <Loading error={audit.error} />}</Panel>
    <button className="lx-btn lx-btn-ghost" onClick={onSignOut}>Lock the lab on this device</button>
  </div>;
}

// ── Page ──────────────────────────────────────────────────────────────────────────────────────

export function DevLab() {
  const user = localStorage.getItem('aura_user_id') || 'default_user';
  const [state, setState] = useState<'checking' | 'disabled' | 'locked' | 'open'>('checking');
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [tab, setTab] = useState<Tab>('decisions');
  const [players, setPlayers] = useState<Row[]>([]);
  const [player, setPlayer] = useState(user);

  const verify = useCallback(async (candidate: string) => {
    try {
      await labRequest('/session', { token: candidate });
      labToken.set(candidate); setState('open'); setError('');
      setPlayers(await labRequest<Row[]>('/players'));
    } catch (e) {
      labToken.clear();
      if (e instanceof LabError && e.status === 503) setState('disabled');
      else { setState('locked'); if (candidate) setError(e instanceof Error ? e.message : 'Access denied.'); }
    }
  }, []);

  useEffect(() => {
    labRequest<{ enabled: boolean }>('/status').then(s => {
      if (!s.enabled) setState('disabled');
      else void verify(labToken.get());
    }).catch(() => { setState('locked'); setError('The backend could not be reached.'); });
  }, [verify]);

  return <div className="lx-page dl-page">
    <LearnNav user={user} busy={false} active="lab" onSwitchUser={next => { localStorage.setItem('aura_user_id', next); window.location.reload(); }} />
    <main className="lx-main dl-main">
      <section className="lx-hero"><div className="lx-hero-copy">
        <span className="lx-eyebrow">DEVELOPER LAB · TESTING PHASE · ADMIN ONLY</span>
        <h1 className="lx-display lx-display-xl">Why did Aura say that?</h1>
        <p>Follow one real decision from the board to the evidence it changed. Every value here is a stored record or a recorded measurement.</p>
      </div></section>

      {state === 'checking' && <Loading error="" />}
      {state === 'disabled' && <div className="lx-alert" role="alert">The Developer Lab is turned off on this server. Add AURA_ADMIN_TOKEN (32+ characters) to backend/.env and restart the backend.</div>}
      {state === 'locked' && <form className="dl-gate" onSubmit={e => { e.preventDefault(); void verify(token.trim()); }}>
        <label htmlFor="dl-token">Administrator token</label>
        <input id="dl-token" type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} />
        <button className="lx-btn lx-btn-white" disabled={!token.trim()}>Unlock</button>
        {error && <p className="dl-error" role="alert">{error}</p>}
        <small>The token is checked by the backend on every request and kept only for this browser tab.</small>
      </form>}

      {state === 'open' && <>
        <div className="dl-bar">
          <div role="tablist" aria-label="Lab views" className="dl-tabs">{TABS.map(([k, label]) =>
            <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'is-on' : ''} onClick={() => setTab(k)}>{label}</button>)}</div>
          {['decisions', 'model', 'tools'].includes(tab) && <label className="dl-player">Player
            <select value={player} onChange={e => setPlayer(e.target.value)}>
              {!players.some(p => p.id === player) && <option value={player}>{player}</option>}
              {players.map(p => <option key={String(p.id)} value={String(p.id)}>{String(p.id)} · {show(p.games ?? 0)} games · {show(p.traced_decisions ?? 0)} traced</option>)}
            </select></label>}
        </div>
        <div role="tabpanel">
          {tab === 'decisions' && <Decisions player={player} />}
          {tab === 'engine' && <Engine />}
          {tab === 'cache' && <Caches />}
          {tab === 'model' && <Model player={player} />}
          {tab === 'health' && <Health />}
          {tab === 'tools' && <Tools player={player} onSignOut={() => { labToken.clear(); setState('locked'); setToken(''); }} />}
        </div>
      </>}
    </main>
  </div>;
}
