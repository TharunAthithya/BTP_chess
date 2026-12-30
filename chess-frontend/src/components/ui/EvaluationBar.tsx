import type { CSSProperties } from 'react';
import { describeScore } from '../../chess/evaluation';

/** Who is ahead in the position on the board. The player's colour is always at the bottom. */
export function EvaluationBar({ score, mine }: { score: number; mine: 'w' | 'b' }) {
  const { whiteShare, label, words } = describeScore(score, mine);
  const myShare = mine === 'w' ? whiteShare : 100 - whiteShare;
  return <div className={`ph-eval is-${mine === 'w' ? 'white' : 'black'}`} role="img" aria-label={`Evaluation: ${words}, ${label}`} title={words}>
    <span className="ph-eval-label">{label}</span>
    <span className="ph-eval-track"><span className="ph-eval-mine" style={{ '--share': `${myShare}%` } as CSSProperties} /></span>
    <span className="ph-eval-words">{words}</span>
  </div>;
}
