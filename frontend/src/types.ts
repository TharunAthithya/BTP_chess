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
