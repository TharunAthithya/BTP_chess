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
  return Math.max(0, currentRemaining + increment);
}

export function useChessClock({
  activeTurn,
  isGameOver,
  initialTimeSeconds = 300,
  incrementSeconds = 0,
  onTimeForfeit,
}: UseChessClockOptions) {
  const [whiteTime, setWhiteTime] = useState<number>(initialTimeSeconds);
  const [blackTime, setBlackTime] = useState<number>(initialTimeSeconds);
  const [increment, setIncrement] = useState<number>(incrementSeconds);
  const [isMuted, setIsMuted] = useState<boolean>(false);

  const prevTurnRef = useRef<'w' | 'b'>(activeTurn);
  const lastTickTimeRef = useRef<number>(performance.now());
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const onTimeForfeitRef = useRef(onTimeForfeit);

  useEffect(() => {
    onTimeForfeitRef.current = onTimeForfeit;
  }, [onTimeForfeit]);

  // Handle turn transition & add increment
  useEffect(() => {
    if (isGameOver) return;
    if (prevTurnRef.current !== activeTurn) {
      const lastTurn = prevTurnRef.current;
      console.log(`[CLOCK] Turn transition: ${lastTurn.toUpperCase()} -> ${activeTurn.toUpperCase()} at T=${performance.now().toFixed(0)}ms`);
      
      if (lastTurn === 'w') {
        setWhiteTime((prev) => calculateNewTime(prev, increment));
      } else {
        setBlackTime((prev) => calculateNewTime(prev, increment));
      }
      prevTurnRef.current = activeTurn;
      lastTickTimeRef.current = performance.now();
    }
  }, [activeTurn, increment, isGameOver]);

  // High-precision ticker loop (100ms ticker for sub-second smooth countdown)
  useEffect(() => {
    if (isGameOver) {
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }

    lastTickTimeRef.current = performance.now();

    timerRef.current = setInterval(() => {
      const now = performance.now();
      const deltaSec = (now - lastTickTimeRef.current) / 1000;
      lastTickTimeRef.current = now;

      if (activeTurn === 'w') {
        setWhiteTime((prev) => {
          const nextTime = Math.max(0, prev - deltaSec);
          if (nextTime <= 0) {
            if (timerRef.current) clearInterval(timerRef.current);
            console.log(`[CLOCK] White forfeit at T=${now.toFixed(0)}ms`);
            onTimeForfeitRef.current?.('w');
            return 0;
          }
          return nextTime;
        });
      } else {
        setBlackTime((prev) => {
          const nextTime = Math.max(0, prev - deltaSec);
          if (nextTime <= 0) {
            if (timerRef.current) clearInterval(timerRef.current);
            console.log(`[CLOCK] Black forfeit at T=${now.toFixed(0)}ms`);
            onTimeForfeitRef.current?.('b');
            return 0;
          }
          return nextTime;
        });
      }
    }, 100);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [activeTurn, isGameOver]);

  // Method to adjust time (e.g. credit back non-chess network/LLM overhead while preserving engine thinking time)
  const adjustClockTime = useCallback((color: 'w' | 'b', addSeconds: number) => {
    if (color === 'w') {
      setWhiteTime((prev) => Math.max(0, prev + addSeconds));
    } else {
      setBlackTime((prev) => Math.max(0, prev + addSeconds));
    }
  }, []);

  const resetClock = useCallback(
    (seconds: number = initialTimeSeconds, inc: number = incrementSeconds) => {
      setWhiteTime(seconds);
      setBlackTime(seconds);
      setIncrement(inc);
      lastTickTimeRef.current = performance.now();
      console.log(`[CLOCK] Reset clocks to ${seconds}s (inc: ${inc}s)`);
    },
    [initialTimeSeconds, incrementSeconds]
  );

  return {
    whiteTime: Math.ceil(whiteTime),
    blackTime: Math.ceil(blackTime),
    rawWhiteTime: whiteTime,
    rawBlackTime: blackTime,
    increment,
    setIncrement,
    isMuted,
    setIsMuted,
    resetClock,
    adjustClockTime,
  };
}
