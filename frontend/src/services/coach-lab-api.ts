export interface HistoryDashboardStats {
  games_played: number;
  guided_training_sessions: number;
  match_sessions: number;
  total_opportunities: number;
  resolved_opportunities: number;
  correct_opportunities: number;
  missed_opportunities: number;
  partial_opportunities: number;
  unknown_opportunities: number;
  recognition_rate: number;
  interventions_count: number;
  demonstrations_count: number;
  retries_count: number;
  successful_retries: number;
  retry_success_rate: number;
  repeated_errors_count: number;
}

export interface SkillStats {
  skill_id: string;
  opportunity_count: number;
  resolved_opportunity_count: number;
  correct_count: number;
  missed_count: number;
  partial_count: number;
  unknown_count: number;
  recognition_rate: number;
  intervention_count: number;
  retry_count: number;
  retry_success_rate: number;
}

export interface PlayerHistoryProfile {
  stats: HistoryDashboardStats;
  skill_stats: SkillStats[];
}

export interface HistoryEvent {
  event_id: number;
  timestamp: string;
  player_id: string;
  session_id: string;
  mode: string;
  event_type: string;
  skill_id: string;
  related_entity_id: string;
  summary: string;
  payload: any;
}

export interface CoachingSessionHistory {
  session_id: string;
  player_id: string;
  status: string;
  game_mode: string;
  started_at: string;
  updated_at: string;
  completed_at: string | null;
  session_summary: any;
}

export class CoachLabApi {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  async getDashboard(playerId: string): Promise<PlayerHistoryProfile> {
    const res = await fetch(`${this.baseUrl}/api/history/players/${playerId}/dashboard`);
    if (!res.ok) throw new Error("Failed to load dashboard stats");
    return res.json();
  }

  async getEvents(playerId: string, limit: number = 100): Promise<HistoryEvent[]> {
    const res = await fetch(`${this.baseUrl}/api/history/players/${playerId}/events?limit=${limit}`);
    if (!res.ok) throw new Error("Failed to load events");
    const data = await res.json();
    return data.events;
  }

  async getTrace(entityId: string): Promise<HistoryEvent[]> {
    const res = await fetch(`${this.baseUrl}/api/history/trace/${entityId}`);
    if (!res.ok) throw new Error("Failed to load trace");
    const data = await res.json();
    return data.events;
  }

  async getSessions(playerId: string, limit: number = 20): Promise<CoachingSessionHistory[]> {
    const res = await fetch(`${this.baseUrl}/api/history/players/${playerId}/sessions?limit=${limit}`);
    if (!res.ok) throw new Error("Failed to load sessions");
    const data = await res.json();
    return data.sessions;
  }
}
