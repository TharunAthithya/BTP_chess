import { API_BASE as BASE } from './api-config';

export type SkillStatus = 'demonstrated' | 'attention' | 'mixed' | 'practice_only' | 'insufficient';
export interface PracticeCounts { independent: number; self_corrected: number; assisted: number; solution_reviewed: number; not_solved: number }
export interface MapSkill {
  key: string; name: string; status: SkillStatus; basis: 'games' | 'practice' | 'coaching' | null; on_improve_plan: boolean;
  games?: { opportunities: number; found: number; missed: number; last_at: number | null };
  practice?: PracticeCounts & { solved_on_own: number; attempts: number; last_at: number | null };
  coaching?: { positive: number; negative: number; last_at: number | null };
  evidence_count: number; last_seen: number | null; summary: string;
}
export interface SkillProgress {
  key: string; name: string; status: 'detected' | 'training' | 'watching' | 'fixed' | 'relapsed'; practised_at: number | null;
  before: { taken: number; chances: number }; after: { taken: number; chances: number }; verdict: 'early' | 'better' | 'worse' | 'unclear';
}
export interface Profile {
  player: { id: string; games_analysed: number; first_game_at: number | null; last_game_at: number | null; practice_boards: number; last_practice_at: number | null };
  next_move: { kind: 'review' | 'improve' | 'learn' | 'play' | 'start'; title: string; reason: string; rule: string; evidence: string[]; action: { page: 'learn' | 'improve' | 'play'; key?: string } };
  progress: SkillProgress[];
  skill_map: { areas: { area: string; skills: MapSkill[] }[]; rules: { minimum_observations: number; demonstrated: string; attention: string; source_order: string } };
  journey: {
    current: { skill: string; name: string; stage: number; stage_title: string; lesson_passed: boolean; solved: number; required: number; updated_at: number | null } | null;
    completed: { skill: string; name: string; stage: number; stage_title: string; completed_at: number | null }[];
    reviews_due: { skill: string; name: string; stage: number; stage_title: string; reason: string; last_practised: number | null }[];
    skills_started: number;
  };
  practice_record: { counts: PracticeCounts; total: number; definitions: Record<keyof PracticeCounts, string>; legacy_assisted: number; last_at: number | null };
  games: {
    total: number;
    recent: { id: number; played_at: string; color: string; moves: number; sound_move_rate: number; errors: number; blunders: number; mistakes: number; inaccuracies: number }[];
    growth: { available: boolean; reason: string; metrics: { metric: string; label: string; earlier: number; recent: number; n_each: number; difference: number; clear: boolean; statement: string }[] };
  };
  limitations: string[]; generated_ms: number;
}

export async function fetchProfile(user: string): Promise<Profile> {
  const res = await fetch(`${BASE}/api/profile`, { headers: { 'X-User-Id': user }, signal: AbortSignal.timeout(60000) });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Your profile could not be loaded. Please retry.');
  }
  return res.json();
}
