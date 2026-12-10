import { CinematicState } from '../types/cinematic.types';

// Ordered sequence of states
export const STATE_SEQUENCE: CinematicState[] = [
  CinematicState.LANDING,
  CinematicState.PLAY_CLICKED,
  CinematicState.WORLD_TRANSITION,
  CinematicState.CHESS_ENVIRONMENT_READY,
  CinematicState.MAT_UNROLLING,
  CinematicState.BOARD_READY,
  CinematicState.PIECES_APPEARING,
  CinematicState.PIECES_READY,
  CinematicState.SITTING,
  CinematicState.PLAYING,
];

// Expected timing for each state transition (relative to PLAY_CLICKED)
export const STATE_TIMINGS: Record<CinematicState, number> = {
  [CinematicState.LANDING]: -1,
  [CinematicState.PLAY_CLICKED]: 0,
  [CinematicState.WORLD_TRANSITION]: 0.1,
  [CinematicState.CHESS_ENVIRONMENT_READY]: 2.0,
  [CinematicState.MAT_UNROLLING]: 2.2,
  [CinematicState.BOARD_READY]: 3.6,
  [CinematicState.PIECES_APPEARING]: 3.8,
  [CinematicState.PIECES_READY]: 5.2,
  [CinematicState.SITTING]: 5.3,
  [CinematicState.PLAYING]: 7.0,
};

export function isStateAfter(current: CinematicState, target: CinematicState): boolean {
  return STATE_SEQUENCE.indexOf(current) >= STATE_SEQUENCE.indexOf(target);
}

export function isStateBefore(current: CinematicState, target: CinematicState): boolean {
  return STATE_SEQUENCE.indexOf(current) < STATE_SEQUENCE.indexOf(target);
}
