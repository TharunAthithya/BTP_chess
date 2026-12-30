import assert from 'node:assert/strict';
import { after, beforeEach, test } from 'node:test';
import { createServer } from 'vite';

const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' });
const originalStorage = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: { getItem: () => null, setItem() {} } });
const { useGameStore: store } = await server.ssrLoadModule('/src/store/gameStore.ts');
const { usePlaySettings } = await server.ssrLoadModule('/src/store/playSettings.ts');
const { premoveTargets } = await server.ssrLoadModule('/src/chess/premove.ts');
const originalFetch = globalThis.fetch;
const config = { timeControl: '10+0', playAs: 'w', botRating: null };
const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const s = () => store.getState();
let replies = [];
/** Aura's next answer arrives only when the test says so. */
const answer = async (move) => {
  replies.shift()(new Response(JSON.stringify({ coach_move: move, bot_rating: 1200 }), { status: 200 }));
  await new Promise(resolve => setTimeout(resolve, 30));
};
beforeEach(() => {
  replies = [];
  globalThis.fetch = () => new Promise(resolve => { replies.push(resolve); });
  usePlaySettings.setState({ premove: true, autoQueen: false });
  s().resetGame(); s().startMatch(config);
});
after(async () => {
  s().resetGame(); globalThis.fetch = originalFetch;
  if (originalStorage) Object.defineProperty(globalThis, 'localStorage', originalStorage); else delete globalThis.localStorage;
  await server.close();
});

test('a pre-move is played as soon as Aura answers', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().selectSquare('g1'); s().selectSquare('f3');
  assert.deepEqual(s().premoves, [{ from: 'g1', to: 'f3' }]);
  assert.deepEqual(s().moveHistory, ['e4']);
  await answer('e5');
  assert.deepEqual(s().moveHistory, ['e4', 'e5', 'Nf3']);
  assert.deepEqual(s().premoves, []);
  assert.equal(s().aiThinking, true);   // Aura is already answering the pre-move
});

test('an impossible pre-move is dropped and the player keeps the turn', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().selectSquare('e4'); s().selectSquare('d5');   // only legal if Aura plays there
  await answer('e5');
  assert.deepEqual(s().moveHistory, ['e4', 'e5']);
  assert.deepEqual(s().premoves, []);
  assert.equal(s().currentTurn, 'w');
  s().submitMove({ from: 'd2', to: 'd4' });
  assert.equal(s().moveHistory.at(-1), 'd4');
});

test('dragging onto an own piece plans a recapture', async () => {
  s().submitMove({ from: 'e2', to: 'e4' }); await answer('d5');
  s().submitMove({ from: 'b1', to: 'c3' });
  s().addPremove('c3', 'e4');
  await answer('dxe4');
  assert.equal(s().moveHistory.at(-1), 'Nxe4');
});

test('a pre-move can be cancelled, replaced and is cleared by undo', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().selectSquare('g1'); s().selectSquare('f3');
  s().selectSquare('d5');                            // an empty square cancels
  assert.deepEqual(s().premoves, []);
  s().addPremove('g1', 'f3'); s().clearPremoves();
  assert.deepEqual(s().premoves, []);
  s().addPremove('g1', 'g5');                        // not a knight move
  assert.deepEqual(s().premoves, []);
  s().addPremove('g1', 'f3'); s().undo();
  assert.deepEqual(s().premoves, []);
  assert.deepEqual(s().moveHistory, []);
});

test('a piece picked up while Aura thinks becomes a normal selection', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().selectSquare('d1');
  await answer('e5');
  assert.equal(s().selectedSquare, 'd1');
  assert.deepEqual([...s().legalTargets].sort(), ['e2', 'f3', 'g4', 'h5']);
});

test('pre-moves work before the first move as Black and can be switched off', async () => {
  replies = []; s().startMatch({ ...config, playAs: 'b' });
  await new Promise(resolve => setTimeout(resolve, 80));
  s().selectSquare('e7'); s().selectSquare('e5');
  await answer('e4');
  assert.deepEqual(s().moveHistory, ['e4', 'e5']);
  usePlaySettings.setState({ premove: false });
  s().selectSquare('g8');
  assert.equal(s().selectedSquare, null);
});

test('resigning, a new game and a failed answer clear the pre-move', async () => {
  s().submitMove({ from: 'e2', to: 'e4' }); s().addPremove('g1', 'f3');
  await answer('e4');                                // illegal answer from the engine
  assert.equal(s().engineError, true);
  assert.deepEqual(s().premoves, []);
  s().startMatch(config);
  s().submitMove({ from: 'e2', to: 'e4' }); s().addPremove('g1', 'f3');
  s().startMatch(config);
  assert.deepEqual(s().premoves, []);
  s().submitMove({ from: 'e2', to: 'e4' }); s().addPremove('g1', 'f3');
  s().resign();
  assert.deepEqual(s().premoves, []);
});

