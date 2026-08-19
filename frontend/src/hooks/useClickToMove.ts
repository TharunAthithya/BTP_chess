import { useState, useCallback } from 'react';
import { Chess, type Square } from 'chess.js';

export interface UseClickToMoveOptions {
  gameRef: React.RefObject<Chess>;
  playerColor: 'white' | 'black' | 'both';
  isGameOver: boolean;
  loading: boolean;
  chatLoading: boolean;
  learningLoading: boolean;
  onExecuteMove: (sourceSquare: string, targetSquare: string, promotionPiece?: string) => boolean;
  onCheckPromotion?: (sourceSquare: string, targetSquare: string) => boolean;
}

export function useClickToMove({
  gameRef,
  playerColor,
  isGameOver,
  loading,
  chatLoading,
  learningLoading,
  onExecuteMove,
  onCheckPromotion,
}: UseClickToMoveOptions) {
  const [selectedSquare, setSelectedSquare] = useState<string | null>(null);

  const clearSelection = useCallback(() => {
    setSelectedSquare(null);
  }, []);

  const handleSquareClick = useCallback(
    ({ square }: { square: string }) => {
      if (isGameOver || loading || chatLoading || learningLoading) {
        setSelectedSquare(null);
        return;
      }

      const game = gameRef.current;
      if (!game) return;

      const currentTurn = game.turn();
      const pieceOnSquare = game.get(square as Square);

      const isPlayerTurn =
        playerColor === 'both' ||
        (playerColor === 'white' && currentTurn === 'w') ||
        (playerColor === 'black' && currentTurn === 'b');

      if (!isPlayerTurn) {
        setSelectedSquare(null);
        return;
      }

      if (!selectedSquare) {
        if (pieceOnSquare && pieceOnSquare.color === currentTurn) {
          setSelectedSquare(square);
        }
        return;
      }

      if (selectedSquare === square) {
        setSelectedSquare(null);
        return;
      }

      if (pieceOnSquare && pieceOnSquare.color === currentTurn) {
        setSelectedSquare(square);
        return;
      }

      if (onCheckPromotion && onCheckPromotion(selectedSquare, square)) {
        setSelectedSquare(null);
        return;
      }

      onExecuteMove(selectedSquare, square);
      setSelectedSquare(null);
    },
    [
      selectedSquare,
      gameRef,
      playerColor,
      isGameOver,
      loading,
      chatLoading,
      learningLoading,
      onExecuteMove,
      onCheckPromotion,
    ]
  );

  return {
    selectedSquare,
    setSelectedSquare,
    clearSelection,
    handleSquareClick,
  };
}
