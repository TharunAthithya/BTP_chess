/** Turns the engine scores in a game review into what the evaluation bar shows. */
export interface ScoredMove { player_color: string; evaluation_before_cp: number; evaluation_after_cp: number }

const MATE = 20000;       // the backend stores "mate in N" as 20000 - 50 * N
const MATE_STEP = 50;
const NORMAL_LIMIT = 2000; // ordinary scores are clamped to this

/** Score for White, in hundredths of a pawn, after `ply` moves. Null when the review has no such move. */
export function whiteScore(moves: ScoredMove[], ply: number): number | null {
  const move = moves[ply === 0 ? 0 : ply - 1];
  if (!move) return null;
  const score = ply === 0 ? move.evaluation_before_cp : move.evaluation_after_cp;
  if (!Number.isFinite(score)) return null;
  return (move.player_color === 'white' ? score : -score) || 0;   // stored from the mover's side; avoid -0
}

/** Short cost of a move for the review list: "cost 1.3 pawns", "allowed checkmate". */
export function costWords(move: ScoredMove): string {
  const { evaluation_before_cp: before, evaluation_after_cp: after } = move;
  if (before < -NORMAL_LIMIT) return '';
  if (after < -NORMAL_LIMIT) return 'allowed checkmate';
  if (before > NORMAL_LIMIT) return after > NORMAL_LIMIT ? '' : 'missed checkmate';
  return before - after >= 10 ? `cost ${((before - after) / 100).toFixed(1)} pawns` : '';
}

/** ['Nf3', 'd5', 'e5'] from Black's move 3 becomes '3… Nf3 4. d5 e5'. */
export function numberedLine(line: string[], moveNumber: number, color: string): string {
  const offset = color === 'black' ? 1 : 0;
  return line.map((san, i) => {
    const ply = i + offset, n = moveNumber + Math.floor(ply / 2);
    return ply % 2 === 0 ? `${n}. ${san}` : i === 0 ? `${n}… ${san}` : san;
  }).join(' ');
}

export interface EvaluationView { whiteShare: number; label: string; words: string }

/** `score` is White's; the label is the player's: "+" always means good for you. */
export function describeScore(score: number, mine: 'w' | 'b'): EvaluationView {
  const size = Math.abs(score);
  const ahead = (score > 0) === (mine === 'w') ? 'You' : 'Aura';
  if (size > NORMAL_LIMIT) {
    const mateIn = Math.max(0, Math.round((MATE - size) / MATE_STEP));
    return {
      whiteShare: score > 0 ? 100 : 0,
      label: mateIn ? `M${mateIn}` : '#',
      words: mateIn ? `${ahead} can force mate` : `${ahead} won by checkmate`,
    };
  }
  const label = (size / 100).toFixed(1);
  const whiteShare = Math.min(96, Math.max(4, 100 / (1 + Math.exp(-0.00368 * score))));
  const words = size < 50 ? 'Even game' : `${ahead} ${ahead === 'You' ? 'are' : 'is'} ${size < 150 ? 'slightly better' : size < 400 ? 'better' : 'winning'}`;
  return { whiteShare, label: label === '0.0' ? label : `${ahead === 'You' ? '+' : '−'}${label}`, words };
}
