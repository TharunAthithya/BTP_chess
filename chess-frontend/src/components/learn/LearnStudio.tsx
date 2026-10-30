import { useEffect, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import { PracticeBoard } from '../improve/PracticeBoard';
import type { LearnSession } from '../../services/learn-api';
import './LearnStudio.css';

const stages = ['See the idea', 'Spot the pattern', 'Build the plan', 'Use it in play'];
type Props = {
  session: LearnSession; busy: string; error: string; selected: string | null; targets: string[];
  promotion: { from: string; to: string } | null; canPlay: boolean;
  onSquare: (square: string) => void; onMove: (from: string, to: string, promotion?: string) => void;
  onCancelPromotion: () => void; onAction: (action: string, answer?: string) => void; onExit: () => void;
};

export function LearnStudio({ session, busy, error, selected, targets, promotion, canPlay, onSquare, onMove, onCancelPromotion, onAction, onExit }: Props) {
  const ex = session.exercise;
  const lesson = ex.lesson;
  const teaching = ex.phase === 'demo';
  const step = lesson?.steps[lesson.index];
  const [input, setInput] = useState('');
  const [move, setMove] = useState('');
  const [moveError, setMoveError] = useState('');
  const [showDetails, setShowDetails] = useState(false);
  const advancing = useRef('');
  const conversation = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!teaching || !lesson?.passed || busy || error || advancing.current === ex.id) return;
    const timer = window.setTimeout(() => { advancing.current = ex.id; onAction('practice'); }, 1100);
    return () => window.clearTimeout(timer);
  }, [teaching, lesson?.passed, busy, error, ex.id, onAction]);
  useEffect(() => { setMove(''); setMoveError(''); }, [ex.fen, ex.id]);
  useEffect(() => {
    const node = conversation.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [ex.messages.length]);

  const progress = session.stage_progress;
  const percent = teaching ? lesson?.passed ? 100 : (lesson?.index ?? 0) / 4 * 100 : progress?.percent ?? (ex.complete ? 100 : 0);
  const next = teaching ? 'Spot the pattern' : stages[session.level] || 'Keep practising';
  const progressText = teaching
    ? lesson?.passed ? 'Lesson complete. Opening Spot the pattern practice.' : `${lesson?.index ?? 0} of 4 steps completed. Finish the explanation and understanding check to start Spot the pattern practice.`
    : progress ? `${progress.summary} ${progress.detail}` : 'Apply this skill in a full game. There is no percentage target; reflect on the opportunities afterward.';
  const boardFen = ex.reflection?.preview_fen || step?.fen || ex.fen;
  function send() {
    if (busy || !input.trim()) return;
    onAction(teaching ? 'lesson_chat' : ex.reflection ? 'reflect' : 'chat', input.trim());
    setInput('');
  }
  return <main className="learn-studio">
    <section className="studio-board-area" aria-label="Lesson board">
      <nav className="studio-nav"><button onClick={onExit} disabled={!!busy}>← All skills</button><a href="#learn">AURA / LEARN</a></nav>
      <div className="studio-board"><PracticeBoard teachingView fen={boardFen} color={ex.player_color} selected={selected} targets={targets}
        disabled={!canPlay || !!promotion} rings={step?.rings || ex.rings} arrows={step?.arrows}
        previewMove={ex.reflection || step?.move} lastMove={step?.move || (teaching ? undefined : ex.last_move)} marker={ex.reflection?.to} onSquare={onSquare} /></div>
      <div className="studio-progress-wrap">
        <button className="studio-progress" aria-label="Show learning progress" aria-describedby="studio-progress-details" aria-expanded={showDetails}
          onClick={() => setShowDetails(v => !v)} onBlur={() => setShowDetails(false)} onKeyDown={e => { if (e.key === 'Escape') setShowDetails(false); }}>
          <span className="studio-progress-track" role="progressbar" aria-label={teaching ? 'Lesson progress' : 'Stage progress'} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent} aria-valuetext={progressText}><span style={{ width: `${percent}%` }} /></span>
          <span className="studio-next">→ <span>Next: {next}</span></span>
        </button>
        <div id="studio-progress-details" role="tooltip" className={`studio-progress-details ${showDetails ? 'is-open' : ''}`}>{progressText}</div>
      </div>
    </section>

    <aside className="studio-panel" aria-label="Aura teaching and chat">
      <header className="studio-heading"><p>{session.definition.name}</p><h1>{stages[session.level - 1]}</h1><span>{teaching ? `Step ${(lesson?.index ?? 0) + 1} of 4 · ${step?.title || 'Preparing lesson'}` : ex.complete ? 'Practice reflection' : `You play ${ex.player_color === 'w' ? 'White' : 'Black'}${ex.reflection ? ' · Consider your move' : ''}`}</span></header>
      <div className="studio-conversation" ref={conversation}>
        <section className="studio-explanation" aria-live="polite"><span className="studio-speaker">AURA</span>
          <h2>{ex.complete ? 'Take this idea with you.' : teaching ? step?.title || 'Lesson unavailable' : ex.reflection ? `What does ${ex.reflection.san} prepare?` : ex.pattern ? `Find ${ex.pattern.toLowerCase()} in one move.` : ex.achieved ? 'Secure the result.' : 'Find the idea on this board.'}</h2>
          <p>{ex.complete ? ex.feedback : teaching ? step?.text || 'Return to all skills and reopen this lesson.' : ex.reflection ? ex.reflection.response || ex.reflection.reason : ex.feedback || (ex.pattern ? 'Play a move that leaves the opposing king in check with no legal escape. The count updates as soon as that move is completed.' : session.definition.tagline)}</p>
          {teaching && lesson?.index === 3 && !lesson.passed && <div className="studio-choices" aria-label="Understanding check">{lesson.choices.map(c => <button key={c.id} disabled={!!busy} onClick={() => onAction('lesson_answer', c.id)}>{c.text}</button>)}</div>}
          {teaching && lesson?.feedback && <p className="studio-note" role="status">{lesson.feedback}</p>}
          {ex.complete && <p className="studio-note">{session.habit}</p>}
          {!teaching && progress && <details className="studio-requirements" open={ex.complete || undefined}><summary>{progress.ready ? 'Stage complete' : progress.summary}</summary><ul>{progress.items.map(item => <li key={item.key}><span>{item.label}</span><strong>{item.completed} / {item.required}</strong></li>)}</ul><p>{progress.detail}</p></details>}
        </section>
        <div className="studio-chat-history" role="log" aria-label="Conversation with Aura" aria-live="polite">{ex.messages.map((m, i) => <article key={i} className={m.role === 'user' ? 'studio-user-message' : ''}><span className="studio-speaker">{m.role === 'user' ? 'YOU' : 'AURA'}</span><p>{m.content}</p></article>)}</div>
      </div>
      <div className="studio-bottom">
        {error && <div className="studio-error" role="alert">{error}{lesson?.passed && <button disabled={!!busy} onClick={() => onAction('practice')}>Retry opening practice</button>}</div>}
        {busy && <p className="studio-busy" role="status">{busy}…</p>}
        {promotion && <div className="studio-choices" role="dialog" aria-modal="true" aria-label="Choose promotion">{['q','r','b','n'].map((p, i) => <button key={p} onClick={() => onMove(promotion.from, promotion.to, p)}>{['Queen','Rook','Bishop','Knight'][i]}</button>)}<button onClick={onCancelPromotion}>Cancel</button></div>}
        <div className="studio-actions">
          {ex.complete ? <button className="studio-primary" disabled={!!busy} onClick={() => onAction('next')}>{progress?.ready && session.level < 4 ? `Continue to ${next}` : 'Try a fresh position'} →</button>
          : teaching ? <><button disabled={!!busy || lesson?.passed || !lesson?.index} onClick={() => onAction('lesson_back')}>← Back</button><button disabled={!!busy} onClick={() => onAction('lesson_reset')}>↺ Replay</button>{lesson && lesson.index < 3 && <button className="studio-primary" disabled={!!busy} onClick={() => onAction('lesson_next')}>{lesson.index === 0 ? 'Show the move' : lesson.index === 1 ? 'Why does it work?' : 'Check my understanding'} →</button>}</>
          : ex.reflection ? <button className="studio-primary" disabled={!!busy} onClick={() => onAction('retry')}>Return the piece and try again</button>
          : <><button disabled={!!busy} onClick={() => onAction('hint')}>Give me a clue</button><button disabled={!!busy} onClick={() => onAction('end')}>{ex.pattern ? 'Skip position (no credit)' : 'End attempt'}</button></>}
        </div>
        {!teaching && !ex.complete && !ex.reflection && <details className="studio-type-move"><summary>Type a move instead</summary><form onSubmit={e => { e.preventDefault(); try { const m = new Chess(ex.fen).move(move); onMove(m.from, m.to, m.promotion); setMoveError(''); } catch { setMoveError('Enter a legal move, such as Nf3 or e2e4.'); } }}><label htmlFor="studio-move">Your move</label><input id="studio-move" value={move} onChange={e => setMove(e.target.value)} disabled={!canPlay || !!promotion} /><button disabled={!canPlay || !!promotion || !move.trim()}>Play</button></form>{moveError && <p role="alert">{moveError}</p>}</details>}
        {!ex.complete && <form className="studio-composer" onSubmit={e => { e.preventDefault(); send(); }}><label htmlFor="studio-question">{ex.reflection ? 'Tell Aura your plan' : 'Ask Aura about this board'}</label>{!teaching && !ex.reflection && <p className="studio-note">{session.definition.key === 'mate' && session.level === 2 ? 'Aura can help you find a legal move. Completing the checkmate still counts toward this stage.' : 'Aura can give you a legal move from this position. Asking for help makes this attempt practice; solve a fresh position without help for stage credit.'}</p>}<div><textarea id="studio-question" maxLength={2000} value={input} placeholder="Ask about this position…" onChange={e => setInput(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }} /><button disabled={!!busy || !input.trim()} aria-label="Send message to Aura">Send ↑</button></div></form>}
      </div>
    </aside>
  </main>;
}
