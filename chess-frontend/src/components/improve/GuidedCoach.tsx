import { useState } from 'react';
import type { TrainingSession } from '../../services/improve-api';

interface Props { session: TrainingSession; busy: boolean; guide: (action: string, answer?: string) => void; reflect: (intent: string, explanation?: string) => void }
export function GuidedCoach({ session, busy, guide, reflect }: Props) {
  const [explanation, setExplanation] = useState('');
  const coach = session.exercise.coaching;
  const reflection = session.exercise.reflection;
  if (!coach) return null;
  if (session.exercise.mode === 'full_game' && !reflection) return <section className="guided-coach" aria-label="Full game coach">
    <p className="improve-eyebrow">PROVE · FULL GAME</p>
    <h2>Find the moment yourself.</h2>
    <p>Play naturally from the standard starting position. Aura is matched to your strength and quietly favours sound continuations where this skill can appear.</p>
    <p><small>{session.weakness.habit}</small></p>
  </section>;
  const labels = ['Understand', 'Piece', 'Candidates', 'Targets', 'Calculate', 'Demonstrate'];
  return <section className="guided-coach" aria-label="Step by step coach" aria-live="polite">
    <p className="improve-eyebrow">{session.learning.status} · THIS SKILL</p>
    {reflection ? <>
      <h2>Your idea: {reflection.san}</h2>
      <p>The orange marker on {reflection.to} connects this conversation to your move. The opponent is paused.</p>
      {reflection.response ? <>
        <p className="coach-explanation">{reflection.response}</p>
        <button className="improve-primary" disabled={busy} onClick={() => reflect('retry')}>Return the piece and try again</button>
        <small>After returning, use {reflection.help === 'basics' ? 'How this piece moves' : reflection.help === 'safety' ? 'Check piece safety' : 'Next clue'} below for help.</small>
      </> : <>
        <h3>What were you expecting after this move?</h3>
        <div className="coach-choices">{[['attack','Attack something'],['defend','Defend a piece'],['threat','Create a threat'],['improve','Improve my piece'],['unsure','I was not sure']].map(([value,label]) => <button key={value} disabled={busy} onClick={() => reflect(value)}>{label}</button>)}</div>
        <form onSubmit={e => { e.preventDefault(); reflect('explain', explanation); setExplanation(''); }}>
          <label htmlFor="move-reason">Or explain what you hoped would happen</label>
          <textarea id="move-reason" maxLength={2000} value={explanation} onChange={e => setExplanation(e.target.value)} disabled={busy} />
          <button disabled={busy || !explanation.trim()}>Discuss my idea</button>
        </form>
        <button disabled={busy} onClick={() => reflect('undo')}>Accidental move — undo</button>
      </>}
    </> : <>
      <h2>{coach.phase === 'intro' ? 'Let’s learn this together' : coach.phase === 'demo' ? 'Watch the idea, then try it' : coach.phase === 'basics' ? 'A small step first' : 'Your next step'}</h2>
      <p>{coach.text || session.mission}</p>
      {coach.phase === 'intro' && <><p>First watch an example on this board. Then replay it yourself. A different position will check what you learned.</p><button className="improve-primary" disabled={busy} onClick={() => guide('demo')}>Watch a worked example</button></>}
      {coach.phase === 'demo' && <>
        {(coach.demo_index ?? 0) + 1 < (coach.demo_frames?.length ?? 0) && <button disabled={busy} onClick={() => guide('demo_next')}>{coach.demo_index === 0 ? 'Watch the opponent’s reply' : 'Watch your follow-up'}</button>}
        <button className="improve-primary" disabled={busy} onClick={() => guide('replay')}>Reset the board — let me try</button>
      </>}
      {coach.phase === 'basics' && coach.lesson && <>
        <h3>{coach.lesson.question}</h3>
        {!['movement','targets'].includes(coach.lesson.topic) && <div className="coach-choices">{(coach.lesson.topic === 'values' ? ['knight', 'rook', 'queen'] : ['yes', 'no']).map(answer => <button key={answer} disabled={busy} onClick={() => guide('answer', answer)}>{answer}</button>)}</div>}
        {coach.lesson.passed && <button className="improve-primary" disabled={busy} onClick={() => guide(coach.needs_demo ? 'demo' : 'ready')}>{coach.needs_demo ? 'Now watch the example' : 'Back to the mission'}</button>}
        {!coach.lesson.passed && <button disabled={busy} onClick={() => guide(coach.needs_demo ? 'demo' : 'ready')}>{coach.needs_demo ? 'Watch the example instead' : 'Return to practice'}</button>}
      </>}
      {coach.phase === 'practice' && <>
        {coach.suggested_lesson && <button disabled={busy} onClick={() => guide(coach.suggested_lesson!)}>Recommended help: {coach.suggested_lesson === 'basics' ? 'piece movement' : coach.suggested_lesson === 'safety' ? 'destination safety' : 'a starting clue'}</button>}
        <ol className="coach-ladder" aria-label="Help progression">{labels.map((label,i) => <li className={coach.level === i+1 ? 'active' : ''} key={label}>{label}</li>)}</ol>
        <button className="improve-primary" disabled={busy} onClick={() => guide('hint')}>{coach.level === 0 ? 'Show me how to start' : coach.level >= 5 ? 'Demonstrate the move' : 'Next clue'}</button>
        <p><small>You can try a move at any time. Help is recorded as guided practice, so it will never inflate your independent progress.</small></p>
        {(session.exercise.attempts >= 2 || session.exercise.hints >= 3) && <button disabled={busy} onClick={() => guide('simpler')}>Try a simpler, fresh position</button>}
      </>}
      {coach.phase !== 'demo' && <div className="coach-basics"><small>NEED A FOUNDATION?</small><button disabled={busy} onClick={() => guide('basics')}>How this piece moves</button><button disabled={busy} onClick={() => guide('values')}>Understand piece values</button><button disabled={busy} onClick={() => guide('safety')}>Check piece safety</button>{session.weakness.practice_family === 'fork' && <button disabled={busy} onClick={() => guide('targets')}>Recognize two targets</button>}</div>}
    </>}
  </section>;
}
