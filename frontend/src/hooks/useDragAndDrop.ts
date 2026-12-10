import { useCallback } from 'react';
import { Chess } from 'chess.js';

export interface UseDragAndDropOptions {
  gameRef: React.RefObject<Chess>;
  playerColor: 'white' | 'black' | 'both';
  isGameOver: boolean;
  loading: boolean;
  chatLoading: boolean;
  learningLoading: boolean;
  onExecuteMove: (sourceSquare: string, targetSquare: string, promotionPiece?: string) => boolean;
  onInvalidDrop?: () => void;
}

export function useDragAndDrop({
  gameRef,
  playerColor,
  isGameOver,
  loading,
  chatLoading,
  learningLoading,
  onExecuteMove,
  onInvalidDrop,
}: UseDragAndDropOptions) {
  const canDragPiece = useCallback(
    ({ piece, square }: { piece: { pieceType: string }; square: string | null }) => {
      if (!square || isGameOver || loading || chatLoading || learningLoading) return false;
      const game = gameRef.current;
      if (!game) return false;

      const pieceColor = piece.pieceType.charAt(0); // 'w' or 'b'
      const currentTurn = game.turn(); // 'w' or 'b'

      // Check if it's the turn of the piece being dragged
      if (pieceColor !== currentTurn) return false;

      // Check if current user is allowed to move this side
      if (playerColor === 'white' && currentTurn !== 'w') return false;
      if (playerColor === 'black' && currentTurn !== 'b') return false;

      return true;
    },
    [gameRef, playerColor, isGameOver, loading, chatLoading, learningLoading]
  );

  const handlePieceDrop = useCallback(
    ({ sourceSquare, targetSquare, piece }: { sourceSquare: string; targetSquare: string | null; piece: { pieceType: string } }) => {
      if (!targetSquare) {
        onInvalidDrop?.();
        return false;
      }
      const pType = piece.pieceType.charAt(1).toLowerCase();
      const isPawn = pType === 'p';
      const isPromotion =
        isPawn &&
        ((sourceSquare[1] === '7' && targetSquare[1] === '8') ||
          (sourceSquare[1] === '2' && targetSquare[1] === '1'));

      return onExecuteMove(sourceSquare, targetSquare, isPromotion ? 'q' : undefined);
    },
    [onExecuteMove, onInvalidDrop]
  );

  return {
    canDragPiece,
    handlePieceDrop,
  };
}
