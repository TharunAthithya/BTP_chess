export interface AnalysisResult {
  fen_before: string;
  fen_after: string;
  player_color: string;
  player_move: string;
  best_move: string;
  evaluation_before_cp: number;
  evaluation_after_cp: number;
  centipawn_loss: number;
  classification: string;
  best_line: string[];
  played_move_line: string[];
}

export interface CoachingExplanation {
  move_assessment: string;
  summary: string;
  why_played_move_is_weaker: string;
  why_best_move_is_better: string;
  key_concept: string;
  practical_advice: string;
  confidence_note: string;
}

export interface AnalyzeMoveResponse {
  analysis: AnalysisResult;
  coaching: CoachingExplanation;
}

export interface PlayerProfile {
  user_id: string;
  rating: number;
  games_played: number;
  learning_level: string;
  difficulty: string;
  overall_accuracy: number;
  average_acpl: number;
  opening_accuracy: number;
  middlegame_accuracy: number;
  endgame_accuracy: number;
  aggression_score: number;
  piece_safety: number;
  king_safety: number;
  queen_safety: number;
  opening_rating: number;
  middlegame_rating: number;
  endgame_rating: number;
  tactical_rating: number;
  strategic_rating: number;
  preferred_openings: string[];
  preferred_piece_trades: string[];
  strengths: string[];
  weaknesses: string[];
  last_updated: string;
}

export interface CoachMemory {
  id: number;
  user_id: string;
  memory_text: string;
  category: string;
  importance_score: number;
  occurrence_count: number;
  created_at: string;
  last_updated: string;
}

export interface CacheLayerStats {
  count: number;
  hits: number;
  hit_ratio: number;
}

export interface OverallCacheMetrics {
  saved_gemini_calls: number;
  estimated_tokens_saved: number;
  estimated_cost_saved_usd: number;
  total_cache_records: number;
  average_lookup_time: string;
  expired_entries_removed: number;
  last_cleanup_time: string;
}

export interface CacheStatsResponse {
  engine_cache: CacheLayerStats;
  general_cache: CacheLayerStats;
  personalized_cache: CacheLayerStats;
  overall_metrics: OverallCacheMetrics;
}

export interface CandidateMoveExplanation {
  rank: number;
  move_san: string;
  evaluation_cp: number;
  classification: string;
  strategic_objective: string;
  pros: string[];
  cons: string[];
  pv_san: string[];
}

export interface LearningExplainResponse {
  fen: string;
  player_color: string;
  best_move: string;
  candidate_moves: CandidateMoveExplanation[];
  overall_position_summary: string;
  coaching_tip: string;
}

