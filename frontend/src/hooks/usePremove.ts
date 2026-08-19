import { useState, useCallback, useEffect } from 'react';
import { Chess } from 'chess.js';

export interface Premove {
  source: string;
  target: string;
}

export interface UsePremoveOptions {
  gameRef: React.RefObject<Chess>;
  gameFen: string;
  playerColor: 'white' | 'black' | 'both';
  isGameOver: boolean;
  onExecuteMove: (sourceSquare: string, targetSquare: string, promotionPiece?: string) => boolean;
}

export function usePremove({
  gameRef,
  gameFen,
  playerColor,
  isGameOver,
  onExecuteMove,
}: UsePremoveOptions) {
  const [premove, setPremove] = useState<Premove | null>(null);
  const [premoveSource, setPremoveSource] = useState<string | null>(null);

  const clearPremove = useCallback(() => {
    setPremove(null);
    setPremoveSource(null);
  }, []);

  const handlePremoveSquareClick = useCallback(
    (square: string) => {
      if (isGameOver || playerColor === 'both') {
        clearPremove();
        return;
      }

      const game = gameRef.current;
      if (!game) return;

      const currentTurn = game.turn();
      const isPlayerTurn =
        (playerColor === 'white' && currentTurn === 'w') ||
        (playerColor === 'black' && currentTurn === 'b');

      // Premoves are ONLY allowed when it is NOT player's turn
      if (isPlayerTurn) {
        clearPremove();
        return;
      }

      if (!premoveSource) {
        setPremoveSource(square);
      } else if (premoveSource === square) {
        // Toggle off
        clearPremove();
      } else {
        // Queue single premove
        setPremove({ source: premoveSource, target: square });
        setPremoveSource(null);
      }
    },
    [gameRef, playerColor, isGameOver, premoveSource, clearPremove]
  );

  // Auto-execute premove when FEN changes and it becomes player's turn
  useEffect(() => {
    if (!premove || isGameOver) return;
    const game = gameRef.current;
    if (!game) return;

    const currentTurn = game.turn();
    const isPlayerTurn =
      playerColor === 'both' ||
      (playerColor === 'white' && currentTurn === 'w') ||
      (playerColor === 'black' && currentTurn === 'b');

    if (isPlayerTurn) {
      const { source, target } = premove;
      clearPremove();

      // Check if legal move in current position
      const moves = game.moves({ square: source as any, verbose: true });
      const isValid = moves.some((m) => m.to === target);

      if (isValid) {
        onExecuteMove(source, target);
      }
      // If illegal, silently discarded as required
    }
  }, [gameFen, premove, gameRef, playerColor, isGameOver, onExecuteMove, clearPremove]);

  return {
    premove,
    premoveSource,
    clearPremove,
    handlePremoveSquareClick,
    setPremove,
  };
}
