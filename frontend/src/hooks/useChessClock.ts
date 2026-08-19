import { useState, useEffect, useRef, useCallback } from 'react';
import { Chess } from 'chess.js';

export interface UseChessClockOptions {
  gameRef: React.RefObject<Chess>;
  activeTurn: 'w' | 'b';
  isGameOver: boolean;
  initialTimeSeconds?: number;
  incrementSeconds?: number;
  onTimeForfeit?: (losingColor: 'w' | 'b') => void;
}

export function calculateNewTime(
  currentRemaining: number,
  increment: number,
  _elapsed: number = 0
): number {
  return currentRemaining + increment;
}

export function useChessClock({
  activeTurn,
  isGameOver,
  initialTimeSeconds = 300,
  incrementSeconds = 0,
  onTimeForfeit,
}: UseChessClockOptions) {
  const [whiteTime, setWhiteTime] = useState(initialTimeSeconds);
  const [blackTime, setBlackTime] = useState(initialTimeSeconds);
  const [increment, setIncrement] = useState(incrementSeconds);
  const [isMuted, setIsMuted] = useState(false);

  const prevTurnRef = useRef<'w' | 'b'>(activeTurn);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (isGameOver) return;
    if (prevTurnRef.current !== activeTurn) {
      const lastTurn = prevTurnRef.current;
      if (lastTurn === 'w') {
        setWhiteTime((prev) => calculateNewTime(prev, increment));
      } else {
        setBlackTime((prev) => calculateNewTime(prev, increment));
      }
      prevTurnRef.current = activeTurn;
    }
  }, [activeTurn, increment, isGameOver]);

  useEffect(() => {
    if (isGameOver) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }

    timerRef.current = setInterval(() => {
      if (activeTurn === 'w') {
        setWhiteTime((prev) => {
          if (prev <= 1) {
            if (timerRef.current) clearInterval(timerRef.current);
            onTimeForfeit?.('w');
            return 0;
          }
          return prev - 1;
        });
      } else {
        setBlackTime((prev) => {
          if (prev <= 1) {
            if (timerRef.current) clearInterval(timerRef.current);
            onTimeForfeit?.('b');
            return 0;
          }
          return prev - 1;
        });
      }
    }, 1000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [activeTurn, isGameOver, onTimeForfeit]);

  const resetClock = useCallback(
    (seconds: number = initialTimeSeconds, inc: number = incrementSeconds) => {
      setWhiteTime(seconds);
      setBlackTime(seconds);
      setIncrement(inc);
    },
    [initialTimeSeconds, incrementSeconds]
  );

  return {
    whiteTime,
    blackTime,
    increment,
    setIncrement,
    isMuted,
    setIsMuted,
    resetClock,
  };
}
