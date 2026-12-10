import { useState } from 'react';
import type { Journey } from '../../services/improve-api';
import type { LearnSession } from '../../services/learn-api';

type State = 'done' | 'current' | 'now' | 'open' | 'locked' | 'todo';
type Item = { id: string; kind: 'stage' | 'dot' | 'finish'; state: State; no?: number; label: string; kicker: string; title: string; body: string; done?: string };

/** Checkpoint line for fixing one weakness: Understand, Practise (fresh boards), Prove (real games), Fixed. */
export function ImproveTimeline({ journey, session }: { journey: Journey; session: LearnSession }) {
  const [hover, setHover] = useState<string | null>(null);
  const j = journey;
  const ex = session.exercise;
  const watching = j.status === 'watching', fixed = j.status === 'fixed';
  const practiseDone = watching || fixed;
  const items: Item[] = [];

  const understandState: State = j.understand.done ? 'done' : 'current';
  items.push({ id: 'u', kind: 'stage', no: 1, state: understandState, label: `Understand, ${j.understand.done ? 'done' : 'in progress'}`,
    kicker: j.understand.skipped ? 'UNDERSTAND · SKIPPED' : j.understand.done ? 'UNDERSTAND · DONE' : 'UNDERSTAND · YOU ARE HERE',
    title: 'Understand the idea',
    body: j.understand.skipped ? 'You already earned "Learn the idea" for this skill in Learn, so the lesson is skipped.'
      : j.understand.done ? 'You passed the guided lesson.'
      : `The same guided lesson as in Learn.${ex.phase === 'demo' && ex.lesson ? ` You are on step ${ex.lesson.index + 1} of 4.` : ''}`,
    done: 'you finish the guided lesson (or have already learned this skill in Learn).' });

  items.push({ id: 'p', kind: 'stage', no: 2, state: practiseDone ? 'done' : j.understand.done ? 'current' : 'locked',
    label: `Practise, ${practiseDone ? 'done' : j.understand.done ? 'in progress' : 'locked'}`,
    kicker: practiseDone ? 'PRACTISE · DONE' : j.understand.done ? 'PRACTISE · YOU ARE HERE' : 'PRACTISE · AFTER THE LESSON',
    title: 'Practise on fresh boards',
    body: `${j.practise.solved} of ${j.practise.required} solved on your own${j.practise.assisted ? `, ${j.practise.assisted} with help` : ''} since this pattern was ${j.relapses ? 'last seen in a game' : 'found'}.`,
    done: `you solve ${j.practise.required} fresh boards without Aura showing you the move. Questions and clues are free.` });
  for (let k = 0; k < j.practise.required; k++) {
    const solved = practiseDone || k < j.practise.solved;
    const now = !practiseDone && j.understand.done && k === j.practise.solved && ex.phase === 'practice' && !ex.complete;
    items.push({ id: `p${k}`, kind: 'dot', state: solved ? 'done' : now ? 'now' : 'todo', label: `Practice board ${k + 1}: ${solved ? 'solved' : now ? 'current' : 'to come'}`,
      kicker: `BOARD ${k + 1} OF ${j.practise.required} · ${solved ? 'SOLVED ON YOUR OWN' : now ? 'ON THE BOARD' : 'TO COME'}`, title: 'Fresh practice board',
      body: solved ? 'Solved on your own.' : now ? 'Find the move yourself to count it. Clues are free.' : 'A new engine-checked position with this pattern.' });
  }

  items.push({ id: 'g', kind: 'stage', no: 3, state: fixed ? 'done' : watching ? 'current' : 'locked', label: `Prove in your games, ${fixed ? 'done' : watching ? 'watching' : 'locked'}`,
    kicker: fixed ? 'PROVE · DONE' : watching ? 'PROVE · WATCHING YOUR GAMES' : 'PROVE · AFTER PRACTICE', title: 'Prove it in your games',
    body: watching || fixed ? `${j.prove.games_checked} game${j.prove.games_checked === 1 ? '' : 's'} checked since practice. The chance appeared ${j.prove.opportunities_seen} time${j.prove.opportunities_seen === 1 ? '' : 's'}.`
      : 'Nothing special to play: Chess Brain checks your normal games once practice is done.',
    done: `the chance appears in ${j.prove.required} of your games and you take it. Missing it after practice sends the pattern back to training.` });
  for (let k = 0; k < j.prove.required; k++) {
    const taken = fixed || k < j.prove.taken;
    items.push({ id: `g${k}`, kind: 'dot', state: taken ? 'done' : 'todo', label: `Game ${k + 1}: ${taken ? 'chance taken' : 'waiting'}`,
      kicker: `GAME ${k + 1} OF ${j.prove.required} · ${taken ? 'CHANCE TAKEN' : 'WAITING'}`, title: 'A real game',
      body: taken ? 'The pattern came up in your game and you played it.' : 'Waiting for the pattern to appear in one of your games.' });
  }
  items.push({ id: 'f', kind: 'finish', state: fixed ? 'done' : 'locked', label: fixed ? 'Fixed' : 'Fixed, not yet',
    kicker: fixed ? 'FIXED' : 'THE FINISH LINE', title: 'Pattern fixed',
    body: fixed ? 'Taken in your games after practice. It returns to your plan only if you miss it again.' : 'Practise, then take the chance in your real games.' });

  const pos = (i: number) => `${(i / (items.length - 1)) * 100}%`;
  const lastDone = items.reduce((acc, it, i) => it.state === 'done' ? i : acc, -1);
  const nowIndex = items.findIndex(it => it.state === 'now' || it.state === 'current');
  const active = items.find(it => it.id === hover);
  const ai = active ? items.indexOf(active) : -1;
  const shift = ai / (items.length - 1) < .15 ? '-12%' : ai / (items.length - 1) > .85 ? '-88%' : '-50%';
  const labels: [string, string, boolean][] = [['u', 'UNDERSTAND', j.phase === 'understand'], ['p', 'PRACTISE', j.phase === 'practise'], ['g', 'PROVE', j.phase === 'prove']];

  return <nav className="lx-timeline" aria-label="Fix journey">
    <div className="lx-tl-track" aria-hidden="true">
      {lastDone >= 0 && <span className="lx-tl-done" style={{ width: pos(lastDone) }} />}
      {nowIndex > lastDone && <span className="lx-tl-now" style={{ left: pos(Math.max(lastDone, 0)), width: `calc(${pos(nowIndex)} - ${pos(Math.max(lastDone, 0))})` }} />}
    </div>
    {items.map((it, i) => <button key={it.id} type="button" className={`lx-cp is-${it.kind} is-${it.state}`} style={{ left: pos(i) }} aria-label={it.label}
      aria-describedby={hover === it.id ? 'ix-tl-tip' : undefined}
      onMouseEnter={() => setHover(it.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(it.id)} onBlur={() => setHover(null)}>
      {it.kind === 'stage' && (it.state === 'done' ? <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="3"><path d="M5 12l5 5 9-10" /></svg>
        : it.state === 'locked' ? <svg width="13" height="13" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
        : it.no)}
      {it.kind === 'finish' && <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 21V4M5 4h11l-2 4 2 4H5" /></svg>}
    </button>)}
    {labels.map(([id, text, current]) => {
      // Centre each label under its stage and the checkpoints that belong to it.
      const first = items.findIndex(it => it.id === id);
      let last = first;
      while (items[last + 1]?.kind === 'dot') last++;
      return <span key={id} className={`lx-tl-label${current ? ' is-current' : ''}`} style={{ left: `${((first + last) / 2 / (items.length - 1)) * 100}%` }} aria-hidden="true">{text}</span>;
    })}
    {active && <div id="ix-tl-tip" role="tooltip" className="lx-tl-tip" style={{ left: pos(ai), transform: `translateX(${shift})` }}>
      <span className={`lx-kicker${active.state === 'current' || active.state === 'now' ? ' lx-kicker-amber' : ''}`}>{active.kicker}</span>
      <strong>{active.title}</strong>
      <p>{active.body}</p>
      {active.done && <p className="lx-done"><strong>Done when</strong> {active.done}</p>}
    </div>}
  </nav>;
}
