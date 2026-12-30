import { plainName } from '../improve/improveModel';
import { useEffect, useState } from 'react';
import { improveRequest, type Weakness } from '../../services/improve-api';
import { learnRequest, type LearnSession } from '../../services/learn-api';

type Recommendation = { skill: string; name: string; meaning: string; evidence: NonNullable<Weakness['evidence']> };

export function FirstGameLesson({ gameId }: { gameId?: number }) {
  const [weakness, setWeakness] = useState<Recommendation | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(0);
  const user = localStorage.getItem('aura_user_id')!;
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError('');
    setWeakness(null);
    if (!gameId) {
      setLoading(false);
      setError('This review is not saved yet. Open it again.');
      return;
    }
    improveRequest<Recommendation | null>(user, `/games/${gameId}/recommendation`).then(recommendation => {
      if (live) setWeakness(recommendation);
    }).catch(() => { if (live) setError('Could not load your practice recommendation.'); })
      .finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [gameId, user, retry]);
  async function practise() {
    if (!weakness) return;
    setBusy(true); setError('');
    try {
      const session = await learnRequest<LearnSession>(user, '/sessions', { skill: weakness.skill, beginner: true });
      sessionStorage.setItem('aura:lesson-entry:' + user, session.id);
      window.location.hash = 'learn';
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Please retry.'); }
    finally { setBusy(false); }
  }
  return <section className="ph-advice" aria-label="Your next skill">
    {loading ? <p role="status">Finding a skill from this game…</p> : weakness?.evidence ? <>
      <h3>{plainName(weakness.name)}</h3>
      <p>On move {weakness.evidence.move_number}, you played {weakness.evidence.player_move}. {weakness.evidence.best_move} was stronger.</p>
      <button className="ph-btn" disabled={busy} onClick={() => void practise()}>{busy ? 'Opening your lesson…' : 'Start Beginner practice →'}</button>
    </> : !error && <p>No skill to practise from this game. Play another one!</p>}
    {error && <p role="alert">{error} <button onClick={() => { setError(''); setRetry(n => n + 1); }}>Retry recommendation</button></p>}
  </section>;
}
