import { useEffect, useMemo, useRef, useState } from 'react';
import { Chess, type Square } from 'chess.js';
import { improveRequest, type TrainingSession, type Weakness } from '../../services/improve-api';
import { PracticeBoard } from './PracticeBoard';
import { GuidedCoach } from './GuidedCoach';
import { LearnPage } from '../learn/LearnPage';
import './ImprovePage.css';

const stages = ['LEARN', 'DEMONSTRATE', 'GUIDED', 'RECOGNIZE', 'CALCULATE', 'APPLY', 'PROVE'];
const stageCopy: Record<string, { title: string; subtitle: string }> = {
  LEARN: { title: 'Understand', subtitle: 'Learn what the weakness is' },
  DEMONSTRATE: { title: 'Watch an example', subtitle: 'See the idea on the board' },
  GUIDED: { title: 'Try with help', subtitle: 'Replay, reflect and use clues' },
  RECOGNIZE: { title: 'Try independently', subtitle: 'Find the idea on a fresh board' },
  CALCULATE: { title: 'Level 2 · Calculate', subtitle: 'Find the idea through a short sequence' },
  APPLY: { title: 'Level 3 · Apply', subtitle: 'Solve it in a realistic position' },
  PROVE: { title: 'Prove in a game', subtitle: 'Show the habit in real play' },
};
const displayStage = (stage: string) => stageCopy[stage]?.title ?? stage;
const practiceLevel = (stage: string) => stage === 'CALCULATE' ? 2 : ['APPLY', 'PROVE'].includes(stage) ? 3 : 1;
const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please retry.';

function ProgressTimeline({ stage }: { stage: string }) {
  const current = Math.max(0, stages.indexOf(stage));
  return <section className="improve-roadmap improve-panel" aria-label="Improvement timeline">
    <div className="improve-roadmap-heading">
      <div><p className="improve-eyebrow">YOUR PATH</p><h2>Understand. Practice. Prove it.</h2></div>
      <p>You are currently at <strong>{stageCopy[stage]?.title}</strong>. Each practice board uses a fresh position, never a position copied from your match.</p>
    </div>
    <ol className="improve-timeline">
      {stages.map((item, index) => <li key={item} className={index < current ? 'complete' : index === current ? 'current' : ''}>
        <span className="timeline-marker">{index < current ? '✓' : String(index + 1).padStart(2, '0')}</span>
        <div><b>{stageCopy[item].title}</b><small>{stageCopy[item].subtitle}</small>{index === current && <em>YOU ARE HERE</em>}</div>
      </li>)}
    </ol>
  </section>;
}

function WeaknessLesson({ weakness }: { weakness: Weakness }) {
  return <div className="improve-lesson">
    <div className="improve-lesson-copy">
      <p className="improve-eyebrow">WHAT THIS WEAKNESS MEANS</p>
      <p className="improve-definition">{weakness.meaning || weakness.description}</p>
      {weakness.impact && <p className="improve-impact"><span>Why it matters</span>{weakness.impact}</p>}
    </div>
    <div className="improve-checklist">
      <p className="improve-eyebrow">HOW TO OVERCOME IT</p>
      <ol>{(weakness.steps || []).map((step, index) => <li key={step}><span>{index + 1}</span><p>{step}</p></li>)}</ol>
      {weakness.habit && <div className="improve-habit"><span>YOUR BOARD HABIT</span><p>{weakness.habit}</p></div>}
    </div>
  </div>;
}

