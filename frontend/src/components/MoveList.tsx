import React, { useEffect, useRef } from 'react';
import type { MoveNode } from '../hooks/useMoveHistory';
import './MoveList.css';

interface MoveListProps {
  history: MoveNode[];
  previewIndex: number | null;
  onSelectMove: (index: number | null) => void;
}

export const MoveList: React.FC<MoveListProps> = ({ history, previewIndex, onSelectMove }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const activeMoveRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    activeMoveRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [history.length, previewIndex]);

  const movePairs: { moveNumber: number; white?: MoveNode; whiteIdx?: number; black?: MoveNode; blackIdx?: number }[] = [];

  history.forEach((node, idx) => {
    if (node.color === 'w') {
      movePairs.push({
        moveNumber: node.moveNumber,
        white: node,
        whiteIdx: idx,
      });
    } else {
      if (movePairs.length > 0 && movePairs[movePairs.length - 1].moveNumber === node.moveNumber) {
        movePairs[movePairs.length - 1].black = node;
        movePairs[movePairs.length - 1].blackIdx = idx;
      } else {
        movePairs.push({
          moveNumber: node.moveNumber,
          black: node,
          blackIdx: idx,
        });
      }
    }
  });

  const currentIdx = previewIndex !== null ? previewIndex : history.length - 1;

  return (
    <div className="move-list-card" aria-label="Game Move List">
      <div className="move-list-header">
        <h4>📋 Move History</h4>
        {previewIndex !== null && (
          <button className="btn-ghost-action live-btn" onClick={() => onSelectMove(null)}>
            ▶ Live Position
          </button>
        )}
      </div>

      <div className="move-list-scrollable" ref={containerRef}>
        {movePairs.length === 0 ? (
          <div className="empty-move-list">No moves played yet</div>
        ) : (
          <table className="move-table">
            <thead>
              <tr>
                <th className="num-col">#</th>
                <th className="move-col">White</th>
                <th className="move-col">Black</th>
              </tr>
            </thead>
            <tbody>
              {movePairs.map((pair) => (
                <tr key={pair.moveNumber}>
                  <td className="num-col">{pair.moveNumber}.</td>
                  <td className="move-col">
                    {pair.white && (
                      <button
                        ref={pair.whiteIdx === currentIdx ? activeMoveRef : undefined}
                        className={`move-btn ${pair.whiteIdx === currentIdx ? 'active' : ''}`}
                        onClick={() => onSelectMove(pair.whiteIdx!)}
                      >
                        {pair.white.san}
                      </button>
                    )}
                  </td>
                  <td className="move-col">
                    {pair.black && (
                      <button
                        ref={pair.blackIdx === currentIdx ? activeMoveRef : undefined}
                        className={`move-btn ${pair.blackIdx === currentIdx ? 'active' : ''}`}
                        onClick={() => onSelectMove(pair.blackIdx!)}
                      >
                        {pair.black.san}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
