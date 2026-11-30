import type { Skill, SkillGroup, TierState } from '../../services/learn-api';

/** The three learning stages players see, mapped one-to-one onto the backend tiers. */
export const STAGES = [
  { tier: 1, title: 'Learn the idea', short: 'Idea', done: 'you finish the guided lesson, then solve 3 different positions without move help.' },
  { tier: 2, title: 'Practise with guidance', short: 'Practise', done: 'you solve 4 different planning positions without move help. The first board is a guided example.' },
  { tier: 3, title: 'Apply independently', short: 'Apply', done: 'you use the skill successfully in 2 complete games. Then it joins your review schedule.' },
] as const;

export const GROUPS: SkillGroup[] = ['Fundamentals', 'Opening', 'Middlegame', 'Tactics', 'Endgame'];
export const DIFFICULTY = ['', 'Beginner', 'Intermediate', 'Advanced'];
const GLYPHS: Record<string, string> = { k: '♚', q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };
export const glyph = (piece: string) => (GLYPHS[piece.toLowerCase()] ?? '') + '︎';

const NEEDS_REVIEW = new Set(['Review due', 'Refresh recommended']);
export type SkillStatus = 'new' | 'progress' | 'due' | 'done';

export const isMastered = (s: Skill) => s.tiers.length > 0 && s.tiers.every(t => t.completed);
/** Highest completed tier whose evidence has gone stale, or null. */
export function reviewTier(s: Skill): TierState | null {
  return [...s.tiers].reverse().find(t => t.completed && NEEDS_REVIEW.has(t.retention)) ?? null;
}
export function status(s: Skill): SkillStatus {
  if (reviewTier(s)) return 'due';
  if (isMastered(s)) return 'done';
  return s.session_id ? 'progress' : 'new';
}
/** The tier the player is working in: level 1–2 = tier 1, level 3 = tier 2, level 4 = tier 3. */
export const currentTier = (level: number) => Math.min(3, Math.max(1, level - 1));
/** The stage a player works on next: the first tier not yet earned. */
export function activeTier(s: Skill): number {
  return s.session_id ? s.tiers.find(t => !t.completed)?.tier ?? 3 : 1;
}

export function tierFill(s: Skill, tier: TierState): number {
  if (tier.completed) return 100;
  if (!s.session_id || activeTier(s) !== tier.tier) return 0;
  return Math.round(100 * tier.solved / tier.required);
}

export function stageLabel(s: Skill): string {
  const st = status(s);
  if (st === 'done') return 'Mastered · revisit any time';
  if (st === 'due') { const t = reviewTier(s)!; return `${STAGES[t.tier - 1].title} · ${t.retention.toLowerCase()}${t.last_practised ? ' · ' + ago(t.last_practised * 1000) : ''}`; }
  if (st === 'new') return 'Not started · 3 stages';
  const tier = s.tiers[activeTier(s) - 1];
  if (tier.tier === 1 && !s.lesson_passed) return 'Stage 1 of 3 · Guided lesson in progress';
  return `Stage ${tier.tier} of 3 · ${tier.solved} of ${tier.required} solved`;
}

/** SQLite CURRENT_TIMESTAMP is UTC without a zone marker. */
export const parseUtc = (value: string | null) => value ? Date.parse(value.replace(' ', 'T') + 'Z') : 0;

export function ago(ms: number): string {
  const days = Math.floor((Date.now() - ms) / 86400000);
  if (days <= 0) return 'practised today';
  if (days === 1) return 'last practised yesterday';
  if (days < 14) return `last practised ${days} days ago`;
  return `last practised ${Math.round(days / 7)} weeks ago`;
}

export function lastTouched(s: Skill): number {
  return Math.max(parseUtc(s.updated_at), ...s.tiers.map(t => (t.last_practised ?? 0) * 1000));
}
