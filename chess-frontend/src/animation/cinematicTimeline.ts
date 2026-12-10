import gsap from 'gsap';
import * as THREE from 'three';
import { CinematicState } from '../types/cinematic.types';
import { boardTheme } from '../theme';
import { playBoardUnfoldSound } from '../services/soundEffects';

interface TimelineRefs {
  landingGroup: THREE.Group;
  chessGroup: THREE.Group;
  camera: THREE.PerspectiveCamera;
  pieceRefs: Map<string, THREE.Group>;
  matRef: THREE.Mesh;
}

// A single cancellable timeline owns the hinges, pieces, clock and camera.
export function buildCinematicTimeline(refs: TimelineRefs, onState: (state: CinematicState) => void) {
  const { landingGroup, chessGroup, camera, pieceRefs, matRef } = refs;
  const tl = gsap.timeline({ paused: true });
  const left = chessGroup.getObjectByName('board-wing-left')!;
  const right = chessGroup.getObjectByName('board-wing-right')!;
  const clock = chessGroup.getObjectByName('clock-reveal')!;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const groups = [...pieceRefs.values()].sort((a,b) => b.position.z-a.position.z || a.position.x-b.position.x);
  tl.set(left.rotation, {z:-Math.PI}, 0).set(right.rotation, {z:Math.PI}, 0)
    .set(groups.map(g=>g.position), {y:-1.6}, 0)
    .set(clock.position, {y:1.2,x:.5}, 0);
  if (matRef) tl.set(matRef, {visible:false}, 0);
  tl.call(()=>onState(CinematicState.WORLD_TRANSITION), [], 0)
    .to(landingGroup.position, {x:-36,duration:1.8,ease:'power2.inOut'},0)
    .to(chessGroup.position, {x:0,duration:1.8,ease:'power2.inOut'},0)
    .to(camera.position, {y:9.5,z:8.5,duration:1.8,ease:'power2.inOut'},0)
    .to(camera.rotation, {x:-.84,duration:1.8,ease:'power2.inOut'},0)
    .call(()=>onState(CinematicState.MAT_UNROLLING),[],1.9)
    .call(() => playBoardUnfoldSound(reduced ? 2.1 / 30 : 2.1), [], 2)
    .to([left.rotation,right.rotation], {z:0,duration:2.1,ease:'power2.inOut'},2)
    .call(()=>onState(CinematicState.BOARD_READY),[],4.1)
    .call(()=>onState(CinematicState.PIECES_APPEARING),[],4.2)
    .to(groups.map(g=>g.position), {y:.055,duration:.7,stagger:.028,ease:'back.out(1.15)'},4.2)
    .to(clock.position, {x:0,y:0,duration:1.2,ease:'power3.out'},4.2)
    .call(()=>onState(CinematicState.PIECES_READY),[],5.9)
    .call(()=>onState(CinematicState.SITTING),[],6)
    .to(camera.position, {x:1.1,y:boardTheme.camera.SEATED_POSITION[1],z:boardTheme.camera.SEATED_POSITION[2],duration:1.3,ease:'power2.inOut'},6)
    .to(camera.rotation, {x:boardTheme.camera.SEATED_ROTATION_X,duration:1.3,ease:'power2.inOut'},6)
    .call(()=>onState(CinematicState.PLAYING),[],7.35);
  if (reduced) tl.timeScale(30);
  return tl;
}
