import { useEffect, useState } from 'react';
import { API_BASE } from '../../auth';
import { OpeningFix, type WorkOn } from './OpeningFix';
import './OtherGames.css';

interface Status {
  linked: { site: 'chesscom' | 'lichess'; site_name: string; username: string; rating: number | null; speed: string | null } | null;
  games?: { read: number; checked: number; waiting: number };
  openings?: { name: string; color: 'white' | 'black'; games: number; score: number }[];
  work_on?: WorkOn | null;
}

async function request(body?: { site: string; username: string }): Promise<Status> {
  const res = await fetch(`${API_BASE}/api/profile/other-games`, body
    ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal: AbortSignal.timeout(90000) }
    : { signal: AbortSignal.timeout(20000) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Please try again.');
  return data;
}

/** Optional: read a player's public Chess.com or Lichess games so Aura knows them from day one. */
export function OtherGames({ compact = false }: { compact?: boolean }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [site, setSite] = useState('chesscom');
  const [username, setUsername] = useState('');
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState('');
  const waiting = status?.games?.waiting ?? 0;

  useEffect(() => {
    let live = true;
    const load = () => { request().then(next => { if (live) setStatus(next); }).catch(() => { /* optional: the form still works */ }); };
    if (!status) load();
    const timer = waiting ? setInterval(load, 6000) : undefined;
    return () => { live = false; clearInterval(timer); };
  }, [status, waiting]);

  async function link() {
    if (!username.trim() || busy) return;
    setBusy(true); setError('');
    try { setStatus(await request({ site, username: username.trim() })); setEditing(false); setUsername(''); }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Please try again.'); }
    finally { setBusy(false); }
  }

  const linked = status?.linked;
  if (linked && !editing) return <div className="og">
    <p className="og-found" role="status"><strong>{linked.username}</strong> on {linked.site_name}
      {linked.rating ? <> · {linked.speed} rating <strong>{linked.rating}</strong></> : ' · no rating yet'}</p>
    <p>{waiting ? `Aura is checking your games: ${status!.games!.checked} done, ${waiting} to go. You can start now.`
      : status!.games!.checked ? `${status!.games!.checked} games checked. New games are added by themselves.`
      : 'We found no games to check yet.'}</p>
    {!compact && status!.work_on && <OpeningFix key={status!.work_on.name + status!.work_on.color} work={status!.work_on} />}
    {!compact && !!status!.openings?.length && <table className="og-table">
      <caption>Your openings</caption>
      <thead><tr><th scope="col">Opening</th><th scope="col">You play</th><th scope="col">Games</th><th scope="col">Your score</th></tr></thead>
      <tbody>{status!.openings!.map(o => <tr key={o.name + o.color}><td>{o.name}</td><td>{o.color === 'white' ? 'White' : 'Black'}</td><td>{o.games}</td><td>{o.score}%</td></tr>)}</tbody>
    </table>}
    {!compact && <div><button type="button" className="og-link" onClick={() => { setSite(linked.site); setUsername(linked.username); setEditing(true); }}>Update or change account</button></div>}
  </div>;

  return <div className="og">
    <label htmlFor="og-name">Do you play on Chess.com or Lichess? <small>(optional)</small></label>
    <div className="og-row">
      <select aria-label="Chess site" value={site} disabled={busy} onChange={e => setSite(e.target.value)}>
        <option value="chesscom">Chess.com</option><option value="lichess">Lichess</option>
      </select>
      <input id="og-name" value={username} maxLength={30} placeholder="Your username there" autoComplete="off" autoCapitalize="none" spellCheck={false} disabled={busy}
        onChange={e => setUsername(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); void link(); } }} />
      <button type="button" disabled={busy || !username.trim()} onClick={() => void link()}>{busy ? 'Looking…' : 'Find my games'}</button>
    </div>
    <small>Aura learns your level from your public games. No password needed.</small>
    {error && <p className="og-error" role="alert">{error}</p>}
  </div>;
}
