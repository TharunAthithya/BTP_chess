import { useState, useCallback } from 'react';

export interface ArrowAnnotation {
  startSquare: string;
  endSquare: string;
  color: string;
}

export function useAnnotations() {
  const [arrows, setArrows] = useState<ArrowAnnotation[]>([]);
  const [squareHighlights, setSquareHighlights] = useState<Record<string, string>>({});
  const [currentColor, setCurrentColor] = useState<string>('#aa3bff'); // Theme purple accent by default

  const colorPalette = ['#aa3bff', '#ef4444', '#3b82f6', '#22c55e', '#f59e0b'];

  const toggleSquareHighlight = useCallback((square: string, color?: string) => {
    const targetColor = color || currentColor;
    setSquareHighlights((prev) => {
      const next = { ...prev };
      if (next[square] === targetColor) {
        delete next[square];
      } else {
        next[square] = targetColor;
      }
      return next;
    });
  }, [currentColor]);

  const addArrow = useCallback((startSquare: string, endSquare: string, color?: string) => {
    if (startSquare === endSquare) return;
    const arrowColor = color || currentColor;
    setArrows((prev) => {
      // Remove duplicate if exists
      const filtered = prev.filter(
        (a) => !(a.startSquare === startSquare && a.endSquare === endSquare)
      );
      return [...filtered, { startSquare, endSquare, color: arrowColor }];
    });
  }, [currentColor]);

  const removeArrow = useCallback((startSquare: string, endSquare: string) => {
    setArrows((prev) =>
      prev.filter((a) => !(a.startSquare === startSquare && a.endSquare === endSquare))
    );
  }, []);

  const undoLastAnnotation = useCallback(() => {
    if (arrows.length > 0) {
      setArrows((prev) => prev.slice(0, prev.length - 1));
    } else {
      const keys = Object.keys(squareHighlights);
      if (keys.length > 0) {
        const lastKey = keys[keys.length - 1];
        setSquareHighlights((prev) => {
          const next = { ...prev };
          delete next[lastKey];
          return next;
        });
      }
    }
  }, [arrows, squareHighlights]);

  const clearAllAnnotations = useCallback(() => {
    setArrows([]);
    setSquareHighlights({});
  }, []);

  return {
    arrows,
    squareHighlights,
    currentColor,
    setCurrentColor,
    colorPalette,
    toggleSquareHighlight,
    addArrow,
    removeArrow,
    undoLastAnnotation,
    clearAllAnnotations,
    setArrows,
  };
}
