import { useEffect, useMemo, useState } from 'react';
import { learnRequest, type LearnSession, type Skill } from '../../services/learn-api';
import { MiniBoard } from './MiniBoard';
import { Dock } from './Dock';
import { DIFFICULTY, GROUPS, STAGES, activeTier, glyph, isMastered, lastTouched, stageLabel, status, tierFill, type SkillStatus } from './learnModel';

type Props = {
  user: string; skills: Skill[]; busy: string; error: string;
  onRetry: () => void; onOpenSkill: (key: string) => void; onStart: (key: string) => void; onReview: (skill: Skill) => void;
};
type Filter = 'todo' | 'progress' | 'done';
const LEVELS = [['new', 'I am brand new'], ['rules', 'I know the rules'], ['regular', 'I play regularly']] as const;
const ACTION: Record<SkillStatus, string> = { new: 'Start', progress: 'Continue', due: 'Review', done: 'Revisit' };

export function Arrow() {
  return <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14M13 6l6 6-6 6" /></svg>;
}

export function StageBars({ skill, compact = false }: { skill: Skill; compact?: boolean }) {
  const current = activeTier(skill);
  return <ol className={`lx-stagebars${compact ? ' is-compact' : ''}`} aria-label="Skill stages">
    {skill.tiers.map(t => {
      const fill = tierFill(skill, t);
      const isCurrent = !!skill.session_id && !t.completed && current === t.tier;
      return <li key={t.tier} className={t.completed ? 'is-done' : isCurrent ? 'is-current' : ''}>
        <span className="lx-bar"><span style={{ width: `${fill}%` }} /></span>
        {!compact && <small>{t.completed ? '✓ ' : ''}{STAGES[t.tier - 1].title}{isCurrent && (t.tier > 1 || skill.lesson_passed) ? ` · ${t.solved} of ${t.required}` : ''}</small>}
      </li>;
    })}
  </ol>;
}

