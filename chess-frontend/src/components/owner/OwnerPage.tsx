import { useEffect, useState, type ReactNode } from 'react';
import { API_BASE } from '../../services/api-config';
import { getToken } from '../../auth';
import { LearnNav } from '../learn/LearnNav';
import { MiniBoard } from '../learn/MiniBoard';
import '../learn/LearnHome.css';
import '../lab/DevLab.css';
import './OwnerPage.css';

type Row = Record<string, unknown>;
type Account = { id: string; username: string; games: number; practice_sessions: number };
type Overview = { accounts: Account[]; note: string };
type Combined = { totals: Row; skills: Row[]; note: string };
type Tab = 'decisions' | 'engine' | 'cache' | 'model' | 'health' | 'tools';
const tabs: [Tab, string][] = [['decisions', 'Decision explorer'], ['engine', 'Engine'], ['cache', 'Caches'], ['model', 'Model'], ['health', 'System health'], ['tools', 'Testing tools']];
const KEY = 'aura:owner-code';

async function request<T>(path: string, code: string): Promise<T> {
  const response = await fetch(`${API_BASE}/api/owner${path}`, { headers: { Authorization: `Bearer ${getToken() || ''}`, 'X-Owner-Code': code }, signal: AbortSignal.timeout(30000) });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status}).`);
  }
  return response.json();
}
function useOwner<T>(path: string | null, code: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!path || !code) { setData(null); return; }
    let active = true;
    setData(null); setError('');
    request<T>(path, code).then(value => { if (active) setData(value); }).catch(e => { if (active) setError(e instanceof Error ? e.message : 'Request failed.'); });
    return () => { active = false; };
  }, [path, code]);
  return { data, error };
}
function show(value: unknown): string {
  if (value == null) return '—';
  if (typeof value === 'number') return Number.isInteger(value) ? String(value) : value.toFixed(2);
  return typeof value === 'string' ? value : JSON.stringify(value);
}
function time(value: unknown) {
  if (typeof value === 'number') return new Date(value * 1000).toLocaleString();
  if (typeof value === 'string' && /^\d{4}-\d\d-\d\d/.test(value)) return new Date(value.includes('T') || value.includes('Z') ? value : value.replace(' ', 'T') + 'Z').toLocaleString();
  return show(value);
}
function Load({ error }: { error: string }) { return <p role="status" className={error ? 'owner-error' : 'dl-empty'}>{error || 'Loading recorded activity…'}</p>; }
function Panel({ title, note, children }: { title: string; note?: string; children: ReactNode }) { return <section className="dl-panel"><h3>{title}</h3>{note && <p className="dl-note">{note}</p>}{children}</section>; }
function Table({ rows, columns, pick }: { rows: Row[]; columns?: string[]; pick?: (row: Row) => void }) {
  if (!rows.length) return <p className="dl-empty">Nothing recorded.</p>;
  const cols = columns ?? Array.from(new Set(rows.flatMap(row => Object.keys(row)))).slice(0, 12);
  return <div className="dl-table-wrap"><table className="dl-table"><thead><tr>{cols.map(col => <th key={col}>{col.replaceAll('_', ' ')}</th>)}</tr></thead><tbody>
    {rows.map((row, index) => <tr key={index} className={pick ? 'is-clickable' : ''} tabIndex={pick ? 0 : undefined} onClick={pick ? () => pick(row) : undefined} onKeyDown={pick ? e => { if (e.key === 'Enter') pick(row); } : undefined}>
      {cols.map(col => <td key={col} title={show(row[col])}>{/(^at$|_at$|^last|created|played)/.test(col) ? time(row[col]) : show(row[col])}</td>)}</tr>)}</tbody></table></div>;
}
function Values({ data }: { data: Row }) { return <dl className="dl-kv">{Object.entries(data).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{/(^at$|_at$|^last|created|played)/.test(key) ? time(value) : show(value)}</dd></div>)}</dl>; }
function Metrics({ data }: { data: Row }) { return <div className="dl-metrics">{Object.entries(data).map(([key, value]) => <div key={key}><strong>{show(value)}</strong><span>{key.replaceAll('_', ' ')}</span></div>)}</div>; }

function Decisions({ player, code, combined }: { player: string; code: string; combined: Combined | null }) {
  const roots = useOwner<{ games: Row[]; exercises: Row[] }>(player ? `/players/${encodeURIComponent(player)}/decisions` : null, code);
  const [picked, setPicked] = useState<{ kind: string; id: string } | null>(null);
  useEffect(() => setPicked(null), [player]);
  const trace = useOwner<Row>(player && picked ? `/players/${encodeURIComponent(player)}/trace/${picked.kind}/${encodeURIComponent(picked.id)}` : null, code);
  if (!player) return combined ? <div className="dl-stack"><Panel title="Combined recorded activity" note={combined.note}><Metrics data={combined.totals} /></Panel><p className="dl-note">Choose a username to follow an individual game or practice decision. Traces cannot be combined.</p></div> : <Load error="" />;
  if (!roots.data) return <Load error={roots.error} />;
  return <div className="dl-split"><aside className="dl-roots">{([['games', 'Analysed games', 'game'], ['exercises', 'Practice boards', 'exercise']] as const).map(([key, label, kind]) => <div key={key}><h4>{label} ({roots.data![key].length})</h4><ul>
    {roots.data![key].map(item => <li key={`${kind}-${item.id}`}><button className={picked?.kind === kind && picked.id === String(item.id) ? 'is-on' : ''} onClick={() => setPicked({ kind, id: String(item.id) })}><span>{show(item.label)}</span><small>{time(item.at)}</small></button></li>)}</ul></div>)}<p className="dl-note">Coach chat history is excluded.</p></aside>
    <div className="dl-stack">{!picked ? <p className="dl-empty">Select a game or practice board.</p> : !trace.data ? <Load error={trace.error} /> : <>
      <Panel title={`${picked.kind} ${picked.id}`}><Values data={Object.fromEntries(Object.entries(trace.data).filter(([key]) => !['steps', 'stored_result', 'engine_requests_in_window', 'evidence_written'].includes(key)))} /></Panel>
      {((trace.data.steps as Row[]) || []).map((step, index) => <Panel key={index} title={show(step.step).replaceAll('_', ' ')} note={show(step.summary ?? step.at)}>
        {step.items ? <Table rows={step.items as Row[]} /> : <Values data={(step.data as Row) || {}} />}</Panel>)}
      {trace.data.stored_result && <Panel title="Stored result"><Values data={trace.data.stored_result as Row} /></Panel>}
      {trace.data.engine_requests_in_window && <Panel title="Engine requests during this board"><Table rows={trace.data.engine_requests_in_window as Row[]} /></Panel>}
      {trace.data.evidence_written && <Panel title="Evidence written"><Table rows={trace.data.evidence_written as Row[]} /></Panel>}</>}</div></div>;
}
function ScopeNotice({ category }: { category: string }) {
  return <Panel title={`${category} · sitewide only`} note="These records have no reliable player ID, so they cannot be attributed to the selected account.">
    <p className="dl-empty">Choose All users to inspect the sitewide measurements. This player’s recorded games, practice and model remain available in their own tabs.</p></Panel>;
}
function Engine({ code, player }: { code: string; player: string }) {
  const list = useOwner<{ callers: Row[]; requests: Row[] }>(player ? `/players/${encodeURIComponent(player)}/engine` : '/engine', code);
  const [filter, setFilter] = useState('');
  const [picked, setPicked] = useState<number | null>(null);
  useEffect(() => setPicked(null), [player]);
  const detail = useOwner<Row>(picked ? player ? `/players/${encodeURIComponent(player)}/engine/${picked}` : `/engine/${picked}` : null, code);
  if (!list.data) return <Load error={list.error} />;
  return <div className="dl-stack"><p className="dl-note">{player ? 'Only Stockfish calls attributed to this account after engine attribution was enabled. Your earlier games cannot be assigned retrospectively. Play or analyse a new game to create records here.' : 'Sitewide Stockfish calls, including older calls without player attribution.'}</p>
    <Panel title="Callers" note="Real Stockfish calls grouped by code path."><Table rows={list.data.callers} /></Panel><div className="dl-split">
      <Panel title="Recent requests"><div className="dl-tabs owner-filter">{[['', 'All'], ['success', 'Succeeded'], ['error', 'Failed']].map(([value, label]) => <button key={label} className={filter === value ? 'is-on' : ''} onClick={() => setFilter(value)}>{label}</button>)}</div>
        <Table rows={list.data.requests.filter(row => !filter || row.outcome === filter)} columns={['id', 'at', 'kind', 'caller', 'depth', 'time_limit', 'multipv', 'duration_ms', 'outcome']} pick={row => setPicked(Number(row.id))} /></Panel>
      <Panel title={picked ? `Request #${picked}` : 'Request detail'}>{!picked ? <p className="dl-empty">Select a request.</p> : !detail.data ? <Load error={detail.error} /> : <div className="dl-stack">
        {Boolean(detail.data.fen) && <div className="dl-board"><MiniBoard fen={String(detail.data.fen)} label="Analysed position" /></div>}
        <Values data={Object.fromEntries(Object.entries(detail.data).filter(([key]) => !['fen', 'candidates'].includes(key)))} /><Table rows={(detail.data.candidates as Row[]) || []} /></div>}</Panel></div></div>;
}
function Caches({ code, player }: { code: string; player: string }) {
  const result = useOwner<{ caches: Row[]; note: string; attribution_since?: string }>(player ? `/players/${encodeURIComponent(player)}/caches` : '/caches', code);
  if (!result.data) return <Load error={result.error} />;
  if (player) return <div className="dl-stack"><p className="dl-note">{result.data.note} Attribution began: {time(result.data.attribution_since)}. Earlier lookups cannot be assigned to this player. Opening this dashboard does not create cache lookups; playing or analysing a new game can.</p>
    {result.data.caches.map(cache => <Panel key={String(cache.name)} title={`${String(cache.name).replaceAll('_', ' ')} · this player`}>
      <Metrics data={Object.fromEntries(Object.entries(cache).filter(([key]) => !['name', 'last_lookup'].includes(key)))} />
      <p className="dl-note">{cache.name === 'personalized_cache' ? 'This cache is intentionally bypassed by live coaching, so zero lookups are expected. ' : ''}Last attributed lookup: {time(cache.last_lookup)}</p></Panel>)}</div>;
  return <div className="dl-stack"><p className="dl-note">Sitewide cache data, including records from older or unregistered profiles. {result.data.note}</p>{result.data.caches.map(cache => <Panel key={String(cache.name)} title={`${String(cache.name).replaceAll('_', ' ')} · shared store`}>
    <Metrics data={Object.fromEntries(Object.entries(cache).filter(([key]) => !['name', 'recent_entries', 'last_lookup'].includes(key)))} /><p className="dl-note">Last lookup: {time(cache.last_lookup)}</p>
    <details><summary>Most recently used entries</summary><Table rows={(cache.recent_entries as Row[]) || []} /></details></Panel>)}</div>;
}
function Model({ player, code, combined }: { player: string; code: string; combined: Combined | null }) {
  const result = useOwner<Row>(player ? `/players/${encodeURIComponent(player)}/model` : null, code);
  if (!player) return combined ? <div className="dl-stack"><Panel title="Combined skill states" note={combined.note}><Table rows={combined.skills} /></Panel><p className="dl-note">Practice readiness and DNA are per-player estimates. Choose a username to inspect them.</p></div> : <Load error="" />;
  if (!result.data) return <Load error={result.error} />;
  const data = result.data;
  return <div className="dl-stack"><Panel title="How scores are calculated"><Values data={data.methods as Row} /></Panel>
    <Panel title="Skill states (player_skills)"><Table rows={data.skills as Row[]} /></Panel><Panel title="Source observations (skill_evidence)"><Table rows={data.observations as Row[]} /></Panel>
    <Panel title="Practice readiness (skill_mastery)"><Table rows={data.practice_mastery as Row[]} /></Panel><Panel title="Player DNA (experimental)"><Table rows={data.dna_traits as Row[]} /></Panel>
    <Panel title="Known limitations"><ul className="dl-list">{(data.limitations as string[]).map((item, index) => <li key={index}>{item}</li>)}</ul></Panel></div>;
}
function Health({ code, player }: { code: string; player: string }) {
  const result = useOwner<Row>(player ? `/players/${encodeURIComponent(player)}/activity` : '/health', code);
  if (!result.data) return <Load error={result.error} />;
  const data = result.data;
  if (player) return <div className="dl-stack"><p className="dl-note">{show(data.note)}</p><Panel title="Player data coverage"><Metrics data={(data.metrics as Row) || {}} /></Panel>
    <Panel title="Last recorded player activity"><Values data={(data.last_activity as Row) || {}} /></Panel></div>;
  return <div className="dl-stack"><p className="dl-note">Sitewide measurements, including older records not linked to current accounts.</p>
    <Panel title="Measured operations" note={`Instrumented since ${time(data.instrumented_since)}. Latency percentiles use recorded calls.`}><Table rows={(data.operations as Row[]) || []} /></Panel>
    <Panel title="Engine requests"><Values data={(data.engine_requests as Row) || { requests: 0 }} /></Panel><div className="dl-split"><Panel title="Data coverage"><Values data={(data.coverage as Row) || {}} /></Panel>
    <Panel title="Last successful activity"><Values data={(data.last_activity as Row) || {}} /></Panel></div><ul className="dl-list">{((data.notes as string[]) || []).map((note, index) => <li key={index}>{note}</li>)}</ul></div>;
}
function Tools({ code, player }: { code: string; player: string }) {
  const result = useOwner<Row[]>(player ? null : '/audit', code);
  if (player) return <ScopeNotice category="Audit log" />;
  return <Panel title="Audit log" note="Read-only history. Cache cleanup, export, and other actions are unavailable here.">{result.data ? <Table rows={result.data} /> : <Load error={result.error} />}</Panel>;
}
export function OwnerPage() {
  const [code, setCode] = useState(() => sessionStorage.getItem(KEY) || '');
  const [entry, setEntry] = useState('');
  const [player, setPlayer] = useState('');
  const [tab, setTab] = useState<Tab>('decisions');
  const overview = useOwner<Overview>(code ? '/overview' : null, code);
  const combined = useOwner<Combined>(code ? '/combined' : null, code);
  const selected = overview.data?.accounts.find(account => account.id === player);
  return <div className="lx-page owner-page"><LearnNav user={localStorage.getItem('aura_user_id') || ''} busy={false} /><main className="lx-main owner-main">
    <section className="lx-hero"><div className="lx-hero-copy"><span className="lx-eyebrow">OWNER · PRIVATE BETA</span><h1 className="lx-display lx-display-xl">The whole board.</h1>
      <p>Recorded progress and site performance. Chat history and passwords are excluded.</p></div></section>
    {!code && <form className="owner-gate" onSubmit={event => { event.preventDefault(); sessionStorage.setItem(KEY, entry); setCode(entry); setEntry(''); }}>
      <label htmlFor="owner-code">Private owner code</label><input id="owner-code" type="password" autoComplete="off" value={entry} onChange={event => setEntry(event.target.value)} required />
      <button type="submit">Unlock dashboard</button><small>Sign in as the configured owner. The code stays in this browser tab.</small></form>}
    {code && !overview.data && <Load error={overview.error} />}
    {code && overview.data && <><div className="owner-actions"><button onClick={() => { sessionStorage.removeItem(KEY); setCode(''); setPlayer(''); }}>Lock dashboard</button>
      <a href="https://railway.com/dashboard" target="_blank" rel="noopener noreferrer">Railway usage and cost ↗</a></div>
      <div className="dl-bar"><div className="dl-tabs" role="tablist" aria-label="Owner Dev Lab sections">{tabs.map(([value, label]) => <button key={value} role="tab" aria-selected={tab === value} className={tab === value ? 'is-on' : ''} onClick={() => setTab(value)}>{label}</button>)}</div>
        <label className="dl-player" htmlFor="owner-player">Category <select id="owner-player" value={player} onChange={event => setPlayer(event.target.value)}><option value="">All users</option>
          {overview.data.accounts.map(account => <option key={account.id} value={account.id}>{account.username}</option>)}</select></label></div>
      <p className="dl-note">{selected ? `${selected.username} · account activity and newly attributed engine and cache calls. Server operations remain sitewide.` : 'All users · combined registered-account metrics plus clearly labeled sitewide operations and cache entries.'}</p>
      {combined.data && <div className="owner-cards"><article><strong>{selected ? selected.games : show(combined.data.totals.reviewed_games)}</strong><span>Reviewed games</span></article>
        <article><strong>{selected ? selected.practice_sessions : show(combined.data.totals.practice_sessions)}</strong><span>Practice sessions</span></article>
        <article><strong>{selected ? selected.username : show(combined.data.totals.accounts)}</strong><span>{selected ? 'Selected account' : 'Registered accounts'}</span></article></div>}
      {tab === 'decisions' && <Decisions player={player} code={code} combined={combined.data} />}{tab === 'engine' && <Engine code={code} player={player} />}
      {tab === 'cache' && <Caches code={code} player={player} />}{tab === 'model' && <Model player={player} code={code} combined={combined.data} />}
      {tab === 'health' && <Health code={code} player={player} />}{tab === 'tools' && <Tools code={code} player={player} />}
      <p className="owner-note">{overview.data.note}</p></>}
  </main></div>;
}