export function ImprovePage() {
  const [user, setUser] = useState(() => localStorage.getItem('aura_user_id') || 'default_user');
  const [profileName, setProfileName] = useState(user);
  const [weaknesses, setWeaknesses] = useState<Weakness[]>([]);
  const [focus, setFocus] = useState<string | null>(null);
  const [session, setSession] = useState<TrainingSession | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [promotion, setPromotion] = useState<{ from: string; to: string } | null>(null);
  const [input, setInput] = useState('');
  const [chatOpen, setChatOpen] = useState(true);
  const [moveInput, setMoveInput] = useState('');
  const [refresh, setRefresh] = useState(0);
  const requestEpoch = useRef(0);
  const operationLock = useRef(false);
  const chatEnd = useRef<HTMLDivElement>(null);
  const board = useMemo(() => session ? new Chess(session.exercise.fen) : null, [session?.exercise.fen]);
  const targets = useMemo(() => board && selected ? board.moves({ square: selected as Square, verbose: true }).map(move => move.to) : [], [board, selected]);
  const chosen = weaknesses.find(weakness => weakness.key === focus) || weaknesses[0];

  useEffect(() => {
    const epoch = ++requestEpoch.current;
    operationLock.current = true;
    setBusy('Loading your game insights'); setError(''); setSession(null); setWeaknesses([]);
    (async () => {
      try {
        const data = await improveRequest<Weakness[]>(user, '/weaknesses');
        if (epoch !== requestEpoch.current) return;
        setWeaknesses(data);
        const saved = sessionStorage.getItem(`improve:${user}`);
        if (saved) {
          try {
            const active = await improveRequest<TrainingSession>(user, `/sessions/${saved}`);
            if (epoch === requestEpoch.current) setSession(active);
          } catch { sessionStorage.removeItem(`improve:${user}`); }
        }
      } catch (requestError) { if (epoch === requestEpoch.current) setError(message(requestError)); }
      finally { if (epoch === requestEpoch.current) { setBusy(''); operationLock.current = false; } }
    })();
    return () => { requestEpoch.current++; };
  }, [user, refresh]);

  useEffect(() => { chatEnd.current?.scrollIntoView({ block: 'nearest' }); }, [session?.exercise.messages.length]);
  useEffect(() => { setSelected(null); setPromotion(null); }, [session?.exercise.fen, session?.exercise.id]);

  async function action(label: string, path: string, payload: unknown) {
    if (operationLock.current) return;
    operationLock.current = true;
    const epoch = requestEpoch.current;
    setBusy(label); setError('');
    try {
      const updated = await improveRequest<TrainingSession>(user, path, payload);
      if (epoch !== requestEpoch.current) return;
      setSession(updated);
      sessionStorage.setItem(`improve:${user}`, updated.id);
    } catch (requestError) {
      if (epoch === requestEpoch.current) {
        setError(message(requestError));
        if (session) {
          try {
            const current = await improveRequest<TrainingSession>(user, `/sessions/${session.id}`);
            if (epoch === requestEpoch.current) setSession(current);
          } catch { /* Keep the current board when offline. */ }
        }
      }
    } finally { if (epoch === requestEpoch.current) { operationLock.current = false; setBusy(''); } }
  }

  function start(weakness: Weakness) { return action('Building a fresh engine-checked position', '/sessions', { weakness_key: weakness.key }); }
  function guide(step: string, answer = '') {
    if (session) void action('Preparing your next step', `/sessions/${session.id}/guide`, {action: step, answer, exercise_id: session.exercise.id});
  }
  function reflect(intent: string, explanation = '') {
    if (session) void action('Examining your idea', `/sessions/${session.id}/reflect`, {intent, explanation, exercise_id: session.exercise.id});
  }
  function submit(from: string, to: string, promote?: string) {
    if (!session || !board || busy || session.exercise.complete || session.exercise.reflection || session.exercise.coaching?.phase !== 'practice' || board.turn() !== session.exercise.player_color) return;
    const copy = new Chess(board.fen());
    try { copy.move({ from, to, promotion: promote }); }
    catch { guide('illegal'); return; }
    setPromotion(null); setSelected(null);
    void action('Checking the idea and the opponent’s best reply', `/sessions/${session.id}/move`, { move: from + to + (promote || ''), fen: board.fen(), request_id: crypto.randomUUID() });
  }
  function square(squareName: string) {
    if (!board || !session || busy || session.exercise.complete || promotion) return;
    if (session.exercise.reflection) return;
    if (session.exercise.coaching?.phase === 'basics') {
      if (['movement', 'targets'].includes(session.exercise.coaching.lesson?.topic || '')) guide('answer', squareName);
      return;
    }
    if (session.exercise.coaching?.phase !== 'practice') return;
    if (selected && targets.includes(squareName as Square)) {
      const piece = board.get(selected as Square);
      if (piece?.type === 'p' && ['1', '8'].includes(squareName[1])) setPromotion({ from: selected, to: squareName });
      else submit(selected, squareName);
    } else if (board.get(squareName as Square)?.color === session.exercise.player_color) {
      setSelected(squareName); setError('');
    } else if (selected) {
      setError('That square is not a legal destination for this piece. Choose a highlighted square, or use “How this piece moves” for a short lesson.');
    }
  }
  function send(text: string, reveal = false) {
    if (!session || !text.trim() || busy) return;
    setInput('');
    void action('Coach is thinking', `/sessions/${session.id}/chat`, { message: text, reveal, exercise_id: session.exercise.id });
  }
  function back() {
    if (busy) return;
    sessionStorage.removeItem(`improve:${user}`);
    setSession(null); setRefresh(value => value + 1);
  }

  const exercise = session?.exercise;
  const coach = exercise?.coaching;
  const reflection = exercise?.reflection;
  const canPlay = !busy && !reflection && coach?.phase === 'practice';
  const origins: Record<string,string> = {};
  if (coach?.phase === 'demo') {
    for (const frame of coach.demo_frames?.slice(0, (coach.demo_index || 0) + 1) || []) {
      origins[frame.move.to] = origins[frame.move.from] || frame.move.from;
      delete origins[frame.move.from];
    }
  }
  const result = session?.results.at(-1);
  const currentStep = coach?.phase === 'intro' || coach?.phase === 'demo' ? 'DEMONSTRATE' : coach?.phase === 'basics' ? 'LEARN' : exercise && !exercise.complete && exercise.hints > 0 ? 'GUIDED' : session?.stage || 'LEARN';
  if (session?.source === 'improve_adaptive') return <LearnPage initialSessionId={session.id} origin="improve" onExit={back} />;
  return <main className={`improve-page ${session ? 'is-training' : ''}`}>
    <nav className="improve-nav">
      <a href="#" className="improve-brand">♜ AURA CHESS</a>
      <div><a href="#play">PLAY</a><a href="#learn">LEARN</a><span aria-current="page">IMPROVE</span></div>
      <form onSubmit={event => { event.preventDefault(); if (!busy && profileName.trim()) { localStorage.setItem('aura_user_id', profileName.trim()); setUser(profileName.trim()); } }}>
        <label htmlFor="improve-profile">Player</label><input id="improve-profile" value={profileName} onChange={event => setProfileName(event.target.value)} disabled={!!busy} /><button disabled={!!busy}>Load</button>
      </form>
    </nav>

    {session && <button className="improve-secondary" disabled={!!busy} onClick={back}>← Back to your plan</button>}
    <header className="improve-heading">
      <p className="improve-eyebrow">{session ? `${session.weakness.name} / ${displayStage(session.stage)}` : 'IMPROVE / TRAIN THE PATTERNS FROM YOUR GAMES'}</p>
      <h1>{exercise?.complete ? 'SKILL DEMONSTRATED.' : session ? 'TRAIN THE IDEA.' : 'KNOW WHAT TO FIX.'}</h1>
      {!session && <p>Your games reveal the weakness. Fresh positions teach you how to overcome it.</p>}
    </header>

    {error && <div role="alert" className="improve-error">{error} <button onClick={() => { setError(''); if (!session) setRefresh(value => value + 1); }}>Dismiss / refresh</button></div>}
    {busy && <div role="status" className="improve-loading"><span />{busy}…</div>}
    {!session && !busy && weaknesses.length === 0 && !error && <section className="improve-panel improve-empty"><h2>Your training plan starts with your games.</h2><p>No recorded weaknesses were found for {user}. Play a game with this player profile, then return after the coach reviews it.</p><a className="improve-primary" href="#play">Play a game →</a></section>}

    {!session && chosen && <>
      <section className="improve-focus improve-panel">
        <div className="improve-focus-header"><div><p className="improve-eyebrow">TODAY’S FOCUS</p><h2>{chosen.name}</h2></div><span className={`improve-priority priority-${chosen.priority.split(' ')[0].toLowerCase()}`}>{chosen.priority}</span></div>
        <WeaknessLesson weakness={chosen} />
        <div className="improve-focus-footer">
          <div><small>CURRENT STEP</small><b>{displayStage(chosen.stage)}</b></div>
          <div><small>PRACTICE LEVEL</small><b>{practiceLevel(chosen.stage)} / 3</b></div>
          <div><small>POSITIONS COMPLETED</small><b>{chosen.practice_count}</b></div>
          <button className="improve-primary" disabled={!!busy || !chosen.supported} onClick={() => start(chosen)}>{chosen.practice_count ? 'Continue training' : 'Start practice'} →</button>
        </div>
        {!chosen.supported && <p>Validated exercises for this skill are not available yet.</p>}
      </section>

      <ProgressTimeline stage={chosen.stage} />

      {weaknesses.length > 1 && <section className="improve-other">
        <div className="improve-section-heading"><div><p className="improve-eyebrow">YOUR WEAKNESSES</p><h2>Choose another focus</h2></div><p>One skill at a time keeps practice useful.</p></div>
        <div className="improve-weakness-list">{weaknesses.map(weakness => <button key={weakness.key} className={chosen.key === weakness.key ? 'active' : ''} onClick={() => setFocus(weakness.key)}>
          <span><small>{weakness.priority}</small><b>{weakness.name}</b></span><span>{weakness.practice_count} practiced <i>→</i></span>
        </button>)}</div>
      </section>}
    </>}

    {session && exercise && <>
      <ProgressTimeline stage={currentStep} />
      {exercise.complete ? <section className="improve-panel improve-result">
        <p className="improve-eyebrow">{result?.outcome === 'no_opportunity' ? 'NO VERIFIED OPPORTUNITY' : result?.outcome === 'independent' ? 'SOLVED INDEPENDENTLY' : result?.outcome === 'reviewed' ? 'SOLUTION REVIEWED' : result?.outcome === 'needs_review' ? 'NEEDS REVIEW' : 'SOLVED WITH GUIDANCE'}</p>
        <h2>{session.weakness.name}</h2><p>{exercise.feedback}</p>
        <p>{session.learning.status} · {session.learning.message}</p>
        <p>{exercise.attempts} attempts · {exercise.hints} hints · Solution {exercise.revealed ? 'revealed' : 'hidden'}</p>
        <div className="improve-habit"><span>TAKE THIS INTO YOUR NEXT GAME</span><p>{session.weakness.habit}</p></div>
        {session.stage === 'PROVE' ? <button className="improve-primary" disabled={!!busy} onClick={() => action('Starting your skill-focused full game', `/sessions/${session.id}/next`, {})}>{exercise.mode === 'full_game' ? 'Play another skill-focused game' : 'Start skill-focused full game'} →</button> : <button className="improve-primary" disabled={!!busy} onClick={() => action('Building another fresh position', `/sessions/${session.id}/next`, {})}>Practice another position →</button>}
        <button className="improve-secondary" disabled={!!busy} onClick={back}>Back to Improve</button>
      </section> : <>
        <section className="improve-training-intro improve-panel">
          <div><p className="improve-eyebrow">TODAY’S SKILL</p><h2>{session.weakness.name}</h2><p>{session.weakness.meaning}</p></div>
          <div><small>{exercise.mode === 'full_game' ? 'FULL GAME · STANDARD START' : `${displayStage(session.stage)} · Level ${session.difficulty} of 3`}</small><p>{session.weakness.habit}</p></div>
        </section>
        <div className={`improve-workspace ${chatOpen ? '' : 'chat-collapsed'}`}>
          <section className="improve-panel improve-board-panel">
            <div className="improve-board-meta"><span>{exercise.mode === 'full_game' ? 'SKILL-FOCUSED FULL GAME' : coach?.phase === 'demo' ? 'WORKED EXAMPLE' : 'FRESH PRACTICE POSITION'}</span><span>You play {exercise.player_color === 'w' ? 'White' : 'Black'} · {busy ? 'Checking…' : reflection ? 'Reflect on your move' : coach?.phase === 'practice' ? 'Your move' : 'Follow the coach'}</span></div>
            <div className="improve-position-goal"><span>YOUR MISSION</span><p>{session.mission}</p></div>
            <PracticeBoard fen={reflection?.preview_fen || coach?.preview_fen || exercise.fen} color={exercise.player_color} selected={selected} targets={targets}
              rings={coach?.rings} arrows={coach?.arrows} marker={reflection?.to}
              origins={origins}
              previewMove={reflection ? {from: reflection.from, to: reflection.to} : coach?.preview_fen ? coach.demo_move : undefined}
              disabled={!!busy || !!promotion || !!reflection || ['intro', 'demo'].includes(coach?.phase || '')} onSquare={square} lastMove={exercise.last_move} />
            {promotion && <div role="dialog" aria-label="Choose promotion piece" className="improve-promotion">{['q', 'r', 'b', 'n'].map((piece, index) => <button key={piece} onClick={() => submit(promotion.from, promotion.to, piece)}>{['Queen', 'Rook', 'Bishop', 'Knight'][index]}</button>)}</div>}
            <p className="improve-feedback" aria-live="polite">{exercise.feedback || 'Click or drag a piece. Legal destinations are highlighted.'}</p>
            <form className="improve-move-form" onSubmit={event => { event.preventDefault(); if (!board) return; try { const copy = new Chess(board.fen()); const move = copy.move(moveInput); submit(move.from, move.to, move.promotion); setMoveInput(''); } catch { setError('Enter a legal move, such as Nf3 or e2e4.'); } }}>
              <label htmlFor="practice-move">Or type a move</label><input id="practice-move" value={moveInput} onChange={event => setMoveInput(event.target.value)} placeholder="Nf3" disabled={!canPlay} /><button disabled={!canPlay || !moveInput.trim()}>Play</button>
            </form>
            {exercise.mode === 'full_game' && <button className="improve-secondary" disabled={!!busy} onClick={() => action('Ending the full game', `/sessions/${session.id}/end`, {})}>End full game</button>}
            <small>Attempts {exercise.attempts} · Hints {exercise.hints} · Solution {exercise.revealed ? 'revealed' : 'hidden'}</small>
          </section>
          <aside className="improve-panel improve-chat">
            <GuidedCoach session={session} busy={!!busy} guide={guide} reflect={reflect} />
            <button className="improve-chat-toggle" onClick={() => setChatOpen(!chatOpen)}>{chatOpen ? '−' : '+'} AURA AI COACH</button>
            {chatOpen && canPlay && <><small className="improve-eyebrow">ASK ABOUT THIS POSITION</small>
              <div className="improve-chat-log" role="log" aria-label="Coach conversation">{exercise.messages.length === 0 ? <><p>{session.weakness.meaning}</p><div className="improve-mini-checklist">{session.weakness.steps.map(step => <span key={step}>✓ {step}</span>)}</div></> : exercise.messages.map((entry, index) => <div key={index} className={`improve-message ${entry.role}`}><small>{entry.role === 'user' ? 'YOU' : 'COACH'}</small><p>{entry.content}</p></div>)}<div ref={chatEnd} /></div>
              <form onSubmit={event => { event.preventDefault(); send(input); }}><textarea aria-label="Message your coach" value={input} onChange={event => setInput(event.target.value)} placeholder="Ask about this position…" disabled={!!busy} /><button className="improve-primary" disabled={!!busy || !input.trim()}>Send message ↑</button></form>
              <small>Use the clue ladder above for visual help on the board.</small>
            </>}
          </aside>
        </div>
      </>}
    </>}
  </main>;
}
