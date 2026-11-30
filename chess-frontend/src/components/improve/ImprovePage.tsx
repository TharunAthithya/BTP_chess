import { useEffect, useRef, useState } from 'react';
import { improveRequest, type ImproveSummary, type TrainingSession, type Weakness } from '../../services/improve-api';

type Active = { id: string; key: string; name: string };
import { LearnPage } from '../learn/LearnPage';
import { LearnNav } from '../learn/LearnNav';
import { MiniBoard } from '../learn/MiniBoard';
import { Arrow } from '../learn/LearnHome';
import { PHASES, PRIORITY_TONE, STATUS_LABEL, actionLabel, moveSquares, nextStepText, phaseFill, phaseIndex, shortDate } from './improveModel';
import '../learn/LearnHome.css';
import './ImproveHome.css';

const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please retry.';

function Phases({ weakness }: { weakness: Weakness }) {
  const j = weakness.journey!;
  const fills = phaseFill(j);
  const current = phaseIndex(j);
  return <ol className="lx-stagebars ix-phases" aria-label="Fix journey">{PHASES.map((p, i) => {
    const done = fills[i] === 100;
    const label = i === 0 && j.understand.skipped ? 'Learned in Learn'
      : i === 1 && !done ? `Practise · ${j.practise.solved} of ${j.practise.required}`
      : i === 2 && j.status === 'watching' ? `In your games · ${j.prove.taken} of ${j.prove.required}` : p.title;
    return <li key={p.key} className={done ? 'is-done' : i === current && j.status !== 'fixed' ? 'is-current' : ''}>
      <span className="lx-bar"><span style={{ width: `${fills[i]}%` }} /></span>
      <small>{done ? '✓ ' : ''}{label}</small>
    </li>;
  })}</ol>;
}

function Evidence({ weakness }: { weakness: Weakness }) {
  const [view, setView] = useState<'best' | 'played'>('best');
  const e = weakness.evidence;
  if (!e) return <figure className="lx-board-frame ix-evidence-empty">
    <div className="ix-noboard"><span className="lx-glyph" aria-hidden="true">{'♞︎'}</span><p>No single game position is linked to this pattern yet. It was detected from your overall game analysis.</p></div>
  </figure>;
  const best = moveSquares(e.fen, e.best_move);
  const played = moveSquares(e.fen, e.player_move);
  const flipped = e.fen.split(' ')[1] === 'b';
  return <figure className="lx-board-frame ix-evidence">
    {played && <div role="group" aria-label="Show move" className="lx-segment ix-toggle">
      <button aria-pressed={view === 'best'} className={view === 'best' ? 'is-on' : ''} onClick={() => setView('best')}>The move you missed</button>
      <button aria-pressed={view === 'played'} className={view === 'played' ? 'is-on' : ''} onClick={() => setView('played')}>What you played</button>
    </div>}
    <MiniBoard fen={e.fen} flipped={flipped} lastMove={view === 'best' ? best : played}
      label={view === 'best' ? `Position from your game. Stronger was ${e.best_move}.` : `Position from your game. You played ${e.player_move}.`} />
    <figcaption>
      <span>FROM YOUR GAME{e.played_at ? ` · ${shortDate(e.played_at).toUpperCase()}` : ''}{e.move_number ? ` · MOVE ${e.move_number}` : ''}</span>
      {view === 'best' ? `${e.best_move} was the stronger move here.` : `You played ${e.player_move}${e.best_move ? `; ${e.best_move} was stronger` : ''}.`}
    </figcaption>
  </figure>;
}

function GameTrail({ weakness }: { weakness: Weakness }) {
  const games = weakness.journey?.recent_games ?? [];
  if (!games.length) return null;
  return <div className="ix-trail">
    <span className="lx-eyebrow">IN YOUR GAMES</span>
    <ul>{games.slice(0, 4).map(g => <li key={`${g.game_id}-${g.move_number}`} className={`is-${g.result}`}>
      <i aria-hidden="true">{g.result === 'taken' ? '✓' : '×'}</i>
      <span><strong>{g.result === 'taken' ? `Found ${g.played}` : `Missed ${g.best}`}</strong>
        <small>{shortDate(g.played_at)} · move {g.move_number}{g.result === 'missed' ? ` · you played ${g.played}` : ''}</small></span>
    </li>)}</ul>
  </div>;
}

