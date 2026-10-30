import { useCallback, useRef, useEffect } from 'react';
import * as THREE from 'three';
import { useCinematicStore } from '../store/cinematicStore';
import { useGameStore } from '../store/gameStore';
import { CinematicState } from '../types/cinematic.types';
import { buildCinematicTimeline } from '../animation/cinematicTimeline';
import { primeAudio, stopBoardUnfoldSound } from '../services/soundEffects';

export interface CinematicRefs {
  landingGroupRef: React.RefObject<THREE.Group | null>;
  chessGroupRef: React.RefObject<THREE.Group | null>;
  cameraRef: React.RefObject<THREE.PerspectiveCamera | null>;
  pieceRefsMap: React.MutableRefObject<Map<string, THREE.Group>>;
  matRef: React.RefObject<THREE.Mesh | null>;
}

export function useCinematicSequence(refs: CinematicRefs) {
  const { state, setState, lock, canPlay } = useCinematicStore();
  const { resetGame } = useGameStore();
  const timelineRef = useRef<gsap.core.Timeline | null>(null);
  useEffect(() => () => {
    timelineRef.current?.kill();
    stopBoardUnfoldSound();
    useCinematicStore.setState({ state: CinematicState.LANDING, isLocked: false });
  }, []);

  const startSequence = useCallback(() => {
    if (!canPlay()) return;

    if (!refs.landingGroupRef.current || !refs.chessGroupRef.current || !refs.cameraRef.current) {
      console.warn('Cannot start sequence: missing 3D refs');
      return;
    }

    lock();
    primeAudio();
    setState(CinematicState.PLAY_CLICKED);

    // Reset game state
    resetGame();

    // Build and play the master timeline
    const tl = buildCinematicTimeline(
      {
        landingGroup: refs.landingGroupRef.current,
        chessGroup: refs.chessGroupRef.current,
        camera: refs.cameraRef.current,
        pieceRefs: refs.pieceRefsMap.current,
        matRef: refs.matRef.current!,
      },
      (newState) => setState(newState)
    );

    timelineRef.current = tl;
    tl.play();
  }, [refs, canPlay, lock, setState, resetGame]);

  return {
    state,
    startSequence,
    isPlaying: state === CinematicState.PLAYING,
    isInCinematic: state !== CinematicState.LANDING && state !== CinematicState.PLAYING,
  };
}
