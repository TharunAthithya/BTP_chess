import * as THREE from 'three';

export const CinematicState = {
  LANDING: 'LANDING',
  PLAY_CLICKED: 'PLAY_CLICKED',
  WORLD_TRANSITION: 'WORLD_TRANSITION',
  CHESS_ENVIRONMENT_READY: 'CHESS_ENVIRONMENT_READY',
  MAT_UNROLLING: 'MAT_UNROLLING',
  BOARD_READY: 'BOARD_READY',
  PIECES_APPEARING: 'PIECES_APPEARING',
  PIECES_READY: 'PIECES_READY',
  SITTING: 'SITTING',
  PLAYING: 'PLAYING',
} as const;

export type CinematicState = typeof CinematicState[keyof typeof CinematicState];

export type CinematicStateValue = CinematicState;

export interface SceneRefs {
  landingGroup: React.RefObject<THREE.Group | null>;
  chessGroup: React.RefObject<THREE.Group | null>;
  camera: React.RefObject<THREE.PerspectiveCamera | null>;
  matMesh: React.RefObject<THREE.Mesh | null>;
}
