import assert from 'node:assert/strict';
import { after, beforeEach, test } from 'node:test';
import { createServer } from 'vite';

const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' });
const { useGameStore: store } = await server.ssrLoadModule('/src/store/gameStore.ts');
const originalFetch = globalThis.fetch;
const originalStorage = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
Object.defineProperty(globalThis, 'localStorage', {
  configurable: true, value: { getItem: () => null },
});
const config = { timeControl: '10+0', playAs: 'w', botRating: null };
const response = (move) => new Response(JSON.stringify({ coach_move: move, bot_rating: 1200 }), { status: 200 });
const settle = async () => {
  for (let i = 0; i < 100 && store.getState().aiThinking; i++) {
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  assert.equal(store.getState().aiThinking, false);
};

beforeEach(() => store.getState().resetGame());
after(async () => {
  store.getState().resetGame();
  globalThis.fetch = originalFetch;
  if (originalStorage) Object.defineProperty(globalThis, 'localStorage', originalStorage);
  else delete globalThis.localStorage;
  await server.close();
});

test('bot replies on consecutive turns using the current FEN and fast move endpoint', async () => {
  const requests = [];
  globalThis.fetch = async (url, options) => {
    requests.push({ url, body: JSON.parse(options.body), fen: store.getState().engine.fen });
    return response(requests.length === 1 ? 'e5' : 'Nc6');
  };
  store.getState().startMatch(config);
  store.getState().submitMove({ from: 'e2', to: 'e4' });
  await settle();
  store.getState().submitMove({ from: 'g1', to: 'f3' });
  await settle();
  assert.deepEqual(store.getState().moveHistory, ['e4', 'e5', 'Nf3', 'Nc6']);
  for (const request of requests) {
    assert.ok(request.url.endsWith('/api/ai/move'));
    assert.deepEqual(request.body, {
      fen: request.fen, user_id: 'default_user',
    });
  }
  assert.equal(store.getState().currentTurn, 'w');
  assert.equal(store.getState().engineError, false);
});

test('bot opens automatically when the player chooses Black', async () => {
  globalThis.fetch = async () => response('e4');
  store.getState().startMatch({ ...config, playAs: 'b' });
  await new Promise(resolve => setTimeout(resolve, 80));
  await settle();
  assert.deepEqual(store.getState().moveHistory, ['e4']);
  assert.equal(store.getState().currentTurn, 'b');
});

test('old requests cannot clear the thinking state of a new game', async () => {
  let finishOld;
  let finishNew;
  globalThis.fetch = () => new Promise(resolve => { finishOld = resolve; });
  store.getState().startMatch(config);
  store.getState().submitMove({ from: 'e2', to: 'e4' });
  globalThis.fetch = () => new Promise(resolve => { finishNew = resolve; });
  store.getState().startMatch(config);
  store.getState().submitMove({ from: 'd2', to: 'd4' });
  finishOld(response('e5'));
  await new Promise(resolve => setTimeout(resolve, 20));
  assert.equal(store.getState().aiThinking, true);
  assert.deepEqual(store.getState().moveHistory, ['d4']);
  finishNew(response('d5'));
  await settle();
  assert.deepEqual(store.getState().moveHistory, ['d4', 'd5']);
});

test('invalid bot moves surface an error instead of silently freezing the turn', async () => {
  globalThis.fetch = async () => response('e4');
  store.getState().startMatch(config);
  store.getState().submitMove({ from: 'e2', to: 'e4' });
  await settle();
  assert.equal(store.getState().engineError, true);
  assert.deepEqual(store.getState().moveHistory, ['e4']);
});

test('failed requests from a previous game do not affect the new game', async () => {
  let fail;
  globalThis.fetch = () => new Promise((_, reject) => { fail = reject; });
  store.getState().startMatch(config);
  store.getState().submitMove({ from: 'e2', to: 'e4' });
  store.getState().startMatch(config);
  fail(new Error('Old connection failed'));
  await new Promise(resolve => setTimeout(resolve, 20));
  assert.equal(store.getState().engineError, false);
  assert.deepEqual(store.getState().moveHistory, []);
});
