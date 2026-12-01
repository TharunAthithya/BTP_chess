import { useEffect, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import { PracticeBoard } from '../improve/PracticeBoard';
import type { LearnSession } from '../../services/learn-api';
import { StudioTimeline } from './StudioTimeline';
import { ImproveTimeline } from '../improve/ImproveTimeline';
import { improveRequest, type JourneyResponse } from '../../services/improve-api';
import { STAGES } from './learnModel';
import './LearnStudio.css';

type Props = {
  improve?: { key: string; name: string }; user?: string;
  session: LearnSession; busy: string; error: string; selected: string | null; targets: string[];
  promotion: { from: string; to: string } | null; canPlay: boolean;
  onSquare: (square: string) => void; onMove: (from: string, to: string, promotion?: string) => void;
  onCancelPromotion: () => void; onAction: (action: string, answer?: string) => void; onExit: () => void;
};
const MOTIVES = [['create a threat', 'Create a threat'], ['defend a piece', 'Defend a piece'], ['improve a piece', 'Improve a piece'], ['prepare the skill', 'Prepare this skill'], ['unsure', "I'm not sure"]];

export function LearnStudio({ improve, user = 'default_user', session, busy, error, selected, targets, promotion, canPlay, onSquare, onMove, onCancelPromotion, onAction, onExit }: Props) {
  const ex = session.exercise;
  const lesson = ex.lesson;
  const teaching = ex.phase === 'demo';
  const step = lesson?.steps[lesson.index];
  const tier = session.tier ?? 1;
  const stage = STAGES[tier - 1];
  const tierState = session.tiers?.[tier - 1];
  const [input, setInput] = useState('');
  const [chatOpen, setChatOpen] = useState(() => localStorage.getItem('learn:chat') !== 'closed');
  const [typing, setTyping] = useState(false);
  const [move, setMove] = useState('');
  const [moveError, setMoveError] = useState('');
  const [reflectionIntent, setReflectionIntent] = useState('');
  const [reflectionDetail, setReflectionDetail] = useState('');
  const [replay, setReplay] = useState<number | null>(null);
  const [fix, setFix] = useState<JourneyResponse | null>(null);
  const advancing = useRef('');
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!teaching || !lesson?.passed || busy || error || advancing.current === ex.id) return;
    const timer = window.setTimeout(() => { advancing.current = ex.id; onAction('practice'); }, 1100);
    return () => window.clearTimeout(timer);
  }, [teaching, lesson?.passed, busy, error, ex.id, onAction]);
  useEffect(() => { setMove(''); setMoveError(''); }, [ex.fen, ex.id]);
  useEffect(() => { setReplay(null); }, [ex.id]);
  useEffect(() => {
    if (!improve) return;
    let live = true;
    improveRequest<JourneyResponse>(user, `/journey?key=${encodeURIComponent(improve.key)}`).then(r => { if (live) setFix(r); }).catch(() => { /* Learn timeline stays as a fallback. */ });
    return () => { live = false; };
  }, [improve, user, ex.id, ex.complete]);
  const journey = fix?.journey ?? null;
  useEffect(() => { setReflectionIntent(''); setReflectionDetail(''); }, [ex.reflection?.san, ex.id]);
  useEffect(() => { const node = log.current; if (node) node.scrollTop = node.scrollHeight; }, [ex.messages.length, chatOpen, busy]);
  useEffect(() => { localStorage.setItem('learn:chat', chatOpen ? 'open' : 'closed'); }, [chatOpen]);

  const progress = session.stage_progress;
  const frames = ex.explain?.frames ?? [];
  const frame = replay !== null ? frames[replay] : undefined;
  const boardFen = frame?.fen || ex.reflection?.preview_fen || step?.fen || ex.fen;
  const outcome = ex.complete ? session.results.at(-1)?.outcome : undefined;
  const credited = outcome === 'independent' || outcome === 'self_corrected';
  const result = !ex.complete ? null
    : ex.mode === 'full_game' ? { tone: 'info', title: 'Game complete', text: ex.feedback }
    : credited && journey && (journey.status === 'watching' || journey.status === 'fixed') ? { tone: 'success', title: 'Practice complete!',
        text: 'Now prove it in your games. Chess Brain will watch for this pattern in the games you play.' }
    : credited && journey ? { tone: 'success', title: outcome === 'self_corrected' ? 'Solved. You corrected yourself.' : 'Solved! Credited.',
        text: `${journey.practise.solved} of ${journey.practise.required} practice boards solved on your own for this pattern.` }
    : credited ? { tone: 'success', title: progress?.ready ? 'Stage complete!' : outcome === 'self_corrected' ? 'Solved. You corrected yourself.' : 'Solved! Credited.',
        text: progress?.ready ? `You have finished ${stage.title}. The next stage is unlocked.` : tierState ? `${Math.min(tierState.required, tierState.solved)} of ${tierState.required} positions credited for this stage.` : 'This board counts toward your stage.' }
    : ex.guided_start && ex.achieved ? { tone: 'success', title: 'Guided example solved!', text: 'This first board is a guided example. Credit starts on the next fresh board.' }
    : outcome === 'assisted' ? { tone: 'support', title: 'Solved with help', text: 'Aura showed you the move, so this board is practice only. Questions and clues stay free; find the move yourself next time to earn credit.' }
    : { tone: 'miss', title: 'Not solved this time', text: 'No credit lost. Earlier credits are kept. Try a fresh position.' };
  const reflectionPending = !!ex.reflection && !ex.reflection.response;
  const canChat = !ex.complete && !ex.reflection;
  const isReview = !!session.review_mode;
  const finishReview = ex.complete && (session.review_mode === 'quick' || (session.review_mode === 'full' && session.results.filter(r => r.outcome === 'independent').length >= 2));
  const nextStage = STAGES[tier]?.title;

  const eyebrow = teaching ? `LESSON · STEP ${(lesson?.index ?? 0) + 1} OF 4`
    : ex.complete ? 'BOARD COMPLETE'
    : ex.mode === 'full_game' ? `FULL GAME · ${ex.move_history?.length ?? 0} PLIES`
    : ex.guided_start ? 'GUIDED EXAMPLE'
    : tierState ? `POSITION ${Math.min(tierState.required, tierState.solved + 1)} OF ${tierState.required}` : stage.title.toUpperCase();
  const title = ex.complete ? 'Take this idea with you.' : teaching ? step?.title || 'Preparing the lesson' : ex.reflection ? `What does ${ex.reflection.san} prepare?`
    : ex.pattern ? `Find ${ex.pattern.toLowerCase()} in one move.` : ex.mode === 'full_game' ? 'Play the game. Find the idea.' : ex.achieved ? 'Secure the result.' : 'Find the idea on this board.';
  const text = ex.complete ? ex.feedback : teaching ? step?.text || 'Return to your skills and reopen this lesson.' : ex.reflection ? ex.reflection.response || ex.reflection.reason
    : ex.feedback || (ex.mode === 'full_game' ? 'A complete game from the starting position. Play normally and use the skill when the chance appears.' : session.definition.tagline);

  function send(question = input) {
    if (busy || !question.trim() || !canChat) return;
    onAction(teaching ? 'lesson_chat' : 'chat', question.trim());
    if (question === input) setInput('');
  }
  function submitReflection() {
    if (busy || !reflectionIntent) return;
    const intent = reflectionIntent === 'unsure' ? "I'm not sure what I was trying to achieve." : `I was trying to ${reflectionIntent}.`;
    onAction('reflect', `${intent}${reflectionDetail.trim() ? ` ${reflectionDetail.trim()}` : ''}`);
  }
  const chips: [string, () => void][] = !canChat ? [] : teaching
    ? [['Explain it more simply', () => send('Explain this step more simply.')], ['Why does this work?', () => send('Why does this work?')]]
    : [['What should I look for?', () => send('What should I look for in this position?')], ['Remind me of the idea', () => send(`Remind me of the idea behind ${session.definition.name.toLowerCase()}.`)]];

  return <main className={`lx-studio${chatOpen ? '' : ' is-chat-closed'}`}>
    <header className="lx-studio-top">
      <button className="lx-pill-btn" onClick={onExit} disabled={!!busy}>
        <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5M11 6l-6 6 6 6" /></svg>
        <span><small>{improve ? 'IMPROVE' : session.definition.group?.toUpperCase() ?? 'LEARN'}</small>{improve ? improve.name : session.definition.name}</span>
      </button>
      {improve && journey ? <ImproveTimeline journey={journey} session={session} /> : <StudioTimeline session={session} />}
      <div className="lx-studio-top-right">
        {isReview && <span className="lx-review-chip">{session.review_mode === 'remediation' ? 'FROM YOUR GAMES' : session.review_mode === 'quick' ? 'QUICK REFRESH' : 'FULL REVIEW'}</span>}
        <button className="lx-pill-btn" onClick={onExit} disabled={!!busy}>Save &amp; exit</button>
      </div>
    </header>

    <div className="lx-studio-main">
      <section className="lx-stage" aria-label="Practice board">
        <div className="lx-stage-board">
          <PracticeBoard environment="studio" teachingView fen={boardFen} color={ex.player_color} selected={selected} targets={targets}
            disabled={!canPlay || !!promotion || replay !== null} rings={frame ? [] : step?.rings || ex.rings} arrows={frame ? undefined : step?.arrows}
            previewMove={frame || ex.reflection || step?.move} lastMove={frame || step?.move || (teaching ? undefined : ex.last_move)} marker={ex.reflection?.to} onSquare={onSquare} />
        </div>

        {frame ? <article className="lx-task" aria-live="polite">
          <span className="lx-kicker lx-kicker-amber">WHY IT WORKS · MOVE {replay! + 1} OF {frames.length}</span>
          <h1>{frame.san}</h1>
          <p>{frame.note}</p>
          {replay === frames.length - 1 && ex.explain?.summary && <p className="lx-task-note lx-task-verdict">{ex.explain.summary}</p>}
          <ol className="lx-replay-moves" aria-label="Moves in this line">{frames.map((f, i) => <li key={i}>
            <button className={`${i === replay ? 'is-on' : ''} is-${f.by}`} aria-current={i === replay ? 'step' : undefined} onClick={() => setReplay(i)}>{f.san}</button></li>)}</ol>
        </article> : <article className="lx-task" aria-live="polite">
          <span className="lx-kicker lx-kicker-amber">{eyebrow}</span>
          <h1>{title}</h1>
          <p>{text}</p>
          {teaching && lesson?.index === 3 && !lesson.passed && <div className="lx-task-choices" role="group" aria-label="Understanding check">
            {lesson.choices.map(c => <button key={c.id} disabled={!!busy} onClick={() => onAction('lesson_answer', c.id)}>{c.text}</button>)}</div>}
          {teaching && lesson?.feedback && <p className="lx-task-note" role="status">{lesson.feedback}</p>}
          {ex.complete && <p className="lx-task-note">{session.habit}</p>}
          {!teaching && progress && ex.complete && <ul className="lx-task-reqs">{progress.items.map(item => <li key={item.key}><span>{item.label}</span><strong>{item.completed} / {item.required}</strong></li>)}</ul>}
          {!teaching && !ex.complete && <span className="lx-task-side"><i className={ex.player_color === 'w' ? 'is-white' : 'is-black'} aria-hidden="true" />You play {ex.player_color === 'w' ? 'White' : 'Black'}</span>}
        </article>}

        {result && replay === null && <div className={`lx-result is-${result.tone}`} role="status">
          <span className="lx-result-icon" aria-hidden="true">{result.tone === 'success'
            ? <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3"><path d="M5 12l5 5 9-10" /></svg>
            : result.tone === 'miss' ? <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M3 12a9 9 0 1 0 3-6.7" /><path d="M3 4v5h5" /></svg>
            : <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M12 8v5M12 16.5v.5" /><circle cx="12" cy="12" r="9" /></svg>}</span>
          <div><strong>{result.title}</strong><span>{result.text}</span></div>
          {frames.length > 0 && <button className="lx-result-why" onClick={() => setReplay(0)}>See why it works</button>}
        </div>}

        {busy && <div className="lx-stage-busy" role="status"><span className="lx-spinner" aria-hidden="true" />{busy}…</div>}
        {error && <div className="lx-stage-error" role="alert">{error}{lesson?.passed && <button disabled={!!busy} onClick={() => onAction('practice')}>Retry opening practice</button>}</div>}

        {reflectionPending && <section className="lx-reflect" role="dialog" aria-modal="false" aria-labelledby="lx-reflect-title" aria-describedby="lx-reflect-desc">
          <span className="lx-kicker lx-kicker-amber">PAUSE &amp; REFLECT</span>
          <h2 id="lx-reflect-title">What were you trying to do with {ex.reflection?.san}?</h2>
          <p id="lx-reflect-desc">Choose your motive and add a short explanation if you like. Explaining your idea is not a move hint.</p>
          <div className="lx-reflect-options" role="group" aria-label="Your motive">{MOTIVES.map(([value, label]) =>
            <button type="button" key={value} className={reflectionIntent === value ? 'is-on' : ''} aria-pressed={reflectionIntent === value} disabled={!!busy} onClick={() => setReflectionIntent(value)}>{label}</button>)}</div>
          <label htmlFor="lx-reflect-detail">Explain your idea <span>(optional)</span></label>
          <textarea id="lx-reflect-detail" maxLength={1000} value={reflectionDetail} onChange={e => setReflectionDetail(e.target.value)} placeholder="What did you expect to happen next?" />
          <div className="lx-row">
            <button type="button" className="lx-btn lx-btn-white" disabled={!!busy || !reflectionIntent} onClick={submitReflection}>Discuss my move</button>
            <button type="button" className="lx-btn lx-btn-ghost" disabled={!!busy} onClick={() => onAction('retry')}>Undo without explaining</button>
          </div>
        </section>}

        <div className="lx-dock">
          {replay !== null ? <div className="lx-toolbar" role="toolbar" aria-label="Replay controls">
            <button className="lx-tool" disabled={replay === 0} onClick={() => setReplay(replay - 1)}>← Previous</button>
            <span className="lx-toolbar-label">{replay + 1} / {frames.length}</span>
            {replay < frames.length - 1 ? <button className="lx-tool is-primary" onClick={() => setReplay(replay + 1)}>Next move →</button>
              : <button className="lx-tool is-primary" onClick={() => setReplay(null)}>Done</button>}
            <span className="lx-toolbar-sep" aria-hidden="true" />
            <button className="lx-tool is-muted" onClick={() => setReplay(null)}>Close replay</button>
          </div> : promotion ? <div className="lx-toolbar" role="dialog" aria-modal="true" aria-label="Choose promotion">
            <span className="lx-toolbar-label">Promote to</span>
            {['q', 'r', 'b', 'n'].map((p, i) => <button key={p} className="lx-tool" onClick={() => onMove(promotion.from, promotion.to, p)}>{['Queen', 'Rook', 'Bishop', 'Knight'][i]}</button>)}
            <button className="lx-tool is-muted" onClick={onCancelPromotion}>Cancel</button>
          </div> : <div className="lx-toolbar" role="toolbar" aria-label="Board controls">
            {finishReview ? <button className="lx-tool is-primary" onClick={onExit}>Finish review</button>
              : ex.complete ? <button className="lx-tool is-primary is-next" disabled={!!busy} onClick={() => onAction('next')}>{progress?.ready && session.level < 4 && nextStage ? `Continue to ${nextStage}` : 'Next position'} →</button>
              : teaching ? <>
                <button className="lx-tool" disabled={!!busy || lesson?.passed || !lesson?.index} onClick={() => onAction('lesson_back')}>← Back</button>
                <button className="lx-tool" disabled={!!busy} onClick={() => onAction('lesson_reset')}>↺ Replay</button>
                {lesson && lesson.index < 3 && <button className="lx-tool is-primary" disabled={!!busy} onClick={() => onAction('lesson_next')}>{lesson.index === 0 ? 'Show the move' : lesson.index === 1 ? 'Why does it work?' : 'Check my understanding'} →</button>}
              </>
              : ex.reflection ? <button className="lx-tool is-primary" disabled={!!busy} onClick={() => onAction('retry')}>Return the piece and try again</button>
              : <>
                <button className="lx-tool is-hint" disabled={!!busy} onClick={() => onAction('hint')}>
                  <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z" /></svg>Clue{ex.nudges ? ` · ${ex.nudges} given` : ''}</button>
                <button className="lx-tool" aria-expanded={typing} onClick={() => setTyping(v => !v)}>Type a move</button>
                <span className="lx-toolbar-sep" aria-hidden="true" />
                <button className="lx-tool is-muted" disabled={!!busy} onClick={() => onAction('end')}>{ex.pattern ? 'Skip position (no credit)' : ex.mode === 'full_game' ? 'End game' : 'End attempt'}</button>
              </>}
          </div>}
          {typing && canChat && !teaching && replay === null && <form className="lx-typemove" onSubmit={e => { e.preventDefault(); try { const m = new Chess(ex.fen).move(move); onMove(m.from, m.to, m.promotion); setMoveError(''); setTyping(false); } catch { setMoveError('Enter a legal move, such as Nf3 or e2e4.'); } }}>
            <label htmlFor="lx-move">Your move</label>
            <input id="lx-move" value={move} autoFocus onChange={e => setMove(e.target.value)} disabled={!canPlay || !!promotion} placeholder="Nf3" />
            <button className="lx-btn lx-btn-light" disabled={!canPlay || !!promotion || !move.trim()}>Play</button>
            {moveError && <p role="alert">{moveError}</p>}
          </form>}
        </div>
      </section>

      {chatOpen ? <aside className="lx-chat" aria-label="Coach chat">
        <div className="lx-chat-head">
          <span className="lx-avatar" aria-hidden="true"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 1V5a2 2 0 0 0-3-1z" /><path d="M15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 1" /></svg></span>
          <div><strong>Aura</strong><small><i aria-hidden="true" />{teaching ? 'Explaining the lesson' : ex.complete ? 'Reviewing your board' : 'Watching this position'}</small></div>
          <button className="lx-icon-btn" aria-label="Minimise coach chat" onClick={() => setChatOpen(false)}><svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14" /></svg></button>
        </div>
        <div className="lx-chat-log" ref={log} role="log" aria-label="Conversation with Aura" aria-live="polite">
          {improve && fix?.evidence && <div className="lx-msg"><span>In your game{fix.evidence.move_number ? ` (move ${fix.evidence.move_number})` : ''}{fix.evidence.player_move ? ` you played ${fix.evidence.player_move}` : ''}{fix.evidence.best_move ? `, and ${fix.evidence.best_move} was stronger` : ''}. This board trains the same pattern on a fresh position.</span></div>}
          <div className="lx-msg"><span>{session.habit}</span></div>
          {ex.messages.map((m, i) => <div key={i} className={`lx-msg${m.role === 'user' ? ' is-me' : ''}`}><span>{m.content}</span></div>)}
          {busy && <div className="lx-msg is-typing" aria-hidden="true"><span><i /><i /><i /></span></div>}
        </div>
        <div className="lx-chat-foot">
          {chips.length > 0 && <div className="lx-chat-chips">{chips.map(([label, run]) => <button key={label} disabled={!!busy} onClick={run}>{label}</button>)}</div>}
          {canChat ? <form className="lx-composer" onSubmit={e => { e.preventDefault(); send(); }}>
            <label htmlFor="lx-ask" className="lx-sr">Ask Aura about this board</label>
            <textarea id="lx-ask" rows={1} maxLength={2000} value={input} placeholder="Ask about this position…" onChange={e => setInput(e.target.value)}
              onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} />
            <button aria-label="Send message to Aura" disabled={!!busy || !input.trim()}><svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2"><path d="M5 12h14M13 6l6 6-6 6" /></svg></button>
          </form> : <p className="lx-chat-note">{ex.reflection ? 'Answer the reflection on the board to continue the conversation.' : 'Start the next board to keep chatting.'}</p>}
          {canChat && !teaching && <p className="lx-chat-note">Questions, clues and checking your own ideas are free. The board only becomes guided practice if you ask Aura to show you the move.</p>}
        </div>
      </aside> : <button className="lx-chat-fab" onClick={() => setChatOpen(true)}>
        <span className="lx-avatar" aria-hidden="true"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M4 5h16v11H8l-4 4z" /></svg></span>
        Ask Aura{ex.messages.length ? ` · ${ex.messages.length}` : ''}
      </button>}
    </div>
  </main>;
}
