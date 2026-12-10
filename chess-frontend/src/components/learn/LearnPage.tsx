import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Chess, type Square } from 'chess.js';
import { PracticeBoard } from '../improve/PracticeBoard';
import { learnRequest, type LearnSession, type Mastery, type Skill } from '../../services/learn-api';
import '../improve/ImprovePage.css';
import './LearnPage.css';
import { LearnStudio } from './LearnStudio';
import { TierProgress } from './TierProgress';
import { LearnNav } from './LearnNav';
import { LearnHome } from './LearnHome';
import { SkillPath } from './SkillPath';
import { reviewTier } from './learnModel';
import './LearnHome.css';

const levels = ['See the idea', 'Spot the pattern', 'Build the plan', 'Use it in play'];
function Readiness({ value }: { value: Mastery }) {
  return <section className="learn-readiness" aria-label="Skill readiness">
    <div><span>SKILL READINESS</span><strong>{value.estimate === null ? '—' : `${value.estimate}%`}</strong></div>
    <meter min={0} max={100} value={value.estimate ?? 0} aria-label="Estimated independent success" />
    <p>{value.estimate === null ? 'Try a fresh position to build evidence.' : `${value.confidence} confidence · ${value.opportunities} distinct observations`}</p>
    <small>Practice target {value.target}% · {value.retention_checked ? 'Delayed practice recorded' : 'Retention still to check'}</small>
    {value.review_due && <p>Time for a fresh review.</p>}
  </section>;
}

