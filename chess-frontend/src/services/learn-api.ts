const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
export interface Mastery {
  estimate: number | null; lower_bound: number; target: number; confidence: string;
  opportunities: number; ready: boolean; retention_checked: boolean; review_due: boolean;
  performance: number | null;
}
export interface TierState {
  tier: number; name: string; completed: boolean; unlocked: boolean; retention: string;
  solved: number; required: number; last_practised: number | null;
}
export type SkillGroup = 'Fundamentals' | 'Opening' | 'Middlegame' | 'Tactics' | 'Endgame';
export interface Skill {
  tags?: string[]; key: string; name: string; category: string; tagline: string; level: number; session_id: string | null; mastery: Mastery;
  group: SkillGroup; difficulty: 1 | 2 | 3; piece: string; motif: string; starter: 'new' | 'rules' | 'regular' | null;
  idea: string; habit: string; tiers: TierState[]; updated_at: string | null; lesson_passed: boolean;
}
export interface LearnSession {
  source?: string;
  review_mode?: string;
  version?: number;
  tier?: number;
  tiers?: TierState[];
  stage_progress?: { completed: number; required: number; percent: number; ready: boolean; summary: string; detail: string;
    items: { key: string; label: string; completed: number; required: number }[] } | null;
  id: string; skill: string; level: number; definition: Skill; mastery: Mastery; habit: string;
  results: { outcome: string; level: number }[];
  exercise: {
    id: string; fen: string; initial_fen: string; player_color: 'w' | 'b'; phase: 'demo' | 'practice';
    complete: boolean; feedback: string; guided_start?: boolean; attempts: number; hints: number; nudges?: number; plies: number; achieved: boolean; pattern?: string;
    mode?: 'full_game'; game_result?: 'win' | 'loss' | 'draw' | 'ended' | null;
    skill_successes?: number; missed_opportunities?: number; opportunities?: number; move_history?: string[];
    rings?: string[]; last_move?: { from: string; to: string }; demo_index: number;
    checkpoint?: { found: string[]; passed: boolean; question: string };
    lesson?: {
      index: number; passed: boolean; feedback: string;
      steps: { title: string; text: string; fen: string; rings: string[]; arrows: string[][]; move?: { from: string; to: string } }[];
      choices: { id: string; text: string }[];
    };
    demo_frames?: { fen: string; text: string; rings: string[]; move: { from: string; to: string } }[];
    reflection?: { preview_fen: string; from: string; to: string; san: string; reason: string; response?: string };
    messages: { role: string; content: string }[];
    explain?: { start_fen: string; summary: string; frames: { san: string; from: string; to: string; fen: string; by: 'you' | 'opponent'; note: string }[] };
  };
}
export async function learnRequest<T>(user: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}/api/learn${path}`, {
    method: body === undefined ? 'GET' : 'POST', headers: { 'Content-Type': 'application/json', 'X-User-Id': user },
    body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(90000),
  });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Learning is temporarily unavailable. Please retry.');
  }
  return res.json();
}
