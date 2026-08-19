import React, { useState } from 'react';

interface GameReviewMoveDetail {
  move_number: number;
  player_color: string;
  player_move: string;
  best_move: string;
  evaluation_before_cp: number;
  evaluation_after_cp: number;
  centipawn_loss: number;
  classification: string;
  fen_before: string;
  fen_after: string;
}

interface TurningPoint {
  move_number: number;
  played_move: string;
  best_move: string;
  evaluation_before: number;
  evaluation_after: number;
  centipawn_loss: number;
  why_it_changed_the_game: string;
  better_continuation: string;
  practical_lesson: string;
}

interface GameReviewSummaryMove {
  move_number: number;
  player_color: string;
  played_move: string;
  centipawn_loss: number;
  classification: string;
}

interface GameReviewResult {
  opening_summary: string;
  middlegame_summary: string;
  endgame_summary: string;
  overall_accuracy: number;
  average_centipawn_loss: number;
  best_move: GameReviewSummaryMove | null;
  worst_move: GameReviewSummaryMove | null;
  overall_advice: string;
  moves_analysis: GameReviewMoveDetail[];
  turning_points: TurningPoint[];
}

interface GameReviewPanelProps {
  apiBaseUrl: string;
  difficulty: string;
  userId: string;
}

function getBadgeClass(cls: string): string {
  const c = cls.toLowerCase();
  if (['best', 'excellent', 'good'].includes(c)) return 'badge-success';
  if (['book', 'forced'].includes(c)) return 'badge-info';
  if (c === 'inaccuracy') return 'badge-warning';
  if (['mistake', 'blunder'].includes(c)) return 'badge-danger';
  return 'badge-neutral';
}

function formatEval(cp: number): string {
  const pawns = (cp / 100).toFixed(2);
  return cp >= 0 ? `+${pawns}` : pawns;
}

// Pure SVG evaluation chart - no external dependency
function EvalChart({ moves }: { moves: GameReviewMoveDetail[] }) {
  if (!moves || moves.length < 2) return null;
  const W = 560, H = 120, PAD = 12;
  const vals = moves.map(m => m.evaluation_after_cp);
  const minV = Math.max(-1000, Math.min(...vals));
  const maxV = Math.min(1000, Math.max(...vals));
  const range = Math.max(200, maxV - minV);

  const toX = (i: number) => PAD + (i / (vals.length - 1)) * (W - PAD * 2);
  const toY = (v: number) => {
    const clamped = Math.max(minV, Math.min(maxV, v));
    return PAD + (1 - (clamped - minV) / range) * (H - PAD * 2);
  };

  const zeroY = toY(0);
  const points = vals.map((v, i) => `${toX(i)},${toY(v)}`).join(' ');
  const areaPoints = `${toX(0)},${H - PAD} ${points} ${toX(vals.length - 1)},${H - PAD}`;

  return (
    <div className="eval-chart-wrap">
      <h4>📈 Evaluation Curve</h4>
      <svg viewBox={`0 0 ${W} ${H}`} className="eval-chart-svg" preserveAspectRatio="none">
        {/* Zero line */}
        <line x1={PAD} y1={zeroY} x2={W - PAD} y2={zeroY} stroke="rgba(255,255,255,0.15)" strokeWidth="1" strokeDasharray="4,4" />
        {/* Area fill */}
        <polygon points={areaPoints} fill="rgba(99,102,241,0.15)" />
        {/* Line */}
        <polyline points={points} fill="none" stroke="rgba(139,92,246,0.9)" strokeWidth="2" strokeLinejoin="round" />
        {/* Dots for blunders */}
        {moves.map((m, i) =>
          m.classification === 'blunder' ? (
            <circle key={i} cx={toX(i)} cy={toY(m.evaluation_after_cp)} r={4} fill="#ef4444" opacity={0.85} />
          ) : m.classification === 'mistake' ? (
            <circle key={i} cx={toX(i)} cy={toY(m.evaluation_after_cp)} r={3} fill="#f59e0b" opacity={0.8} />
          ) : null
        )}
      </svg>
      <div className="eval-chart-labels">
        <span>Move 1</span>
        <span>Move {moves.length}</span>
      </div>
    </div>
  );
}

