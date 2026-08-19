import { useState, useMemo } from 'react';
import { Chess, type Square } from 'chess.js';

export interface UseBoardPresentationOptions {
  gameRef: React.RefObject<Chess>;
  gameFen: string;
  selectedSquare: string | null;
  premove: { source: string; target: string } | null;
  premoveSource: string | null;
  lastMove: { from: string; to: string } | null;
  customHighlights: Record<string, string>;
}

export function useBoardPresentation({
  gameRef,
  gameFen,
  selectedSquare,
  premove,
  premoveSource,
  lastMove,
  customHighlights,
}: UseBoardPresentationOptions) {
  const [boardOrientation, setBoardOrientationState] = useState<'white' | 'black'>(() => {
    const saved = localStorage.getItem('aura_board_orientation');
    return saved === 'black' ? 'black' : 'white';
  });

  const toggleBoardOrientation = () => {
    setBoardOrientationState((prev) => {
      const next = prev === 'white' ? 'black' : 'white';
      localStorage.setItem('aura_board_orientation', next);
      return next;
    });
  };

  const [showNotation, setShowNotation] = useState<boolean>(() => {
    const saved = localStorage.getItem('aura_show_notation');
    return saved !== 'false';
  });

  const toggleShowNotation = () => {
    setShowNotation((prev) => {
      const next = !prev;
      localStorage.setItem('aura_show_notation', String(next));
      return next;
    });
  };

  const squareStyles = useMemo(() => {
    const styles: Record<string, React.CSSProperties> = {};
    const game = gameRef.current;
    if (!game) return styles;

    Object.entries(customHighlights).forEach(([sq, color]) => {
      styles[sq] = {
        backgroundColor: color,
        opacity: 0.7,
      };
    });

    if (lastMove) {
      styles[lastMove.from] = {
        ...styles[lastMove.from],
        backgroundColor: 'rgba(170, 59, 255, 0.35)',
        animation: 'fadeInHighlight 0.25s ease-in-out',
      };
      styles[lastMove.to] = {
        ...styles[lastMove.to],
        backgroundColor: 'rgba(170, 59, 255, 0.45)',
        animation: 'fadeInHighlight 0.25s ease-in-out',
      };
    }

    if (game.inCheck()) {
      const currentTurn = game.turn();
      const board = game.board();
      for (let r = 0; r < 8; r++) {
        for (let c = 0; c < 8; c++) {
          const piece = board[r][c];
          if (piece && piece.type === 'k' && piece.color === currentTurn) {
            const sq = piece.square;
            styles[sq] = {
              ...styles[sq],
              boxShadow: 'inset 0 0 15px 4px #ef4444, 0 0 15px #ef4444',
              backgroundColor: 'rgba(239, 68, 68, 0.4)',
              transition: 'all 0.2s ease',
            };
          }
        }
      }
    }

    if (premoveSource) {
      styles[premoveSource] = {
        ...styles[premoveSource],
        border: '2px dashed #f59e0b',
        backgroundColor: 'rgba(245, 158, 11, 0.25)',
      };
    }
    if (premove) {
      styles[premove.source] = {
        ...styles[premove.source],
        border: '2px dashed #f59e0b',
        backgroundColor: 'rgba(245, 158, 11, 0.25)',
      };
      styles[premove.target] = {
        ...styles[premove.target],
        border: '2px dashed #f59e0b',
        backgroundColor: 'rgba(245, 158, 11, 0.35)',
      };
    }

    if (selectedSquare) {
      styles[selectedSquare] = {
        ...styles[selectedSquare],
        backgroundColor: 'rgba(59, 130, 246, 0.4)',
      };

      const moves = game.moves({ square: selectedSquare as Square, verbose: true });
      moves.forEach((move) => {
        const isCapture = move.captured || move.flags.includes('e');
        if (isCapture) {
          styles[move.to] = {
            ...styles[move.to],
            background:
              'radial-gradient(transparent 0%, transparent 45%, rgba(239, 68, 68, 0.8) 45%, rgba(239, 68, 68, 0.8) 70%, transparent 70%)',
            borderRadius: '50%',
            animation: 'scaleInDot 0.15s ease-out',
          };
        } else {
          styles[move.to] = {
            ...styles[move.to],
            background: 'radial-gradient(circle, rgba(34, 197, 94, 0.85) 25%, transparent 26%)',
            animation: 'scaleInDot 0.15s ease-out',
          };
        }
      });
    }

    return styles;
  }, [gameRef, gameFen, selectedSquare, premove, premoveSource, lastMove, customHighlights]);

  return {
    boardOrientation,
    setBoardOrientation: setBoardOrientationState,
    toggleBoardOrientation,
    showNotation,
    toggleShowNotation,
    squareStyles,
  };
}
