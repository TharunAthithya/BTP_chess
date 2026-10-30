import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createServer } from 'vite';
import * as THREE from 'three';

const server = await createServer({cacheDir:'node_modules/.vite-fold-test',server:{middlewareMode:true,hmr:false},appType:'custom',ssr:{noExternal:['gsap']}});
const {buildCinematicTimeline} = await server.ssrLoadModule('/src/animation/cinematicTimeline.ts');
const {GameState} = await server.ssrLoadModule('/src/chess/gameState.ts');
globalThis.window = {matchMedia:()=>({matches:false})};
after(()=>server.close());

test('quarter wings open simultaneously before pieces and clock rise; timeline cancellation is complete',()=>{
  const chessGroup = new THREE.Group();
  const parts = ['board-wing-left','board-wing-right','clock-reveal'].map(name=>{const g=new THREE.Group();g.name=name;chessGroup.add(g);return g;});
  const pieceRefs = new Map(Array.from({length:32},(_,i)=>[String(i),new THREE.Group()]));
  const tl = buildCinematicTimeline({chessGroup,landingGroup:new THREE.Group(),camera:new THREE.PerspectiveCamera(),pieceRefs,matRef:new THREE.Mesh()},()=>{});
  tl.seek(.01);
  assert.ok(Math.abs(parts[0].rotation.z+Math.PI)<.001);
  assert.ok(Math.abs(parts[1].rotation.z-Math.PI)<.001);
  tl.seek(3);
  assert.ok(Math.abs(parts[0].rotation.z+parts[1].rotation.z)<.001);
  assert.ok(parts[1].rotation.z>0 && parts[1].rotation.z<Math.PI);
  assert.ok([...pieceRefs.values()].every(g=>g.position.y<0));
  tl.seek(4.1);
  assert.ok(Math.abs(parts[0].rotation.z)<.001 && Math.abs(parts[1].rotation.z)<.001);
  tl.seek(4.55);
  assert.ok(parts[2].position.y>0 && parts[2].position.y<1.2);
  assert.ok([...pieceRefs.values()].some(g=>g.position.y>-.5));
  tl.seek(7.4);
  assert.ok([...pieceRefs.values()].every(g=>Math.abs(g.position.y-.055)<.001));
  assert.equal(parts[2].position.y,0);
  tl.kill();
  assert.equal(tl.parent,null);
});

test('piece identities survive normal moves, captures, castling and promotion',()=>{
  const game=new GameState();
  const id=game.getBoardPieces().find(p=>p.square==='e2').id;
  for(const move of ['e4','d5','exd5']) assert.ok(game.makeMove(move));
  assert.equal(game.getBoardPieces().find(p=>p.square==='d5').id,id);
  const castle=new GameState('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1');
  const rook=castle.getBoardPieces().find(p=>p.square==='h1').id;
  assert.ok(castle.makeMove('O-O'));
  assert.equal(castle.getBoardPieces().find(p=>p.square==='f1').id,rook);
  const promotion=new GameState('7k/P7/8/8/8/8/8/7K w - - 0 1');
  const pawn=promotion.getBoardPieces().find(p=>p.square==='a7').id;
  assert.ok(promotion.makeMove('a8=Q'));
  assert.equal(promotion.getBoardPieces().find(p=>p.square==='a8').id,pawn);
});
