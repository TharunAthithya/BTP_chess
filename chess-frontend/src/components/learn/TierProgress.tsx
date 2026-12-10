import { useState } from 'react';
import type { LearnSession } from '../../services/learn-api';

const journey = [
  { tier: 1, name: 'Foundation', description: 'Understand and recognise', steps: [{ level: 1, label: 'See the idea' }, { level: 2, label: 'Spot the pattern' }] },
  { tier: 2, name: 'Applied', description: 'Prepare and execute', steps: [{ level: 3, label: 'Build the plan' }] },
  { tier: 3, name: 'Transfer', description: 'Apply it in a real game', steps: [{ level: 4, label: 'Use it in play' }] },
];

export function TierProgress({ session, busy, onAction }: { session: LearnSession; busy: string; onAction: (action: string, answer?: string) => void }) {
  const [review, setReview] = useState<number | null>(null);
  const currentTier = session.tier ?? (session.level <= 2 ? 1 : session.level - 1);
  return <section className="tier-journey" aria-label="Learning journey">
    <div className="tier-journey-heading"><span>YOUR LEARNING JOURNEY</span><small>Foundation contains the first two learning steps</small></div>
    <ol className="tier-map">{journey.map(group => {
      const state = session.tiers?.find(t => t.tier === group.tier);
      const active = currentTier === group.tier;
      return <li key={group.tier} className={`${active ? 'is-active' : ''} ${state?.completed ? 'is-complete' : ''}`}>
        <div className="tier-summary">
          <div><span className="tier-number">TIER {group.tier}</span><strong>{group.name}</strong><small>{group.description}</small></div>
          {state?.completed
            ? <button disabled={!!busy} onClick={() => setReview(group.tier)} aria-label={`Review ${group.name}`}>Review</button>
            : <span className="tier-status">{active ? 'In progress' : state?.unlocked ? 'Ready' : 'Locked'}</span>}
        </div>
        <ol className="tier-steps">{group.steps.map(step => <li key={step.level} className={session.level === step.level ? 'is-current' : session.level > step.level || state?.completed ? 'is-past' : ''} aria-current={session.level === step.level ? 'step' : undefined}>
          <span>{String(step.level).padStart(2, '0')}</span><strong>{step.label}</strong>
        </li>)}</ol>
        <small className="tier-retention">{state?.retention && state.retention !== 'Not assessed' ? state.retention : active ? 'Building evidence now' : 'Not assessed'}</small>
      </li>;
    })}</ol>
    {review !== null && <section role="group" aria-labelledby="tier-review-title" className="tier-review-panel">
      <div className="tier-review-copy"><span className="tier-review-eyebrow">TIER {review} · {journey[review - 1].name}</span><h2 id="tier-review-title">Refresh this skill</h2><p>Choose a quick check or practise the full tier again. Your progress and current session are saved.</p></div>
      <div className="tier-review-actions">
        <button type="button" className="tier-review-primary" disabled={!!busy} onClick={() => { onAction('quick_review', String(review)); setReview(null); }}>Quick refresh <span aria-hidden="true">→</span></button>
        <button type="button" className="tier-review-secondary" disabled={!!busy} onClick={() => { onAction('review', String(review)); setReview(null); }}>Full practice</button>
        <button type="button" className="tier-review-cancel" onClick={() => setReview(null)}>Cancel</button>
      </div>
    </section>}
  </section>;
}