export const GameReviewPanel: React.FC<GameReviewPanelProps> = ({ apiBaseUrl, difficulty, userId }) => {
  const [pgn, setPgn] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<GameReviewResult | null>(null);
  const [expandedTp, setExpandedTp] = useState<number | null>(null);

  async function handleReview() {
    if (!pgn.trim()) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await fetch(`${apiBaseUrl}/api/review-game`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pgn: pgn.trim(), difficulty, user_id: userId }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Review failed');
      }
      const data: GameReviewResult = await res.json();
      setResult(data);
    } catch (err: any) {
      setError(err.message || 'Failed to review game');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="panel-mode-view">
      <div className="panel-header">
        <h3>📋 Full Game Review</h3>
        <p className="panel-sub">Paste a PGN to get a complete Stockfish analysis + AI coaching summary.</p>
      </div>

      {!result && (
        <div className="pgn-input-area">
          <textarea
            className="pgn-textarea"
            placeholder={`Paste your PGN here, e.g.:\n1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 ...`}
            value={pgn}
            onChange={e => setPgn(e.target.value)}
            rows={7}
          />
          <button
            className="btn-aura-action"
            onClick={handleReview}
            disabled={loading || !pgn.trim()}
          >
            {loading ? '⏳ Analyzing...' : '🔍 Review Game'}
          </button>
          {error && <div className="panel-error" style={{ marginTop: '12px' }}><p>⚠️ {error}</p></div>}
        </div>
      )}

      {loading && (
        <div className="review-loading">
          <div className="gold-spinner" />
          <p>Running Stockfish analysis on all moves… this may take ~30 seconds.</p>
        </div>
      )}

      {result && (
        <div className="review-results">
          {/* Header Controls */}
          <div className="review-header-row">
            <div className="review-stat-row">
              <div className="review-stat-card"><span>Accuracy</span><strong style={{ color: 'var(--accent-emerald)' }}>{result.overall_accuracy.toFixed(1)}%</strong></div>
              <div className="review-stat-card"><span>Avg CPL</span><strong className="loss">{result.average_centipawn_loss.toFixed(1)} cp</strong></div>
              {result.best_move && <div className="review-stat-card"><span>Best Move</span><strong>#{result.best_move.move_number} {result.best_move.played_move}</strong></div>}
              {result.worst_move && <div className="review-stat-card"><span>Worst Move</span><strong className="loss">#{result.worst_move.move_number} {result.worst_move.played_move} ({result.worst_move.centipawn_loss}cp)</strong></div>}
            </div>
            <button className="btn-ghost-action" onClick={() => { setResult(null); setPgn(''); }}>↺ New Review</button>
          </div>

          {/* Eval Chart */}
          <EvalChart moves={result.moves_analysis} />

          {/* Phase Summaries */}
          <div className="phase-summaries-grid">
            <div className="coach-card better">
              <h4>♟️ Opening</h4>
              <p>{result.opening_summary}</p>
            </div>
            <div className="coach-card concept">
              <h4>⚔️ Middlegame</h4>
              <p>{result.middlegame_summary}</p>
            </div>
            <div className="coach-card">
              <h4>🏁 Endgame</h4>
              <p>{result.endgame_summary}</p>
            </div>
          </div>

          {/* Overall Advice */}
          <div className="coach-card" style={{ borderColor: 'var(--accent-violet)', marginTop: '12px' }}>
            <h4>💡 Overall Advice</h4>
            <p>{result.overall_advice}</p>
          </div>

          {/* Turning Points */}
          {result.turning_points.length > 0 && (
            <div className="exp-card" style={{ marginTop: '12px' }}>
              <h4>🔀 Turning Points ({result.turning_points.length})</h4>
              <div className="turning-points-list">
                {result.turning_points.map((tp, idx) => (
                  <div key={idx} className="tp-item" onClick={() => setExpandedTp(expandedTp === idx ? null : idx)}>
                    <div className="tp-header">
                      <span className="badge badge-danger">Move #{tp.move_number}</span>
                      <span><strong>{tp.played_move}</strong> → best was <strong>{tp.best_move}</strong></span>
                      <span className="loss">{tp.centipawn_loss} cp loss</span>
                      <span className="tp-toggle">{expandedTp === idx ? '▲' : '▼'}</span>
                    </div>
                    {expandedTp === idx && (
                      <div className="tp-body">
                        <p><strong>Why it changed the game:</strong> {tp.why_it_changed_the_game}</p>
                        <p><strong>Better continuation:</strong> {tp.better_continuation}</p>
                        <p><strong>Lesson:</strong> {tp.practical_lesson}</p>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Move-by-move table */}
          <div className="exp-card" style={{ marginTop: '12px' }}>
            <h4>📝 Move-by-Move Analysis</h4>
            <div className="move-table-wrap">
              <table className="move-table">
                <thead>
                  <tr><th>#</th><th>Color</th><th>Played</th><th>Best</th><th>Classification</th><th>CPL</th></tr>
                </thead>
                <tbody>
                  {result.moves_analysis.map((m, i) => (
                    <tr key={i} className={m.classification === 'blunder' ? 'row-blunder' : m.classification === 'mistake' ? 'row-mistake' : ''}>
                      <td>{m.move_number}</td>
                      <td>{m.player_color}</td>
                      <td><strong>{m.player_move}</strong></td>
                      <td>{m.best_move}</td>
                      <td><span className={`badge ${getBadgeClass(m.classification)}`}>{m.classification.toUpperCase()}</span></td>
                      <td className={m.centipawn_loss > 50 ? 'loss' : ''}>{m.centipawn_loss}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
