import { useState, useCallback } from 'react';
import { Chess } from 'chess.js';

export interface MoveNode {
  id: string;
  moveNumber: number;
  color: 'w' | 'b';
  san: string;
  from: string;
  to: string;
  fen: string;
}

export function useMoveHistory(_gameRef: React.RefObject<Chess>) {
  const [history, setHistory] = useState<MoveNode[]>([]);
  const [previewIndex, setPreviewIndex] = useState<number | null>(null);

  const addMove = useCallback((san: string, from: string, to: string, fen: string) => {
    setHistory((prev) => {
      const ply = prev.length + 1;
      const moveNumber = Math.ceil(ply / 2);
      const color: 'w' | 'b' = ply % 2 === 1 ? 'w' : 'b';
      const newNode: MoveNode = {
        id: `move-${ply}-${san}-${Date.now()}`,
        moveNumber,
        color,
        san,
        from,
        to,
        fen,
      };
      return [...prev, newNode];
    });
    setPreviewIndex(null);
  }, []);

  const resetHistory = useCallback(() => {
    setHistory([]);
    setPreviewIndex(null);
  }, []);

  const rewindToMove = useCallback((index: number | null) => {
    setPreviewIndex(index);
  }, []);

  const popLastMove = useCallback(() => {
    setHistory((prev) => {
      if (prev.length === 0) return prev;
      return prev.slice(0, prev.length - 1);
    });
    setPreviewIndex(null);
  }, []);

  return {
    history,
    previewIndex,
    addMove,
    resetHistory,
    rewindToMove,
    popLastMove,
  };
}
