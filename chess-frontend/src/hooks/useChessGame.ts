import { useCallback } from 'react';
import { useGameStore } from '../store/gameStore';
import { useCinematicStore } from '../store/cinematicStore';
import { CinematicState } from '../types/cinematic.types';

export function useChessGame() {
  const { selectSquare, clearSelection, resetGame, selectedSquare, legalTargets, currentTurn, status, lastMove, moveHistory, pieces } = useGameStore();
  const cinematicState = useCinematicStore((s) => s.state);

  const isInteractive = cinematicState === CinematicState.PLAYING;

  const handleSquareClick = useCallback(
    (square: string) => {
      if (!isInteractive) return;
      selectSquare(square);
    },
    [isInteractive, selectSquare]
  );

  const handleReset = useCallback(() => {
    clearSelection();
    resetGame();
  }, [clearSelection, resetGame]);

  return {
    isInteractive,
    pieces,
    selectedSquare,
    legalTargets,
    currentTurn,
    status,
    lastMove,
    moveHistory,
    handleSquareClick,
    handleReset,
  };
}