test('promotion pre-moves use the picker unless a queen is automatic', async () => {
  const line = ['a4', 'b5', 'axb5', 'a6', 'bxa6', 'Nc6', 'a7', 'Rb8'];
  for (const automatic of [false, true]) {
    usePlaySettings.setState({ autoQueen: automatic });
    replies = []; s().startMatch(config);
    for (let i = 0; i < line.length - 1; i++) s().engine.makeMove(line[i]);
    s().syncFromEngine(); void s().requestBotMove();
    s().addPremove('a7', 'a8');
    await answer('Rb8');
    if (automatic) assert.equal(s().moveHistory.at(-1), 'a8=Q');
    else {
      assert.deepEqual(s().promotionMove, { from: 'a7', to: 'a8' });
      s().confirmPromotion('n');
      assert.equal(s().moveHistory.at(-1), 'a8=N');
    }
  }
});

test('targets follow how each piece moves, including castling rights', () => {
  const at = (type, color, square) => ({ type, color, square, id: 'x' });
  assert.deepEqual(premoveTargets(at('p', 'w', 'a2'), START).sort(), ['a3', 'a4', 'b3']);
  assert.deepEqual(premoveTargets(at('p', 'b', 'e6'), START).sort(), ['d5', 'e5', 'f5']);
  assert.deepEqual(premoveTargets(at('n', 'w', 'a1'), START).sort(), ['b3', 'c2']);
  assert.equal(premoveTargets(at('q', 'w', 'd4'), START).length, 27);
  assert.ok(premoveTargets(at('k', 'w', 'e1'), START).includes('g1'));
  assert.ok(!premoveTargets(at('k', 'w', 'e1'), START.replace('KQkq', 'kq')).includes('g1'));
});

const at = square => { const p = s().pieces.find(x => x.square === square); return p && p.color + p.type; };

test('several pre-moves are shown on the board and played one per turn', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  for (const [from, to] of [['g1', 'f3'], ['f3', 'g5'], ['f1', 'c4'], ['d2', 'd3'], ['e1', 'g1']]) { s().selectSquare(from); s().selectSquare(to); }
  assert.equal(s().premoves.length, 5);
  assert.deepEqual([at('g5'), at('c4'), at('g1'), at('f1'), at('h1'), at('e1')], ['wn', 'wb', 'wk', 'wr', undefined, undefined]);
  assert.deepEqual(s().moveHistory, ['e4']);
  for (const reply of ['e5', 'a6', 'b6', 'g6', 'h6']) await answer(reply);
  assert.deepEqual(s().moveHistory.filter((_, i) => i % 2 === 0), ['e4', 'Nf3', 'Ng5', 'Bc4', 'd3', 'O-O']);
  assert.deepEqual(s().premoves, []);
  assert.deepEqual(s().pieces.map(p => p.square).sort(), s().engine.getBoardPieces().map(p => p.square).sort());
});

test('one impossible pre-move drops the rest and restores the real board', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().addPremove('e4', 'd5'); s().addPremove('g1', 'f3');
  await answer('e5');
  assert.deepEqual(s().premoves, []);
  assert.deepEqual([at('e4'), at('g1'), at('d5'), s().currentTurn], ['wp', 'wn', undefined, 'w']);
});

test('a captured piece cannot carry on its pre-moves', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().addPremove('d1', 'g4'); s().addPremove('g4', 'g7'); s().addPremove('a2', 'a3');
  await answer('d5'); await answer('Bxg4');
  assert.deepEqual(s().moveHistory, ['e4', 'd5', 'Qg4', 'Bxg4']);
  assert.deepEqual(s().premoves, []);
  assert.equal(at('a2'), 'wp');
});

test('a wrong click keeps the queue; cancel, undo and a lost connection restore the board', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().addPremove('g1', 'f3'); s().addPremove('b1', 'c3');
  s().addPremove('a1', 'b3');
  s().selectSquare('d2'); s().selectSquare('h6');
  assert.equal(s().premoves.length, 2);
  s().clearPremoves();
  assert.deepEqual([at('g1'), at('b1'), at('f3')], ['wn', 'wn', undefined]);
  s().addPremove('g1', 'f3'); s().undo();
  assert.equal(at('g1'), 'wn');
  s().submitMove({ from: 'e2', to: 'e4' }); s().addPremove('g1', 'f3');
  await new Promise(resolve => setTimeout(resolve, 5));
  replies.at(-1)(new Response('{}', { status: 500 }));
  await new Promise(resolve => setTimeout(resolve, 30));
  assert.deepEqual([s().engineError, s().premoves.length, at('g1')], [true, 0, 'wn']);
});

test('a piece picked up between pre-moves stays picked up', async () => {
  s().submitMove({ from: 'e2', to: 'e4' });
  s().addPremove('g1', 'f3'); s().selectSquare('b1');
  await answer('e5');
  assert.equal(s().selectedSquare, 'b1');
  s().selectSquare('c3');
  await answer('d6');
  assert.equal(s().moveHistory.at(-1), 'Nc3');
});
