import { useEffect, useState } from 'react';
import { learnRequest, type LearnSession, type Skill } from '../../services/learn-api';
import { MiniBoard } from './MiniBoard';
import { Arrow } from './LearnHome';
import { DIFFICULTY, STAGES, activeTier, glyph, isMastered, reviewTier } from './learnModel';

type Props = { user: string; skill: Skill; busy: string; error: string; onBack: () => void; onStart: (key: string) => void; onReview: (skill: Skill, tier: number) => void };

export function SkillPath({ user, skill, busy, error, onBack, onStart, onReview }: Props) {
  const [session, setSession] = useState<LearnSession | null>(null);
  useEffect(() => {
    setSession(null);
    if (!skill.session_id) return;
    let live = true;
    learnRequest<LearnSession>(user, `/sessions/${skill.session_id}`).then(s => { if (live) setSession(s); }).catch(() => { /* Path still renders from the catalogue. */ });
    return () => { live = false; };
  }, [user, skill.session_id]);

  const active = activeTier(skill);
  const mastered = isMastered(skill);
  const due = reviewTier(skill);
  const m = skill.mastery;
  const fen = session?.exercise.lesson?.steps[session.exercise.lesson.index]?.fen || session?.exercise.fen;
  const primaryLabel = !skill.session_id ? 'Start the lesson' : active === 1 && !skill.lesson_passed ? 'Continue the lesson' : active === 3 ? 'Continue to a game' : 'Continue practice';

  return <main className="lx-main lx-path">
    <nav aria-label="Breadcrumb" className="lx-crumbs">
      <button className="lx-link" onClick={onBack}><svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M19 12H5M11 6l-6 6 6 6" /></svg>Learn</button>
      <span aria-hidden="true">/</span><span>{skill.group}</span><span aria-hidden="true">/</span><span aria-current="page">{skill.name}</span>
    </nav>
    {error && <div className="lx-alert" role="alert">{error}</div>}
    {busy && <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />{busy}…</div>}

    <div className="lx-path-grid">
      <section className="lx-path-visual" aria-label={fen ? 'Where you left off' : 'The idea'}>
        {fen ? <><MiniBoard fen={fen} flipped={session?.exercise.player_color === 'b'} label={`Current ${skill.name} position`}
          focus={session?.exercise.lesson?.steps[session.exercise.lesson.index]?.rings || session?.exercise.rings || []}
          lastMove={session?.exercise.lesson?.steps[session.exercise.lesson.index]?.move || session?.exercise.last_move}
          caption={{ title: 'WHERE YOU LEFT OFF', text: 'Continue straight from this position' }} /></>
          : <div className={`lx-motif lx-motif-hero lx-tint-${skill.group.toLowerCase()}`} aria-hidden="true"><span className="lx-glyph">{glyph(skill.piece)}</span><span className="lx-motif-text">{skill.motif}</span></div>}
        <figure className="lx-idea">
          <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z" /></svg>
          <figcaption><strong>The idea:</strong> {skill.idea}<span className="lx-habit">Board habit: {skill.habit}</span></figcaption>
        </figure>
      </section>

      <section className="lx-path-info" aria-labelledby="lx-path-title">
        <div className="lx-chips-static"><span>{skill.group.toUpperCase()}</span><span>{DIFFICULTY[skill.difficulty].toUpperCase()}</span>{mastered && <span className="is-on">✓ MASTERED</span>}</div>
        <h1 className="lx-display lx-display-xl" id="lx-path-title">{skill.name}</h1>
        <p className="lx-lead">{skill.tagline}</p>

        <ol className="lx-path-steps" aria-label="Learning path">
          {skill.tiers.map((t, i) => {
            const stage = STAGES[i];
            const isCurrent = !t.completed && t.tier === active && (t.unlocked || t.tier === 1);
            const state = t.completed ? 'done' : isCurrent ? 'current' : 'locked';
            const showLesson = t.tier === 1 && isCurrent && !skill.lesson_passed;
            return <li key={t.tier} className={`is-${state}`} aria-current={isCurrent ? 'step' : undefined}>
              <div className="lx-path-rail">
                <span className="lx-node">{t.completed ? <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2.5"><path d="M5 12l5 5 9-10" /></svg>
                  : isCurrent ? t.tier : <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></svg>}</span>
                {i < 2 && <span className="lx-rail-line" />}
              </div>
              {isCurrent ? <div className="lx-path-card">
                <span className="lx-kicker lx-kicker-amber">STAGE {t.tier} · {skill.session_id ? 'YOU ARE HERE' : 'START HERE'}</span>
                <h2>{stage.title} <small>{t.name}</small></h2>
                {showLesson ? <p className="lx-muted">{skill.session_id ? 'You are part-way through the guided lesson. Finish it to unlock credited practice.' : 'A short guided lesson on the board comes first, then fresh positions to solve.'}</p>
                  : <div className="lx-progress-seg"><div role="progressbar" aria-valuemin={0} aria-valuemax={t.required} aria-valuenow={t.solved} aria-label="Positions solved" style={{ gridTemplateColumns: `repeat(${t.required}, minmax(0, 1fr))` }}>
                    {Array.from({ length: t.required }, (_, k) => <span key={k} className={k < t.solved ? 'is-on' : ''} />)}</div><small>{t.solved} of {t.required} {t.tier === 3 ? 'games' : 'positions'} solved independently</small></div>}
                <p className="lx-done"><strong>Done when</strong> {stage.done}</p>
                <div className="lx-row"><button className="lx-btn lx-btn-white lx-btn-lg" disabled={!!busy} onClick={() => onStart(skill.key)}>{primaryLabel} <Arrow /></button></div>
              </div> : <div className="lx-path-copy">
                <span className="lx-kicker">STAGE {t.tier} · {t.completed ? 'COMPLETED' : `UNLOCKS AFTER STAGE ${t.tier - 1}`}</span>
                <h2>{stage.title} <small>{t.name}</small></h2>
                <p className="lx-muted">{t.completed ? `${t.retention === 'Not assessed' ? 'Completed' : t.retention}.` : <><strong>Done when</strong> {stage.done}</>}</p>
                {t.completed && <button className={`lx-btn ${due?.tier === t.tier ? 'lx-btn-amber' : 'lx-btn-ghost'}`} disabled={!!busy} onClick={() => onReview(skill, t.tier)}>{due?.tier === t.tier ? 'Review now' : 'Refresh'}</button>}
              </div>}
            </li>;
          })}
        </ol>

        <div className="lx-readiness">
          <div><span>READINESS</span><strong>{m.estimate === null ? '—' : `${m.estimate}%`}</strong></div>
          <div><span>CONFIDENCE</span><strong>{m.estimate === null ? '—' : m.confidence.toUpperCase()}</strong></div>
          <div><span>TARGET</span><strong>{m.target}%</strong></div>
          <small>{m.estimate === null ? 'Readiness appears once you have solved fresh positions.' : `Based on ${m.opportunities} distinct observations. ${m.retention_checked ? 'Delayed practice recorded.' : 'Retention still to check.'}`}</small>
        </div>
      </section>
    </div>
  </main>;
}
