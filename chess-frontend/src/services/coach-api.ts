const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';

export interface MoveAnalysisPayload {
  fen: string;
  move: string;
  difficulty?: string;
  user_id: string;
}

export interface AnalyzeMoveResponse {
  analysis: any;
  coaching: any;
  coach_move: string | null;
}

export interface AIMoveResponse {
  coach_move: string;
  search_duration_ms: number;
  fen: string;
  bot_rating: number;
}

export const CoachAPI = {
  // Keep gameplay independent of the slower coaching analysis, as in the old frontend.
  async getAIMove(payload: Omit<MoveAnalysisPayload, 'move'>, signal?: AbortSignal): Promise<AIMoveResponse> {
    const res = await fetch(`${API_BASE_URL}/api/ai/move`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(15000)]) : AbortSignal.timeout(15000),
    });
    if (!res.ok) {
      throw new Error(`AI move failed with status: ${res.status}`);
    }
    return res.json();
  },

  async getAdaptiveStrength(user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/player/${encodeURIComponent(user_id)}/adaptive-strength`);
    if (!res.ok) throw new Error(`Adaptive strength failed with status: ${res.status}`);
    return res.json() as Promise<{ confidence: number; games_analyzed: number; trend: string; last_explanation: string }>;
  },

  // PHASE 3: PLAY MODE INTEGRATION
  async analyzeMove(payload: MoveAnalysisPayload): Promise<AnalyzeMoveResponse> {
    const res = await fetch(`${API_BASE_URL}/api/analyze-move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    if (!res.ok) {
        throw new Error(`Analyze Move failed with status: ${res.status}`);
    }
    return res.json();
  },

  // PHASE 4: GAME HISTORY PERSISTENCE
  async reviewGame(payload: { pgn: string, user_id: string, player_color: string, white_time_left: number, black_time_left: number, outcome: 'win' | 'draw' | 'loss', bot_rating: number | null }) {
    const res = await fetch(`${API_BASE_URL}/api/review-game`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    if (!res.ok) {
        throw new Error(`Review Game failed with status: ${res.status}`);
    }
    return res.json();
  },

  // PHASE 5: LEARN MODE
  async explainAllMoves(fen: string, difficulty: string, user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/learning/explain-all-moves`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ fen, difficulty, user_id })
    });
    if (!res.ok) {
        throw new Error(`Learning Explain failed inside Learn mode.`);
    }
    return res.json();
  },
  
  async getPlayerGames(user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/player/${user_id}/games`, {
        method: 'GET'
    });
    if (!res.ok) return null;
    return res.json();
  },
  
  // PHASE 6: IMPROVE MODE 
  async getPlayerSkills(user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/player/${user_id}/skills`, {
        method: 'GET'
    });
    if (!res.ok) return null;
    return res.json();
  },

  async getPlayerDNA(user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/player/${user_id}/dna`, {
        method: 'GET'
    });
    if (!res.ok) return null;
    return res.json();
  },

  async getCoachingJourney(user_id: string) {
    const res = await fetch(`${API_BASE_URL}/api/player/${user_id}/coaching-journey`, {
        method: 'GET'
    });
    if (!res.ok) return null;
    return res.json();
  }
};