export function LearnPage({ initialSessionId, origin = 'learn', onExit, improve }: { initialSessionId?: string; origin?: 'learn' | 'improve'; onExit?: () => void; improve?: { key: string; name: string } }) {
  const [entrySession, setEntrySession] = useState(() => sessionStorage.getItem('aura:lesson-entry:' + localStorage.getItem('aura_user_id')) || undefined);
  const requestedSessionId = initialSessionId || entrySession;
  const [user] = useState(() => localStorage.getItem('aura_user_id') || 'default_user');
  const [area, setArea] = useState('All areas');
  const [phase, setPhase] = useState('All phases');
  const [search, setSearch] = useState('');
  const [skills, setSkills] = useState<Skill[]>([]);
  const [session, setSession] = useState<LearnSession | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [promotion, setPromotion] = useState<{ from: string; to: string } | null>(null);
  const [input, setInput] = useState('');
  const [typed, setTyped] = useState('');
  const [checkSquare, setCheckSquare] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [skillKey, setSkillKey] = useState<string | null>(null);
  const lock = useRef(false); const epoch = useRef(0);
  const activeTime = useRef({ start: 0, elapsed: 0 });
  const ex = session?.exercise;
  const board = useMemo(() => new Chess(ex?.fen), [ex?.fen]);
  const targets = useMemo(() => selected ? board.moves({ square: selected as Square, verbose: true }).map(m => m.to) : [], [board, selected]);
  useEffect(() => {
    const id = ++epoch.current; lock.current = true; setBusy('Loading your learning path'); setSession(null); setError(''); setSkills([]);
    (requestedSessionId ? learnRequest<LearnSession>(user, `/sessions/${requestedSessionId}`).then(data => { if (epoch.current === id) setSession(data); }) : learnRequest<Skill[]>(user, '/skills').then(data => { if (epoch.current === id) setSkills(data); }))
      .catch(err => { if (epoch.current === id) setError(String(err.message)); })
      .finally(() => { if (epoch.current === id) { setBusy(''); lock.current = false; } });
    return () => { epoch.current = id + 1; };
  }, [user, refresh, requestedSessionId]);
  useEffect(() => { setSelected(null); setPromotion(null); setTyped(''); }, [ex?.id, ex?.fen]);

  const request = useCallback(async (path: string, body: unknown, label = 'Checking your idea') => {
    if (lock.current) return;
    lock.current = true; const id = epoch.current; setBusy(label); setError('');
    try {
      const next = await learnRequest<LearnSession>(user, path, body);
      if (id === epoch.current) { setSession(next); localStorage.setItem(`learn:last:${user}`, next.skill); }
    } catch (err) {
      if (id === epoch.current) {
        setError(err instanceof Error ? err.message : 'Please retry.'); setPlaying(false);
        if (session) try { const current = await learnRequest<LearnSession>(user, `/sessions/${session.id}`); if (id === epoch.current) setSession(current); } catch { /* Keep recoverable board. */ }
      }
    } finally { if (id === epoch.current) { lock.current = false; setBusy(''); } }
  }, [session, user]);
  const action = useCallback((action: string, answer = '') => {
    if (session) void request(`/sessions/${session.id}/action`, { action, answer, exercise_id: session.exercise.id }, action === 'next' || action === 'practice' ? 'Finding a fresh position for your level' : 'Preparing your next step');
  }, [session, request]);
  useEffect(() => {
    if (!playing || busy || !session || ex?.phase !== 'demo') return;
    if (ex.demo_index >= (ex.demo_frames?.length ?? 0) - 1) { setPlaying(false); return; }
    const timer = window.setTimeout(() => action('demo_next'), 1800);
    return () => window.clearTimeout(timer);
  }, [playing, busy, ex, session, action]);

  const canPlay = !!ex && !busy && !ex.complete && ex.phase === 'practice' && !ex.reflection;
  useEffect(() => {
    activeTime.current = { start: performance.now(), elapsed: 0 };
    const visibility = () => {
      const now=performance.now();
      if(document.hidden) activeTime.current.elapsed += now-activeTime.current.start;
      activeTime.current.start=now;
    };
    document.addEventListener('visibilitychange',visibility);
    return () => document.removeEventListener('visibilitychange',visibility);
  }, [canPlay, ex?.fen]);
  function submit(from: string, to: string, piece?: string) {
    if (!session || !canPlay) return;
    try { new Chess(board.fen()).move({ from, to, promotion: piece }); } catch { setError('Choose a legal destination, or ask for a clue.'); return; }
    setPromotion(null); setSelected(null);
    const active_seconds=Math.min(600,(activeTime.current.elapsed+(document.hidden || !activeTime.current.start ? 0 : performance.now()-activeTime.current.start))/1000);
    void request(`/sessions/${session.id}/move`, { move: from+to+(piece || ''), fen: board.fen(), request_id: crypto.randomUUID(), active_seconds });
  }
  function square(sq: string) {
    if (origin === 'improve' && !busy && !playing && ex?.phase === 'demo' && ex.demo_index === 0) { action('recognize',sq); return; }
    if (!canPlay || promotion) return;
    if (selected && targets.includes(sq as Square)) {
      if (board.get(selected as Square)?.type === 'p' && ['1','8'].includes(sq[1])) setPromotion({ from: selected, to: sq });
      else submit(selected, sq);
    } else setSelected(board.get(sq as Square)?.color === ex?.player_color ? sq : null);
  }
  const demo = ex?.phase === 'demo' ? ex.demo_frames?.[ex.demo_index] : undefined;
  const featured = skills.find(s => s.key === localStorage.getItem(`learn:last:${user}`)) || skills.find(s => s.session_id) || skills[0];
  const start = (skill: string) => { setPlaying(false); void request('/sessions', { skill }, 'Preparing your 3D lesson'); };
  const origins: Record<string,string> = {};
  for (const f of ex?.phase === 'demo' ? ex.demo_frames?.slice(0, ex.demo_index+1) || [] : []) { origins[f.move.to] = origins[f.move.from] || f.move.from; delete origins[f.move.from]; }
  if ((origin === 'learn' || session?.source === 'learn') && session && ex) return <LearnStudio improve={improve} user={user} session={session} busy={busy} error={error} selected={selected} targets={targets} promotion={promotion} canPlay={canPlay}
    onSquare={square} onMove={submit} onCancelPromotion={() => setPromotion(null)} onAction={action} onExit={() => { sessionStorage.removeItem('aura:lesson-entry:' + user); setEntrySession(undefined); setPlaying(false); if (onExit) onExit(); else setRefresh(n => n + 1); }} />;
  if (origin === 'improve' && !session) return <div className="lx-page"><main className="lx-main">
    {error ? <div className="lx-alert" role="alert">{error}<button className="lx-btn lx-btn-ghost" onClick={() => onExit?.()}>Back to Improve</button></div>
      : <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />{busy || 'Opening your board'}…</div>}
  </main></div>;
  if (requestedSessionId && !session) return <div className="lx-page">
    <LearnNav user={user} busy={!!busy} />
    <main className="lx-main">
      {error ? <div className="lx-alert" role="alert">{error}
        <button className="lx-btn" onClick={() => setRefresh(n => n + 1)}>Retry lesson</button>
        <button className="lx-btn" onClick={() => {
          sessionStorage.removeItem('aura:lesson-entry:' + user);
          setEntrySession(undefined);
        }}>All skills</button>
      </div> : <p role="status">{busy || 'Opening your lesson…'}</p>}
    </main>
  </div>;
  if (origin === 'learn' && !session) {
    const review = async (skill: Skill, tier?: number) => {
      const target = tier ?? reviewTier(skill)?.tier;
      if (!target || lock.current) return;
      lock.current = true; const id = epoch.current; setBusy('Preparing your refresh'); setError('');
      try {
        const opened = await learnRequest<LearnSession>(user, '/sessions', { skill: skill.key });
        const next = await learnRequest<LearnSession>(user, `/sessions/${opened.id}/action`, { action: 'quick_review', answer: String(target), exercise_id: opened.exercise.id });
        if (id === epoch.current) { setSession(next); localStorage.setItem(`learn:last:${user}`, next.skill); }
      } catch (err) {
        if (id === epoch.current) setError(err instanceof Error ? err.message : 'Please retry.');
      } finally { if (id === epoch.current) { lock.current = false; setBusy(''); } }
    };
    const open = skills.find(s => s.key === skillKey);
    return <div className="lx-page">
      <LearnNav user={user} busy={!!busy} />
      {open ? <SkillPath user={user} skill={open} busy={busy} error={error} onBack={() => { setSkillKey(null); setError(''); }} onStart={start} onReview={review} />
        : <LearnHome user={user} skills={skills} busy={busy} error={error} onRetry={() => setRefresh(n => n + 1)}
          onOpenSkill={key => { setSkillKey(key); setError(''); document.querySelector('.lx-page')?.scrollTo({ top: 0 }); }} onStart={start} onReview={skill => void review(skill)} />}
    </div>;
  }
  return <main className="improve-page learn-page">
    <LearnNav user={user} busy={!!busy} active={origin} />
    {session && <button className="learn-back" disabled={!!busy} onClick={() => { setPlaying(false); if (onExit) onExit(); else setRefresh(n=>n+1); }}>← {origin === 'improve' ? 'Your improvement plan' : 'All skills'}</button>}
    <header className="learn-heading"><p className="improve-eyebrow">{session ? `${session.definition.category} / ${session.definition.name}` : 'LEARN / AT YOUR PACE'}</p><h1>{session ? ex?.complete ? 'Your next learning edge.' : levels[session.level - 1] : 'See the idea. Make it yours.'}</h1>{!session && <p>Discover a pattern. Build a plan. Bring it into your games.</p>}</header>
    {error && <div className="improve-error" role="alert">{error}<button onClick={() => session ? void learnRequest<LearnSession>(user,`/sessions/${session.id}`).then(setSession).then(()=>setError('')).catch(e=>setError(e.message)) : setRefresh(n=>n+1)}>Refresh</button></div>}
    {busy && <div className="improve-loading" role="status"><span />{busy}…</div>}
    {!session && featured && <>
      <div className="learn-feature improve-panel"><section><p className="improve-eyebrow">{featured.session_id ? 'CONTINUE YOUR SKILL' : 'YOUR FIRST DISCOVERY'}</p><h2>{featured.name}</h2><p>{featured.tagline}</p><p>{['Foundation','Foundation','Applied','Transfer'][featured.level-1]}</p><button className="learn-primary" disabled={!!busy} onClick={() => start(featured.key)}>{featured.session_id ? 'Continue learning' : 'See it on the board'} →</button></section><Readiness value={featured.mastery} /></div>
      <h2 className="learn-section-title">Explore a new idea</h2><label>Learning area <select value={area} onChange={e=>setArea(e.target.value)}>{['All areas', ...new Set(skills.map(s=>s.category))].map(a=><option key={a}>{a}</option>)}</select></label>
      <label>Game phase <select value={phase} onChange={e=>setPhase(e.target.value)}>{['All phases','Opening','Middlegame','Endgame','Universal'].map(a=><option key={a}>{a}</option>)}</select></label>
      <label>Find a skill <input value={search} onChange={e=>setSearch(e.target.value)} /></label>
      <div className="learn-catalog">{skills.filter(s=>(area==='All areas'||s.category===area)&&(phase==='All phases'||s.tags?.includes(phase)||s.tags?.includes('Universal'))&&s.name.toLowerCase().includes(search.toLowerCase())).map((skill, i) => <button className="improve-panel learn-card" key={skill.key} disabled={!!busy} onClick={() => start(skill.key)}><span className="improve-eyebrow">{String(i+1).padStart(2,'0')} / {skill.category}</span><h3>{skill.name}</h3><p>{skill.tagline}</p><span>{skill.mastery.review_due ? 'Review due' : skill.session_id ? `${['Foundation','Foundation','Applied','Transfer'][skill.level-1]} · Resume` : 'Explore the concept'} ↗</span></button>)}</div><p className="learn-caption">Practice length follows your performance. Each challenge is checked for the chosen skill.</p>
    </>}
    {session && ex && <>
      <TierProgress session={session} busy={busy} onAction={action} />
      {ex.complete ? <div className="learn-feature improve-panel"><section><p className="improve-eyebrow">{session.results.at(-1)?.outcome?.replaceAll('_',' ')}</p><h2>{session.definition.name}</h2><p>{ex.feedback}</p><p>{session.mastery.ready ? 'Ready for a more demanding challenge.' : 'We’ll keep building evidence at this level.'}</p><button className="learn-primary" disabled={!!busy} onClick={()=>action('next')}>Find my next challenge →</button><details><summary>Your board habit</summary><p>{session.habit}</p></details></section><Readiness value={session.mastery} /></div> : <div className="learn-workspace">
        <section className="improve-panel learn-board-panel"><div className="learn-board-meta"><span>{ex.phase==='demo'?'VISUAL DEMONSTRATION':ex.mode==='full_game'?`FULL GAME · YOU PLAY ${ex.player_color==='w'?'WHITE':'BLACK'}`:`YOU PLAY ${ex.player_color==='w'?'WHITE':'BLACK'}`}</span><span>{ex.phase==='demo'?'Watch · replay · explore':ex.mode==='full_game'?`${ex.move_history?.length || 0} plies · ${ex.reflection?'Reflect on your idea':'Play normally; find the skill'}`:`Move ${ex.plies+1} · ${ex.reflection?'Reflect on your idea':'Your turn'}`}</span></div>
          <PracticeBoard fen={ex.reflection?.preview_fen || demo?.fen || ex.fen} color={ex.player_color} selected={selected} targets={targets} disabled={!!busy || !!promotion || playing || (!canPlay && !(ex.phase==='demo' && ex.demo_index===0))} rings={demo?.rings || ex.rings} origins={origins} previewMove={ex.reflection || demo?.move} marker={ex.reflection?.to} lastMove={demo?.move || ex.last_move} onSquare={square} />
          {ex.phase==='demo' ? <div className="learn-demo-controls"><button disabled={!!busy} onClick={()=>{setPlaying(false);action('demo_reset');}}>↺ Replay</button><button disabled={!!busy || ex.demo_index>=(ex.demo_frames?.length??0)-1} onClick={()=>setPlaying(!playing)}>{playing?'Ⅱ Pause':'▶ Play'}</button><button disabled={!!busy || ex.demo_index>=(ex.demo_frames?.length??0)-1} onClick={()=>{setPlaying(false);action('demo_next');}}>Next move →</button><span>{Math.max(0,ex.demo_index+1)} / {ex.demo_frames?.length}</span></div> : <form className="improve-move-form" onSubmit={e=>{e.preventDefault();try{const m=new Chess(board.fen()).move(typed);submit(m.from,m.to,m.promotion);}catch{setError('Enter a legal move such as Nf3 or e2e4.');}}}><label htmlFor="learn-move">Or type a move</label><input id="learn-move" value={typed} onChange={e=>setTyped(e.target.value)} disabled={!canPlay || !!promotion} /><button disabled={!canPlay || !typed.trim() || !!promotion}>Play move</button></form>}
          {promotion && <div role="dialog" aria-modal="true" aria-label="Choose promotion" className="improve-promotion">{['q','r','b','n'].map((p,i)=><button key={p} onClick={()=>submit(promotion.from,promotion.to,p)}>{['Queen','Rook','Bishop','Knight'][i]}</button>)}<button onClick={()=>setPromotion(null)}>Cancel</button></div>}
          {ex.phase==='demo' && ex.demo_index===0 && !playing && <form className="improve-move-form" onSubmit={e=>{e.preventDefault();action('recognize',typed.trim().toLowerCase());setTyped('');}}><label htmlFor="learn-square">Or type a target square</label><input id="learn-square" value={typed} maxLength={2} placeholder="e7" onChange={e=>setTyped(e.target.value)} /><button disabled={!!busy || !/^[a-h][1-8]$/i.test(typed.trim())}>Check square</button></form>}
          <p className="learn-board-caption" aria-live="polite">{ex.phase==='demo' && ex.demo_index===0 && !playing ? ex.feedback || ex.checkpoint?.question : demo?.text || ex.feedback || (ex.phase==='demo'?'Press Play. Follow the moving piece and highlighted targets.':ex.mode==='full_game'?'This is a complete game from the normal starting position. Aura favours sound lines that test this skill.':'Select a piece and a highlighted square.')}</p>
        </section>
        <aside className="improve-panel learn-coach">
          <p className="improve-eyebrow">AURA / YOUR LEARNING PARTNER</p>
          {ex.phase==='demo'?<><h2>Watch the idea unfold.</h2><p>Follow the highlights. Replay at your pace.</p>{!ex.checkpoint?.passed && <>
            <p id="visual-check-help">Before trying a fresh position, complete this quick visual check. {ex.checkpoint?.question}</p>
            {ex.demo_index === 0 && <form onSubmit={e => { e.preventDefault(); const answer = checkSquare.trim().toLowerCase(); if (/^[a-h][1-8]$/.test(answer)) { setPlaying(false); action('recognize', answer); setCheckSquare(''); } }}>
              <label htmlFor="visual-check-square">Click the square on the board, or type its name (for example, e4).</label>
              <input id="visual-check-square" value={checkSquare} maxLength={2} disabled={!!busy || playing} onChange={e => setCheckSquare(e.target.value)} autoComplete="off" />
              <button disabled={!!busy || playing || !/^[a-h][1-8]$/.test(checkSquare.trim().toLowerCase())}>Check my answer</button>
            </form>}
          </>}
          {ex.feedback && <p role="status" aria-live="polite">{ex.feedback}</p>}
          <button className="learn-primary" disabled={!!busy} aria-describedby={!ex.checkpoint?.passed ? 'visual-check-help' : undefined} onClick={()=>{setPlaying(false);action(ex.checkpoint?.passed ? 'practice' : 'demo_check');}}>{ex.checkpoint?.passed ? 'Let me try a fresh position →' : 'Show the visual check →'}</button><details><summary>Why this matters</summary><p>{session.habit}</p></details></>: ex.reflection?<><h2>What does {ex.reflection.san} prepare?</h2><p>{ex.reflection.response || ex.reflection.reason}</p><form onSubmit={e=>{e.preventDefault();action('reflect',input);setInput('');}}><label htmlFor="learn-idea">My idea is…</label><textarea id="learn-idea" maxLength={2000} value={input} onChange={e=>setInput(e.target.value)} /><button disabled={!!busy || !input.trim()}>Discuss my plan ↑</button></form><button className="learn-primary" disabled={!!busy} onClick={()=>action('retry')}>Return the piece and try again</button></>:<><h2>{ex.mode==='full_game'?'Play the whole game. Find the moment yourself.':session.level<=2?'Spot the pattern.':'Keep your plan in mind.'}</h2><p>{ex.mode==='full_game'?'Aura is matched to your strength and favours sound continuations where this skill can appear.':session.definition.tagline}</p><button className="learn-primary" disabled={!!busy} onClick={()=>action('hint')}>Give me a clue</button><details><summary>Ask about this position</summary><div role="log" className="learn-messages">{ex.messages.slice(-8).map((m,i)=><p key={i}><small>{m.role==='user'?'YOU':'AURA'}</small>{m.content}</p>)}</div><form onSubmit={e=>{e.preventDefault();action('chat',input);setInput('');}}><label htmlFor="learn-chat">Ask about a move or concept</label><textarea id="learn-chat" value={input} maxLength={2000} onChange={e=>setInput(e.target.value)} /><button disabled={!!busy || !input.trim()}>Ask Aura ↑</button></form></details><button className="learn-back" disabled={!!busy} onClick={()=>action('end')}>{ex.mode==='full_game'?'End full game':'End this attempt and reflect'}</button></>}
          <Readiness value={session.mastery} /><small>Your next challenge adapts to the evidence. Hints count as supported practice.</small>
        </aside>
      </div>}
    </>}
  </main>;
}