function Focus({ weakness, busy, onStart }: { weakness: Weakness; busy: boolean; onStart: () => void }) {
  const j = weakness.journey;
  const tone = PRIORITY_TONE(weakness.priority);
  return <article className="lx-continue ix-focus">
    <div className="lx-continue-body">
      <div className="ix-focus-tags">
        <span className="lx-kicker lx-kicker-amber">{j?.status === 'watching' ? 'BEING WATCHED' : j?.status === 'fixed' ? 'FIXED' : 'TODAY’S FOCUS'}</span>
        <span className={`ix-priority is-${tone}`}>{weakness.priority.toUpperCase()}</span>
        {j && j.games_with_pattern > 0 && <span className="lx-meta">Missed in {j.games_missed} of {j.games_with_pattern} games where it came up</span>}
      </div>
      <div className="lx-continue-copy">
        <h2 className="lx-display lx-display-lg">{weakness.name}</h2>
        <p>{weakness.meaning || weakness.description}</p>
      </div>
      {j ? <>
        <div className="lx-continue-progress"><span className="lx-progress-label">{String(phaseIndex(j) + 1).padStart(2, '0')} / 03 · {PHASES[phaseIndex(j)].title.toUpperCase()}</span><Phases weakness={weakness} /></div>
        {(j.status === 'watching' || j.status === 'fixed') && <div className="ix-watch" role="status">
          <span className="ix-watch-dot" aria-hidden="true" />
          <div><strong>{j.status === 'fixed' ? 'Fixed in real games' : 'Watching your games'}</strong>
            <small>{j.prove.games_checked} game{j.prove.games_checked === 1 ? '' : 's'} checked since practice · chance appeared {j.prove.opportunities_seen} time{j.prove.opportunities_seen === 1 ? '' : 's'} · taken {j.prove.taken} of {j.prove.required}</small></div>
          {j.status === 'watching' && <a className="lx-btn lx-btn-light" href="#play">Play a game</a>}
        </div>}
        {j.relapses > 0 && j.status !== 'fixed' && <p className="ix-relapse">It came back in a game after practice{j.relapses > 1 ? ` (${j.relapses} times)` : ''}. That game is now the evidence.</p>}
      </> : <p className="lx-muted">Practice for this pattern is not available yet. It stays on your plan.</p>}
      <div className="lx-row">
        <button className="lx-btn lx-btn-white lx-btn-lg" disabled={busy || !weakness.supported} onClick={onStart}>{actionLabel(j)} <Arrow /></button>
        {j && <span className="lx-continue-meta">{nextStepText(j)}</span>}
      </div>
    </div>
    <div className="lx-continue-board"><Evidence key={weakness.key} weakness={weakness} /></div>
  </article>;
}

