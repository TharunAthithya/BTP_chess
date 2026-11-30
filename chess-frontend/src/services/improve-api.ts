const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
export interface Weakness {
  key: string; name: string; skill: string; description: string; status: string;
  priority: string; priority_reason: string; priority_score: number; occurrences: number | null;
  practice_count: number; independent_solves: number; assisted_solves: number; supported: boolean; stage: string;
  meaning: string; impact: string; steps: string[]; habit: string; practice_family: string;
  evidence?: { game_id: number; played_at: string; fen: string; move_number: number; best_move: string; player_move?: string } | null;
  journey?: Journey | null;
}
export type JourneyStatus = 'detected' | 'training' | 'watching' | 'fixed' | 'relapsed';
export interface GameEvent { type: 'game'; result: 'missed' | 'taken'; game_id: number; played_at: string; move_number: number; fen: string; played: string; best: string; classification: string }
export interface Journey {
  skill: string; family: string; status: JourneyStatus; phase: 'understand' | 'practise' | 'prove' | 'fixed';
  understand: { done: boolean; skipped: boolean; source: 'learned' | 'lesson' | null };
  practise: { solved: number; required: number; assisted: number; since: number | null };
  prove: { taken: number; required: number; watching_since: number | null; games_checked: number; opportunities_seen: number; fixed_at: number | null };
  relapses: number; games_with_pattern: number; games_missed: number;
  learn_tiers: { tier: number; name: string; completed: boolean }[];
  recent_games: GameEvent[];
}
export interface ImproveSummary { games_reviewed: number; patterns: number; watching: number; fixed: number }
export interface JourneyResponse { key: string; name: string; journey: Journey | null; evidence: Weakness['evidence']; habit?: string }
export interface TrainingSession {
  source?: string;
  id: string; weakness: Weakness; stage: string; difficulty: number;
  results: { outcome: string; hints: number; attempts: number; stage: string }[];
  suggestions: string[];
  mission: string;
  learning: { status: string; independent: number; message: string };
  exercise: { id: string; fen: string; initial_fen: string; player_color: 'w' | 'b'; attempts: number; hints: number;
    revealed: boolean; complete: boolean; feedback: string; last_move?: { from: string; to: string };
    mode?: 'full_game'; game_result?: 'win' | 'loss' | 'draw' | 'ended' | null;
    opportunities?: number; skill_successes?: number; missed_opportunities?: number; move_history?: string[];
    coaching?: { phase: string; level: number; text: string; rings: string[]; arrows: string[][]; needs_demo: boolean;
      preview_fen?: string; demo_move?: { from: string; to: string }; suggested_lesson?: string;
      demo_index?: number; demo_frames?: { fen: string; text: string; move: { from: string; to: string } }[];
      lesson?: { topic: string; question: string; explanation: string; passed: boolean } };
    reflection?: { san: string; from: string; to: string; preview_fen: string; kind: string; response?: string; help?: string };
    messages: { role: string; content: string }[] };
}
export async function improveRequest<T>(user: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${BASE}/api/improve${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'Content-Type': 'application/json', 'X-User-Id': user },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(90000),
  });
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status}). Please retry.`);
  }
  return response.json();
}
