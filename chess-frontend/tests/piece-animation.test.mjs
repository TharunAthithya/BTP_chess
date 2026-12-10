import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { registerHooks } from 'node:module';
import { readFileSync, existsSync } from 'node:fs';
import ts from 'typescript';
import React, { act } from 'react';
import * as THREE from 'three';
import { createRoot, extend } from '@react-three/fiber';

// Exercise real R3F reconciliation and actual piece objects without a GPU.
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
globalThis.requestAnimationFrame = () => 0;
globalThis.cancelAnimationFrame = () => {};
const hooks = registerHooks({
  resolve(specifier, context, next) {
    if (specifier.startsWith('.') && context.parentURL?.includes('/src/')) {
      for (const suffix of ['.ts', '.tsx', '/index.ts']) {
        const url = new URL(specifier + suffix, context.parentURL);
        if (existsSync(url)) return next(url.href, context);
      }
    }
    return next(specifier, context);
  },
  load(url, context, next) {
    if (/\.tsx?$/.test(url)) {
      let source = readFileSync(new URL(url), 'utf8');
      source = source.replaceAll('import.meta.env', '({})');
      // Optional negative control: reproduce the old declarative position reset.
      if (process.env.ANIMATION_BASELINE === '1' && url.endsWith('/ChessPiece3D.tsx')) {
        source = source.replace('name={`piece-${piece.id}`}', 'position={initialPosition.current}');
      }
      return { format: 'module', shortCircuit: true, source: ts.transpileModule(source, {
        compilerOptions: { module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 },
      }).outputText };
    }
    return next(url, context);
  },
});
const { ChessPiece3D } = await import('../src/components/chess/ChessPiece3D.tsx');
const { GameState } = await import('../src/chess/gameState.ts');
const { ChessBoard3D } = await import('../src/components/chess/ChessBoard3D.tsx');
extend(THREE);
after(() => hooks.deregister());

test('reordering pieces after a pawn move never resets an already developed knight', async () => {
  const canvas = { width: 800, height: 800, style: {}, addEventListener() {}, removeEventListener() {} };
  const gl = { render() {}, setSize() {}, setPixelRatio() {}, domElement: canvas,
    xr: { isPresenting: false, addEventListener() {}, removeEventListener() {}, setAnimationLoop() {} } };
  const root = createRoot(canvas);
  await root.configure({ gl, frameloop: 'never', size: { width: 800, height: 800, top: 0, left: 0 } });
  const game = new GameState();
  const refs = new Map();
  async function render() {
    await act(async () => root.render(React.createElement('group', null,
      game.getBoardPieces().map(piece => React.createElement(ChessPiece3D, {
        key: piece.id, piece, ref: object => { if (object) refs.set(piece.id, object); },
      })))));
  }
  await render();
  for (const san of ['e4', 'e5', 'Nf3', 'Nc6', 'Bc4', 'Nf6']) {
    assert.ok(game.makeMove(san));
    await render();
    // Settle at the frame loop's target; subsequent renders must preserve it.
    for (const p of game.getBoardPieces()) refs.get(p.id).position.set('abcdefgh'.indexOf(p.square[0]) - 3.5, .055, 3.5 - (Number(p.square[1]) - 1));
  }
  const before = new Map([...refs].map(([id, object]) => [id, { object, position: object.position.clone() }]));
  assert.ok(game.makeMove('d3'));
  await render();
  for (const p of game.getBoardPieces()) {
    assert.equal(refs.get(p.id), before.get(p.id).object, `${p.square} was remounted`);
    assert.ok(refs.get(p.id).position.equals(before.get(p.id).position), `${p.type} on ${p.square} reset during reconciliation`);
  }
  await act(async () => root.unmount());
});

test('coordinates belong to folding panels and their ink faces inward when closed', async () => {
  globalThis.document = { createElement: () => ({ width: 128, height: 128,
    getContext: () => ({ fillText() {} }) }) };
  const canvas = { width: 800, height: 800, style: {}, addEventListener() {}, removeEventListener() {} };
  const gl = { render() {}, setSize() {}, setPixelRatio() {}, domElement: canvas,
    xr: { isPresenting: false, addEventListener() {}, removeEventListener() {}, setAnimationLoop() {} } };
  const root = createRoot(canvas);
  let scene;
  await root.configure({ gl, frameloop: 'never', size: { width: 800, height: 800, top: 0, left: 0 }, onCreated: state => { scene = state.scene; } });
  await act(async () => root.render(React.createElement(ChessBoard3D, { folding: true })));
  scene.updateMatrixWorld(true);
  const coordinates = [];
  scene.traverse(object => { if (object.name.startsWith('coordinate-')) coordinates.push(object); });
  assert.equal(coordinates.length, 32);
  for (const mark of coordinates) {
    assert.equal(mark.material.side, THREE.FrontSide);
    const panel = mark.parent.parent;
    assert.ok(['board-wing-left', 'board-center', 'board-wing-right'].includes(panel.name));
    if (panel.name !== 'board-center') {
      const normal = new THREE.Vector3(0, 0, 1).transformDirection(mark.matrixWorld);
      assert.ok(normal.y < -.99, 'closed wing ink must face inward');
    }
  }
  await act(async () => root.unmount());
  delete globalThis.document;
});