export function ImprovePage() {
  const [user, setUser] = useState(() => localStorage.getItem('aura_user_id') || 'default_user');
  const [weaknesses, setWeaknesses] = useState<Weakness[]>([]);
  const [summary, setSummary] = useState<ImproveSummary | null>(null);
  const [focus, setFocus] = useState<string | null>(null);
  const [session, setSession] = useState<Active | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [loaded, setLoaded] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const epoch = useRef(0);
  const lock = useRef(false);

  useEffect(() => {
    const id = ++epoch.current;
    lock.current = true; setBusy('Reading your game insights'); setError(''); setSession(null); setLoaded(false);
    (async () => {
      try {
        const [list, totals] = await Promise.all([improveRequest<Weakness[]>(user, '/weaknesses'), improveRequest<ImproveSummary>(user, '/summary')]);
        if (id !== epoch.current) return;
        setWeaknesses(list); setSummary(totals);
        try {
          const saved = JSON.parse(sessionStorage.getItem(`improve:${user}`) || 'null') as Active | null;
          if (saved?.id && list.some(w => w.key === saved.key)) setSession(saved);
          else sessionStorage.removeItem(`improve:${user}`);
        } catch { sessionStorage.removeItem(`improve:${user}`); }
      } catch (err) { if (id === epoch.current) setError(message(err)); }
      finally { if (id === epoch.current) { setBusy(''); setLoaded(true); lock.current = false; } }
    })();
    return () => { epoch.current++; };
  }, [user, refresh]);

  const chosen = weaknesses.find(w => w.key === focus) || weaknesses[0];

  async function start(weakness: Weakness) {
    if (lock.current) return;
    lock.current = true; const id = epoch.current;
    setBusy(weakness.journey?.understand.done ? 'Building a fresh board for this pattern' : 'Preparing your lesson'); setError('');
    try {
      const opened = await improveRequest<TrainingSession>(user, '/sessions', { weakness_key: weakness.key });
      if (id !== epoch.current) return;
      const next = { id: opened.id, key: weakness.key, name: weakness.name };
      sessionStorage.setItem(`improve:${user}`, JSON.stringify(next));
      setSession(next);
    } catch (err) { if (id === epoch.current) setError(message(err)); }
    finally { if (id === epoch.current) { lock.current = false; setBusy(''); } }
  }
  function back() {
    sessionStorage.removeItem(`improve:${user}`);
    setSession(null); setRefresh(n => n + 1);
  }

  if (session) return <LearnPage initialSessionId={session.id} origin="improve" onExit={back} improve={{ key: session.key, name: session.name }} />;

  const active = weaknesses.filter(w => !['watching', 'fixed'].includes(w.journey?.status ?? ''));
  return <div className="lx-page ix-page">
    <LearnNav user={user} busy={!!busy} active="improve" onSwitchUser={next => { localStorage.setItem('aura_user_id', next); setFocus(null); setUser(next); }} />
    <main className="lx-main">
      <section className="lx-hero">
        <div className="lx-hero-copy">
          <span className="lx-eyebrow">IMPROVE · BUILT FROM YOUR GAMES</span>
          <h1 className="lx-display">Know what<br />to fix.</h1>
          <p>Chess Brain reviews every game you finish and ranks the patterns that cost you most. Fix one at a time on fresh boards, then prove it in your games.</p>
        </div>
        {summary && summary.games_reviewed > 0 && <div className="lx-stats">
          <div><strong>{summary.games_reviewed}</strong><span>GAMES REVIEWED</span></div>
          <div><strong>{summary.patterns}</strong><span>PATTERNS FOUND</span></div>
          <div className={summary.fixed ? 'ix-stat-fixed' : ''}><strong>{summary.fixed}</strong><span>FIXED</span></div>
        </div>}
      </section>

      {error && <div className="lx-alert" role="alert">{error}<button className="lx-btn lx-btn-ghost" onClick={() => setRefresh(n => n + 1)}>Retry</button></div>}
      {busy && <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />{busy}…</div>}

      {loaded && !error && weaknesses.length === 0 && <section className="ix-empty">
        <span className="lx-glyph" aria-hidden="true">{'♟︎'}</span>
        <h2 className="lx-display lx-display-md">Your plan starts with a game</h2>
        <p>No patterns have been found for {user} yet. Play a game with this profile; once Chess Brain reviews it, your plan appears here.</p>
        <a className="lx-btn lx-btn-white lx-btn-lg" href="#play">Play a game <Arrow /></a>
      </section>}

      {chosen && <Focus weakness={chosen} busy={!!busy} onStart={() => void start(chosen)} />}

      {chosen && <section className="ix-fix" aria-labelledby="ix-fix-h">
        <div className="ix-steps">
          <span className="lx-eyebrow" id="ix-fix-h">HOW TO FIX IT</span>
          <ol>{chosen.steps.map((step, i) => <li key={step}><span>{String(i + 1).padStart(2, '0')}</span><p>{step}</p></li>)}</ol>
          <GameTrail weakness={chosen} />
        </div>
        {chosen.habit && <div className="ix-habit"><span className="lx-kicker lx-kicker-amber">YOUR BOARD HABIT</span><p>{chosen.habit}</p>
          <small>Ask it before every move in your next games. Chess Brain checks whether the chance was taken.</small></div>}
      </section>}

      {weaknesses.length > 0 && <section className="ix-rank" aria-labelledby="ix-rank-h">
        <div className="lx-cat-head">
          <div><span className="lx-eyebrow">YOUR PATTERNS, RANKED</span><h2 className="lx-display lx-display-md" id="ix-rank-h">One at a time works best</h2></div>
          <span className="lx-meta">{active.length} to work on · ranked by frequency, cost and recency</span>
        </div>
        <ol>{weaknesses.map((w, i) => {
          const j = w.journey;
          const fills = j ? phaseFill(j) : [0, 0, 0];
          return <li key={w.key}>
            <button className={`ix-row${chosen?.key === w.key ? ' is-on' : ''}`} aria-pressed={chosen?.key === w.key}
              onClick={() => { setFocus(w.key); document.querySelector('.ix-page')?.scrollTo({ top: 0, behavior: 'smooth' }); }}>
              <span className="ix-rank-no">{String(i + 1).padStart(2, '0')}</span>
              <span className="ix-row-name"><strong>{w.name}</strong><small>{j && j.games_with_pattern ? `Missed in ${j.games_missed} of ${j.games_with_pattern} games where it came up` : w.skill}</small></span>
              <span className={`ix-priority is-${PRIORITY_TONE(w.priority)}`}>{w.priority.replace(' priority', '').toUpperCase()}</span>
              <span className="ix-row-bars" aria-hidden="true">{fills.map((f, k) => <span key={k}><span style={{ width: `${f}%` }} className={j?.status === 'fixed' ? 'is-fixed' : ''} /></span>)}</span>
              <span className={`ix-status is-${j?.status ?? 'unsupported'}`}>{j ? STATUS_LABEL[j.status] : 'Coming soon'}</span>
            </button>
          </li>;
        })}</ol>
        <p className="lx-meta">New patterns appear automatically after Chess Brain reviews your next game.</p>
      </section>}
    </main>
  </div>;
}