export function LearnHome({ user, skills, busy, error, onRetry, onOpenSkill, onStart, onReview }: Props) {
  const [group, setGroup] = useState<'All' | (typeof GROUPS)[number]>('All');
  const [filter, setFilter] = useState<Filter>('todo');
  const [search, setSearch] = useState('');
  const [level, setLevel] = useState(() => localStorage.getItem(`learn:level:${user}`) || 'new');
  const [preview, setPreview] = useState<LearnSession | null>(null);

  const started = skills.filter(s => s.session_id);
  const featured = useMemo(() => [...started].sort((a, b) => lastTouched(b) - lastTouched(a))[0], [started]);
  const due = skills.filter(s => status(s) === 'due');
  const mastered = skills.filter(isMastered);
  const recommended = skills.find(s => s.starter === level) || skills[0];
  const featuredTier = featured ? activeTier(featured) : 1;

  useEffect(() => { setLevel(localStorage.getItem(`learn:level:${user}`) || 'new'); }, [user]);
  useEffect(() => {
    setPreview(null);
    if (!featured?.session_id) return;
    let live = true;
    learnRequest<LearnSession>(user, `/sessions/${featured.session_id}`).then(s => { if (live) setPreview(s); }).catch(() => { /* The card still works without a preview. */ });
    return () => { live = false; };
  }, [user, featured?.session_id]);

  const inFilter = (s: Skill) => filter === 'done' ? isMastered(s) : filter === 'progress' ? !!s.session_id && (!isMastered(s) || status(s) === 'due') : !isMastered(s) || status(s) === 'due';
  const matches = (s: Skill) => s.name.toLowerCase().includes(search.trim().toLowerCase()) || s.tagline.toLowerCase().includes(search.trim().toLowerCase());
  const visible = skills.filter(s => inFilter(s) && matches(s) && (group === 'All' || s.group === group));
  const hiddenDone = filter !== 'done' ? mastered.filter(s => status(s) !== 'due').length : 0;
  const pickLevel = (value: string) => { setLevel(value); localStorage.setItem(`learn:level:${user}`, value); };

  const previewFen = preview?.exercise.lesson?.steps[preview.exercise.lesson.index]?.fen || preview?.exercise.fen;

  return <main className="lx-main">
    <section className="lx-hero">
      <div className="lx-hero-copy">
        <span className="lx-eyebrow">{featured ? 'LEARN · YOUR STUDIO' : 'WELCOME TO LEARN'}</span>
        <h1 className="lx-display">{featured ? <>Learn it.<br />Own it.</> : 'Start here.'}</h1>
        <p>{featured ? 'Every skill moves through three stages: understand the idea, practise with guidance, then use it on your own.' : 'Tell us where you are and we will suggest your first skill. You can change course any time.'}</p>
        {!featured && skills.length > 0 && <div className="lx-levels" role="group" aria-label="Your chess experience">
          {LEVELS.map(([value, label]) => <button key={value} aria-pressed={level === value} className={level === value ? 'is-on' : ''} onClick={() => pickLevel(value)}><span aria-hidden="true" />{label}</button>)}
        </div>}
      </div>
      {started.length > 0 && <div className="lx-stats">
        <div><strong>{started.filter(s => !isMastered(s)).length}</strong><span>IN PROGRESS</span></div>
        <div><strong>{mastered.length}</strong><span>MASTERED</span></div>
        <div className={due.length ? 'is-due' : ''}><strong>{due.length}</strong><span>REVIEW DUE</span></div>
      </div>}
    </section>

    {error && <div className="lx-alert" role="alert">{error}<button className="lx-btn lx-btn-ghost" onClick={onRetry}>Retry</button></div>}
    {busy && <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />{busy}…</div>}

    {featured && <section className={`lx-top${due.length ? '' : ' is-solo'}`}>
      <article className="lx-continue">
        <div className="lx-continue-body">
          <span className="lx-kicker lx-kicker-amber">CONTINUE WHERE YOU LEFT OFF</span>
          <div className="lx-continue-copy">
            <span className="lx-meta">{featured.group} · {DIFFICULTY[featured.difficulty]}</span>
            <h2 className="lx-display lx-display-md">{featured.name}</h2>
            <p>{featured.idea}</p>
          </div>
          <div className="lx-continue-progress">
            <span className="lx-progress-label">{String(featuredTier).padStart(2, '0')} / 03 · {STAGES[featuredTier - 1].title.toUpperCase()}</span>
            <span className="lx-bar lx-bar-wide"><span style={{ width: `${tierFill(featured, featured.tiers[featuredTier - 1])}%` }} /></span>
          </div>
          <div className="lx-row">
            <button className="lx-btn lx-btn-white lx-btn-lg" disabled={!!busy} onClick={() => onStart(featured.key)}>Continue <Arrow /></button>
            <button className="lx-link" onClick={() => onOpenSkill(featured.key)}>View skill path</button>
          </div>
          <small className="lx-continue-meta">{stageLabel(featured)}{preview ? ` · ${preview.exercise.phase === 'demo' ? 'Your lesson is ready' : 'Your next board is ready'}` : ''}</small>
        </div>
        <div className="lx-continue-board">
          {previewFen ? <MiniBoard fen={previewFen} flipped={preview?.exercise.player_color === 'b'} label={`Your current ${featured.name} position`}
            focus={preview?.exercise.lesson?.steps[preview.exercise.lesson.index]?.rings || preview?.exercise.rings || []}
            lastMove={preview?.exercise.lesson?.steps[preview.exercise.lesson.index]?.move || preview?.exercise.last_move}
            caption={{ title: 'YOUR BOARD', text: 'Continue straight from this position' }} />
            : <figure className="lx-board-frame"><div className="lx-mini lx-mini-skeleton" aria-hidden="true" /></figure>}
        </div>
      </article>

      {due.length > 0 && <aside className="lx-review" aria-labelledby="lx-review-h">
        <div className="lx-review-head">
          <span className="lx-kicker lx-kicker-amber" id="lx-review-h">
            <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><path d="M3 12a9 9 0 1 0 3-6.7" /><path d="M3 4v5h5" /></svg>REVIEW DUE
          </span>
          <span className="lx-count">{due.length}</span>
        </div>
        <p>These are starting to fade. A quick refresh now keeps them sharp.</p>
        <ul>{due.slice(0, 3).map(s => <li key={s.key}>
          <span className={`lx-tile lx-tint-${s.group.toLowerCase()} lx-glyph`} aria-hidden="true">{glyph(s.piece)}</span>
          <div><strong>{s.name}</strong><small>{stageLabel(s)}</small></div>
        </li>)}</ul>
        {due.length > 3 && <small className="lx-more">+{due.length - 3} more in the catalogue</small>}
        <button className="lx-btn lx-btn-amber lx-btn-lg" disabled={!!busy} onClick={() => onReview(due[0])}>Review {due[0].name} <Arrow /></button>
      </aside>}
    </section>}

    {!featured && recommended && <article className="lx-recommend">
      <button className={`lx-motif lx-motif-xl lx-tint-${recommended.group.toLowerCase()}`} onClick={() => onOpenSkill(recommended.key)} aria-label={`View the ${recommended.name} learning path`}>
        <span className="lx-glyph" aria-hidden="true">{glyph(recommended.piece)}</span>
        <span className="lx-motif-text">{recommended.motif}</span>
      </button>
      <div className="lx-recommend-body">
        <span className="lx-kicker lx-kicker-amber">RECOMMENDED FIRST SKILL</span>
        <div>
          <span className="lx-meta">{recommended.group} · {DIFFICULTY[recommended.difficulty]}</span>
          <h2 className="lx-display lx-display-lg">{recommended.name}</h2>
          <p>{recommended.idea}</p>
        </div>
        <ol className="lx-steps3">{STAGES.map((st, i) => <li key={st.tier}><span>{String(i + 1).padStart(2, '0')}</span><strong>{st.title}</strong><small>Done when {st.done}</small></li>)}</ol>
        <div className="lx-row">
          <button className="lx-btn lx-btn-white lx-btn-lg" disabled={!!busy} onClick={() => onStart(recommended.key)}>Start this skill <Arrow /></button>
          <a className="lx-link" href="#lx-catalogue" onClick={e => { e.preventDefault(); document.getElementById('lx-catalogue')?.scrollIntoView({ behavior: 'smooth' }); }}>Or browse all skills</a>
        </div>
      </div>
    </article>}

    <section className="lx-catalogue" id="lx-catalogue" aria-labelledby="lx-cat-h">
      <div className="lx-cat-head">
        <div><span className="lx-eyebrow">SKILL CATALOGUE</span><h2 className="lx-display lx-display-md" id="lx-cat-h">{featured ? 'Pick your next skill' : 'Five areas of the game'}</h2></div>
        <label className="lx-search"><svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
          <span className="lx-sr">Search skills</span><input type="search" value={search} placeholder="Search skills, e.g. pins" onChange={e => setSearch(e.target.value)} /></label>
      </div>
      <div className="lx-filters">
        <Dock label="Category" className="lx-chips">
          {(['All', ...GROUPS] as const).map(g => <button key={g} aria-pressed={group === g} className={group === g ? 'is-on' : ''} onClick={() => setGroup(g)}>
            {g}<span>{skills.filter(s => inFilter(s) && (g === 'All' || s.group === g)).length}</span></button>)}
        </Dock>
        <div role="group" aria-label="Status" className="lx-segment">
          {([['todo', 'To learn'], ['progress', 'In progress'], ['done', `Completed · ${mastered.length}`]] as const).map(([value, label]) =>
            <button key={value} aria-pressed={filter === value} className={filter === value ? 'is-on' : ''} onClick={() => setFilter(value)}>{label}</button>)}
        </div>
      </div>

      {visible.length === 0 && skills.length > 0 && <p className="lx-empty">{filter === 'done' ? 'No skills mastered yet. Complete all three stages of a skill to see it here.' : filter === 'progress' ? 'Nothing in progress yet. Start a skill below.' : 'No skills match this filter.'}</p>}
      <div className="lx-grid">{visible.map(s => {
        const st = status(s);
        return <article key={s.key} className="lx-card">
          <button className={`lx-motif lx-tint-${s.group.toLowerCase()}`} onClick={() => onOpenSkill(s.key)} aria-label={`View the ${s.name} learning path`}>
            <span className="lx-glyph" aria-hidden="true">{glyph(s.piece)}</span>
            <span className="lx-tag">{s.group.toUpperCase()}</span>
            {st === 'due' && <span className="lx-badge lx-badge-amber">REVIEW DUE</span>}
            {st === 'done' && <span className="lx-badge">✓ MASTERED</span>}
            <span className="lx-motif-text">{s.motif}</span>
          </button>
          <div className="lx-card-body">
            <div className="lx-card-title">
              <h3>{s.name}</h3>
              <span className="lx-diff" role="img" aria-label={DIFFICULTY[s.difficulty]} title={DIFFICULTY[s.difficulty]}>{[1, 2, 3].map(i => <i key={i} className={i <= s.difficulty ? 'is-on' : ''} />)}</span>
            </div>
            <p>{s.tagline}</p>
            <div className="lx-card-progress"><StageBars skill={s} compact /><small>{stageLabel(s)}</small></div>
            <button className={`lx-btn lx-card-action is-${st}`} disabled={!!busy} onClick={() => st === 'due' ? onReview(s) : st === 'done' ? onOpenSkill(s.key) : onStart(s.key)}>{ACTION[st]}</button>
          </div>
        </article>;
      })}</div>
      {hiddenDone > 0 && <button className="lx-btn lx-btn-dashed lx-center" onClick={() => { setFilter('done'); setGroup('All'); }}>{hiddenDone} completed {hiddenDone === 1 ? 'skill is' : 'skills are'} tucked away · Show completed</button>}
    </section>
  </main>;
}
