import { useState } from 'react';
import type { LearnSession } from '../../services/learn-api';
import { STAGES } from './learnModel';

type Item = {
  id: string; kind: 'stage' | 'dot' | 'finish'; state: 'done' | 'current' | 'now' | 'open' | 'locked' | 'todo';
  label: string; tipKicker: string; tipTitle: string; tipBody: string; tipDone?: string; stageNo?: number;
};

/** Checkpoint line for the whole skill: each stage, every credited position inside it, and mastery at the end. */
export function StudioTimeline({ session }: { session: LearnSession }) {
  const [hover, setHover] = useState<string | null>(null);
  const tiers = session.tiers ?? [];
  const current = session.tier ?? 1;
  const ex = session.exercise;
  const teaching = ex.phase === 'demo';
  const items: Item[] = [];

  tiers.forEach((t, i) => {
    const stage = STAGES[i];
    const isCurrent = !t.completed && t.tier === current;
    const lesson = t.tier === 1 && isCurrent && teaching && ex.lesson ? ` You are on lesson step ${ex.lesson.index + 1} of 4.` : '';
    items.push({
      id: `s${t.tier}`, kind: 'stage', stageNo: t.tier,
      state: t.completed ? 'done' : isCurrent ? 'current' : t.unlocked ? 'open' : 'locked',
      label: `Stage ${t.tier}, ${stage.title}, ${t.completed ? 'completed' : isCurrent ? 'in progress' : 'locked'}`,
      tipKicker: `STAGE ${t.tier} · ${t.completed ? 'COMPLETED' : isCurrent ? 'YOU ARE HERE' : t.unlocked ? 'UNLOCKED' : 'LOCKED'}`,
      tipTitle: `${stage.title} · ${t.name}`,
      tipBody: `${t.solved} of ${t.required} ${t.tier === 3 ? 'games' : 'positions'} credited.${lesson}${t.completed && t.retention !== 'Not assessed' ? ` ${t.retention}.` : ''}`,
      tipDone: stage.done,
    });
    for (let k = 0; k < t.required; k++) {
      const solved = t.completed || k < t.solved;
      const now = isCurrent && !teaching && !ex.complete && k === t.solved;
      const noun = t.tier === 3 ? 'Game' : 'Position';
      items.push({
        id: `s${t.tier}-${k}`, kind: 'dot', state: solved ? 'done' : now ? 'now' : 'todo',
        label: `Stage ${t.tier}, ${noun.toLowerCase()} ${k + 1}: ${solved ? 'credited' : now ? 'current' : 'to come'}`,
        tipKicker: `${noun.toUpperCase()} ${k + 1} OF ${t.required} · ${solved ? 'CREDITED' : now ? 'ON THE BOARD' : 'TO COME'}`,
        tipTitle: stage.title,
        tipBody: solved ? 'Solved independently on a fresh board.' : now ? (ex.guided_start ? 'This board is a guided example. Credit starts on the next fresh board.' : 'Solve this board without move help to earn credit.') : 'A fresh position with a different structure.',
      });
    }
  });
  const mastered = tiers.length > 0 && tiers.every(t => t.completed);
  items.push({ id: 'finish', kind: 'finish', state: mastered ? 'done' : 'locked', label: mastered ? 'Skill mastered' : 'Mastery, not yet reached',
    tipKicker: mastered ? 'MASTERED' : 'THE FINISH LINE', tipTitle: `${session.definition.name} mastered`,
    tipBody: mastered ? 'All three stages are complete. The skill now comes back for spaced review.' : 'Complete all three stages to master this skill. It then joins your review schedule.' });

  const pos = (i: number) => `${(i / (items.length - 1)) * 100}%`;
  const lastDone = items.reduce((acc, it, i) => it.state === 'done' ? i : acc, -1);
  const nowIndex = items.findIndex(it => it.state === 'now' || it.state === 'current');
  const active = items.find(it => it.id === hover);
  const activeIndex = active ? items.indexOf(active) : -1;
  const shift = activeIndex / (items.length - 1) < .15 ? '-12%' : activeIndex / (items.length - 1) > .85 ? '-88%' : '-50%';

  return <nav className="lx-timeline" aria-label="Learning timeline">
    <div className="lx-tl-track" aria-hidden="true">
      {lastDone >= 0 && <span className="lx-tl-done" style={{ width: pos(lastDone) }} />}
      {nowIndex > lastDone && <span className="lx-tl-now" style={{ left: pos(Math.max(lastDone, 0)), width: `calc(${pos(nowIndex)} - ${pos(Math.max(lastDone, 0))})` }} />}
    </div>
    {items.map((it, i) => <button key={it.id} type="button" className={`lx-cp is-${it.kind} is-${it.state}`} style={{ left: pos(i) }} aria-label={it.label}
      aria-describedby={hover === it.id ? 'lx-tl-tip' : undefined}
      onMouseEnter={() => setHover(it.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(it.id)} onBlur={() => setHover(null)}>
      {it.kind === 'stage' && (it.state === 'done' ? <svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="3"><path d="M5 12l5 5 9-10" /></svg>
        : it.state === 'locked' ? <svg width="13" height="13" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.2"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>
        : it.stageNo)}
      {it.kind === 'finish' && <svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 21V4M5 4h11l-2 4 2 4H5" /></svg>}
    </button>)}
    {tiers.map((t, i) => <span key={t.tier} className={`lx-tl-label${t.tier === current && !t.completed ? ' is-current' : ''}`} style={{ left: pos(items.findIndex(it => it.id === `s${t.tier}`)) }} aria-hidden="true">{STAGES[i].short.toUpperCase()}</span>)}
    {active && <div id="lx-tl-tip" role="tooltip" className="lx-tl-tip" style={{ left: pos(activeIndex), transform: `translateX(${shift})` }}>
      <span className={`lx-kicker${active.state === 'current' || active.state === 'now' ? ' lx-kicker-amber' : ''}`}>{active.tipKicker}</span>
      <strong>{active.tipTitle}</strong>
      <p>{active.tipBody}</p>
      {active.tipDone && <p className="lx-done"><strong>Done when</strong> {active.tipDone}</p>}
    </div>}
  </nav>;
}
