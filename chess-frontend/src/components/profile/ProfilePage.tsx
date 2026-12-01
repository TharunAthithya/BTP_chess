import { useEffect, useState } from 'react';
import { fetchProfile, type MapSkill, type Profile, type SkillStatus } from '../../services/profile-api';
import { LearnNav } from '../learn/LearnNav';
import { Arrow } from '../learn/LearnHome';
import '../learn/LearnHome.css';
import './ProfilePage.css';

const STATUS: Record<SkillStatus, { label: string; tone: string }> = {
  demonstrated: { label: 'Demonstrated', tone: 'good' },
  attention: { label: 'Needs attention', tone: 'bad' },
  mixed: { label: 'Mixed', tone: 'mid' },
  practice_only: { label: 'Shown in practice', tone: 'mid' },
  insufficient: { label: 'Not enough evidence yet', tone: 'none' },
};
const KIND_LABEL = { review: 'REVIEW', improve: 'IMPROVE', learn: 'LEARN', play: 'PLAY', start: 'GET STARTED' } as const;
const RECORD_LABEL = { independent: 'Independent', self_corrected: 'Self-corrected', assisted: 'Assisted', solution_reviewed: 'Solution reviewed', not_solved: 'Not solved' } as const;

function when(ts: number | null | undefined): string {
  if (!ts) return 'never';
  const days = Math.floor((Date.now() - ts * 1000) / 86400000);
  if (days <= 0) return 'today';
  if (days === 1) return 'yesterday';
  if (days < 30) return `${days} days ago`;
  return new Date(ts * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}
const gameDate = (s: string) => when(Date.parse(s.replace(' ', 'T') + 'Z') / 1000);

function SkillRow({ skill }: { skill: MapSkill }) {
  const s = STATUS[skill.status];
  return <li className="pf-skill">
    <div className="pf-skill-head">
      <strong>{skill.name}</strong>
      <span className={`pf-status is-${s.tone}`}>{s.label}</span>
    </div>
    <p>{skill.summary}</p>
    <div className="pf-skill-meta">
      <span>{skill.evidence_count} observation{skill.evidence_count === 1 ? '' : 's'}</span>
      <span>last seen {when(skill.last_seen)}</span>
      {skill.basis && <span>based on {skill.basis}</span>}
      {skill.on_improve_plan && <span className="pf-tag">On your Improve plan</span>}
    </div>
  </li>;
}

export function ProfilePage() {
  const [user, setUser] = useState(() => localStorage.getItem('aura_user_id') || 'default_user');
  const [profile, setProfile] = useState<Profile | null>(null);
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);
  const [whyOpen, setWhyOpen] = useState(true);

  useEffect(() => {
    let live = true;
    setProfile(null); setError('');
    fetchProfile(user).then(p => { if (live) setProfile(p); }).catch(e => { if (live) setError(e instanceof Error ? e.message : 'Please retry.'); });
    return () => { live = false; };
  }, [user, reload]);

  const p = profile;
  const go = (page: string) => { window.location.hash = `#${page}`; };

  return <div className="lx-page pf-page">
    <LearnNav user={user} busy={!p && !error} active="profile" onSwitchUser={next => { localStorage.setItem('aura_user_id', next); setUser(next); }} />
    <main className="lx-main">
      <section className="lx-hero">
        <div className="lx-hero-copy">
          <span className="lx-eyebrow">YOUR PROFILE</span>
          <h1 className="lx-display">{user}</h1>
          <p>Where you stand, built only from your analysed games and recorded practice. When there is too little evidence, it says so.</p>
        </div>
        {p && <div className="lx-stats">
          <div><strong>{p.player.games_analysed}</strong><span>ANALYSED GAMES</span></div>
          <div><strong>{p.player.practice_boards}</strong><span>PRACTICE BOARDS</span></div>
          <div><strong className="pf-small-stat">{when(Math.max(p.player.last_game_at ?? 0, p.player.last_practice_at ?? 0) || null)}</strong><span>LAST ACTIVITY</span></div>
        </div>}
      </section>

      {error && <div className="lx-alert" role="alert">{error}<button className="lx-btn lx-btn-ghost" onClick={() => setReload(n => n + 1)}>Retry</button></div>}
      {!p && !error && <div className="lx-status" role="status"><span className="lx-spinner" aria-hidden="true" />Reading your games and practice…</div>}

      {p && <>
        {/* Your next move + why */}
        <article className="pf-next">
          <div className="pf-next-main">
            <span className="lx-kicker lx-kicker-amber">YOUR NEXT MOVE · {KIND_LABEL[p.next_move.kind]}</span>
            <h2 className="lx-display lx-display-lg">{p.next_move.title}</h2>
            <p>{p.next_move.reason}</p>
            <div className="lx-row">
              <button className="lx-btn lx-btn-white lx-btn-lg" onClick={() => go(p.next_move.action.page)}>Begin <Arrow /></button>
              <button className="lx-link" aria-expanded={whyOpen} onClick={() => setWhyOpen(v => !v)}>{whyOpen ? 'Hide' : 'Why Aura suggested this'}</button>
            </div>
          </div>
          {whyOpen && <aside className="pf-why" aria-label="Why Aura suggested this">
            <span className="lx-eyebrow">WHY AURA SUGGESTED THIS</span>
            <ul>{p.next_move.evidence.map(line => <li key={line}>{line}</li>)}</ul>
            <p className="pf-rule"><strong>Rule:</strong> {p.next_move.rule}</p>
          </aside>}
        </article>

        {/* Skill map */}
        <section className="pf-section" aria-labelledby="pf-map">
          <div className="lx-cat-head">
            <div><span className="lx-eyebrow">SKILL MAP</span><h2 className="lx-display lx-display-md" id="pf-map">What your evidence shows</h2></div>
            <span className="lx-meta pf-rules">{p.skill_map.rules.source_order} A status needs at least {p.skill_map.rules.minimum_observations} observations.</span>
          </div>
          <div className="pf-areas">{p.skill_map.areas.map(area => <div key={area.area} className="pf-area">
            <h3>{area.area}</h3>
            <ul>{area.skills.map(s => <SkillRow key={s.key} skill={s} />)}</ul>
          </div>)}</div>
          <p className="pf-foot"><strong>Demonstrated:</strong> {p.skill_map.rules.demonstrated} <strong>Needs attention:</strong> {p.skill_map.rules.attention} These are observations, not a claim of mastery.</p>
        </section>

        <div className="pf-two">
          {/* Learning journey */}
          <section className="pf-card" aria-labelledby="pf-journey">
            <span className="lx-eyebrow" id="pf-journey">LEARNING JOURNEY</span>
            {p.journey.current ? <div className="pf-current">
              <span className="lx-meta">Current skill</span>
              <strong>{p.journey.current.name}</strong>
              <span>Stage {p.journey.current.stage} of 3 · {p.journey.current.stage_title}</span>
              <span className="lx-bar"><span style={{ width: `${Math.round(100 * p.journey.current.solved / p.journey.current.required)}%` }} /></span>
              <small>{p.journey.current.solved} of {p.journey.current.required} credited · last activity {when(p.journey.current.updated_at)}</small>
            </div> : <p className="lx-muted">No Learn skill in progress.</p>}
            <div className="pf-list">
              <span className="lx-meta">Reviews due ({p.journey.reviews_due.length})</span>
              {p.journey.reviews_due.length ? <ul>{p.journey.reviews_due.map(r => <li key={`${r.skill}${r.stage}`}><strong>{r.name}</strong> · {r.stage_title} · {r.reason.toLowerCase()} · last practised {when(r.last_practised)}</li>)}</ul>
                : <p className="lx-muted">Nothing due.</p>}
            </div>
            <div className="pf-list">
              <span className="lx-meta">Completed stages ({p.journey.completed.length})</span>
              {p.journey.completed.length ? <ul>{p.journey.completed.map(c => <li key={`${c.skill}${c.stage}`}>✓ <strong>{c.name}</strong> · {c.stage_title} · {when(c.completed_at)}</li>)}</ul>
                : <p className="lx-muted">No stages completed yet.</p>}
            </div>
          </section>

          {/* Practice record */}
          <section className="pf-card" aria-labelledby="pf-record">
            <span className="lx-eyebrow" id="pf-record">PRACTICE RECORD</span>
            {p.practice_record.total ? <dl className="pf-record">{(Object.keys(RECORD_LABEL) as (keyof typeof RECORD_LABEL)[]).map(k => <div key={k}>
              <dt><strong>{p.practice_record.counts[k]}</strong>{RECORD_LABEL[k]}</dt>
              <dd>{p.practice_record.definitions[k]}</dd>
            </div>)}</dl> : <p className="lx-muted">No practice boards recorded yet.</p>}
            {p.practice_record.legacy_assisted > 0 && <p className="pf-foot">{p.practice_record.legacy_assisted} earlier assisted boards were recorded before help types were separated; they may include clues as well as guided examples.</p>}
          </section>
        </div>

        {/* Recent games and growth */}
        <section className="pf-section" aria-labelledby="pf-games">
          <div className="lx-cat-head">
            <div><span className="lx-eyebrow">RECENT GAMES AND GROWTH</span><h2 className="lx-display lx-display-md" id="pf-games">How your games are going</h2></div>
            <span className="lx-meta">{p.games.total} analysed game{p.games.total === 1 ? '' : 's'}</span>
          </div>
          <div className="pf-growth">
            <p className="lx-meta">{p.games.growth.reason}</p>
            {p.games.growth.metrics.map(m => <div key={m.metric} className={`pf-growth-item${m.clear ? ' is-clear' : ''}`}>
              <strong>{m.label}</strong><span>{m.earlier} → {m.recent}</span><p>{m.statement}</p>
            </div>)}
          </div>
          {p.games.recent.length ? <div className="pf-table-wrap"><table className="pf-table">
            <thead><tr><th>Played</th><th>Colour</th><th>Your moves</th><th>Sound moves</th><th>Mistakes</th><th>Blunders</th></tr></thead>
            <tbody>{p.games.recent.map(g => <tr key={g.id}><td>{gameDate(g.played_at)}</td><td>{g.color}</td><td>{g.moves}</td><td>{g.sound_move_rate}%</td><td>{g.mistakes}</td><td>{g.blunders}</td></tr>)}</tbody>
          </table></div> : <p className="lx-muted">No analysed games yet. Play a game and Aura will review it.</p>}
          <p className="pf-foot">Sound moves = your moves rated best, excellent or good by the engine review.</p>
        </section>

        <section className="pf-limits" aria-label="Limitations">
          <span className="lx-eyebrow">WHAT THIS PAGE DOES NOT CLAIM</span>
          <ul>{p.limitations.map(l => <li key={l}>{l}</li>)}</ul>
        </section>
      </>}
    </main>
  </div>;
}
