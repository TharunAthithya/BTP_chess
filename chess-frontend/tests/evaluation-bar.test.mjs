import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createServer } from 'vite';

const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' });
const { whiteScore, describeScore, costWords, numberedLine } = await server.ssrLoadModule('/src/chess/evaluation.ts');
after(() => server.close());

const moves = [
  { player_color: 'white', evaluation_before_cp: 30, evaluation_after_cp: -120 },
  { player_color: 'black', evaluation_before_cp: 120, evaluation_after_cp: 20000 },
];

test('scores are read from White’s side at every step of the replay', () => {
  assert.equal(whiteScore(moves, 0), 30);
  assert.equal(whiteScore(moves, 1), -120);
  assert.equal(whiteScore(moves, 2), -20000);
  assert.equal(whiteScore(moves, 3), null);
  assert.equal(whiteScore([], 0), null);
});

test('words follow the player’s colour', () => {
  assert.equal(describeScore(200, 'w').words, 'You are better');
  assert.equal(describeScore(200, 'b').words, 'Aura is better');
  assert.equal(describeScore(-90, 'b').words, 'You are slightly better');
  assert.equal(describeScore(200, 'w').label, '+2.0');
  assert.equal(describeScore(200, 'b').label, '−2.0');
  assert.equal(describeScore(-340, 'b').label, '+3.4');
  assert.equal(describeScore(10, 'w').words, 'Even game');
  assert.equal(describeScore(0, 'w').label, '0.0');
  assert.equal(describeScore(-3, 'w').label, '0.0');
});

test('move costs never show mate scores as pawns', () => {
  const cost = (before, after) => costWords({ player_color: 'white', evaluation_before_cp: before, evaluation_after_cp: after });
  assert.equal(cost(50, -80), 'cost 1.3 pawns');
  assert.equal(cost(43, -19950), 'allowed checkmate');
  assert.equal(cost(19900, 300), 'missed checkmate');
  assert.equal(cost(19900, 19800), '');
  assert.equal(cost(-19900, -19950), '');
});

test('mates fill the bar and ordinary scores never do', () => {
  assert.deepEqual(describeScore(19850, 'w'), { whiteShare: 100, label: 'M3', words: 'You can force mate' });
  assert.deepEqual(describeScore(-20000, 'w'), { whiteShare: 0, label: '#', words: 'Aura won by checkmate' });
  assert.equal(describeScore(0, 'w').whiteShare, 50);
  for (const score of [-2000, 2000]) {
    const { whiteShare } = describeScore(score, 'w');
    assert.ok(whiteShare > 0 && whiteShare < 100);
  }
});

test('lines carry move numbers from either side', () => {
  assert.equal(numberedLine(['Nf3', 'd5', 'e5'], 3, 'white'), '3. Nf3 d5 4. e5');
  assert.equal(numberedLine(['Nf6', 'd4', 'e5'], 3, 'black'), '3… Nf6 4. d4 e5');
});
