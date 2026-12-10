import { useEffect, useState, type ReactNode } from 'react';
import { authRequest } from '../../auth';
import { improveRequest, type ImproveSummary } from '../../services/improve-api';
import { PlayerJourneyContext, type WelcomePreferences } from './PlayerJourney';

export function PlayerWelcome({ children }: { children: ReactNode }) {
  const [stage, setStage] = useState<'loading' | 'welcome' | 'ready'>('loading');
  const [experience, setExperience] = useState('casual');
  const [goal, setGoal] = useState('mistakes');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const [preferences, setPreferences] = useState<WelcomePreferences | null>(null);
  const [firstGame, setFirstGame] = useState(false);
  useEffect(() => {
    let live = true;
    const user = localStorage.getItem('aura_user_id')!;
    Promise.all([authRequest('welcome'), improveRequest<ImproveSummary>(user, '/summary')])
      .then(([preferences, summary]) => {
        if (live) {
          setPreferences(preferences);
          setFirstGame(summary.games_reviewed === 0);
          if (preferences) {
            localStorage.setItem(`learn:level:${user}`, { new: 'new', casual: 'rules', regular: 'regular' }[preferences.experience as WelcomePreferences['experience']]);
          }
          setStage(preferences || summary.games_reviewed > 0 ? 'ready' : 'welcome');
        }
      }).catch(() => { if (live) setError('We could not load your welcome preferences. Please retry.'); });
    return () => { live = false; };
  }, [retry]);

  async function start() {
    setBusy(true); setError('');
    try {
      const saved = await authRequest('welcome', { experience, goal });
      setPreferences(saved);
      localStorage.setItem(`learn:level:${localStorage.getItem('aura_user_id')}`, { new: 'new', casual: 'rules', regular: 'regular' }[saved.experience as WelcomePreferences['experience']]);
      window.location.hash = 'play';
      setStage('ready');
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Please retry.'); }
    finally { setBusy(false); }
  }
  if (stage === 'ready') return <PlayerJourneyContext.Provider value={{ preferences, firstGame }}>{children}</PlayerJourneyContext.Provider>;
  return <main className="auth-shell auth-welcome"><section className="welcome-card">
    {stage === 'loading' ? <>
      <p role="status">Preparing your chess journey…</p>
      {error && <><p role="alert">{error}</p><button className="auth-primary" onClick={() => { setError(''); setRetry(n => n + 1); }}>Try again</button></>}
    </> : <>
      <h1>Let's find your next move</h1>
      <p>Tell us where you're starting. Your first game will help us choose what to practise.</p>
      <label htmlFor="welcome-experience">How much chess have you played?</label>
      <select id="welcome-experience" value={experience} onChange={e => setExperience(e.target.value)}>
        <option value="new">I'm learning the rules</option><option value="casual">I play occasionally</option><option value="regular">I play regularly</option>
      </select>
      <label htmlFor="welcome-goal">What would you like to work on?</label>
      <select id="welcome-goal" value={goal} onChange={e => setGoal(e.target.value)}>
        <option value="fundamentals">Build solid fundamentals</option><option value="mistakes">Make fewer mistakes</option><option value="strategy">Understand plans and strategy</option>
      </select>
      <p>Choose Play Now to begin your first game. Afterwards, review it with Aura to find a skill to practise.</p>
      {error && <p role="alert">{error}</p>}
      <button className="auth-primary" disabled={busy} onClick={() => void start()}>{busy ? 'Saving…' : 'Continue to my first game'}</button>
    </>}
  </section></main>;
}
