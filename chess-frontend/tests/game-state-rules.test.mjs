import assert from 'node:assert/strict';
import { after, test } from 'node:test';
import { createServer } from 'vite';

const server = await createServer({ server: { middlewareMode: true }, appType: 'custom' });
const { GameState } = await server.ssrLoadModule('/src/chess/gameState.ts');

after(() => server.close());

test('supports standard and king-to-rook castling gestures on both sides', () => {
  const cases = [
    ['r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1', 'h1', 'g1', 'f1'],
    ['r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1', 'a1', 'c1', 'd1'],
    ['r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1', 'e8', 'h8', 'g8', 'f8'],
    ['r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1', 'e8', 'a8', 'c8', 'd8'],
  ];

  for (const [fen, from, rookSquare, kingDestination, rookDestination] of cases) {
    const game = new GameState(fen);
    assert.ok(game.legalMovesFrom(from).includes(rookSquare));
    const move = game.makeMove({ from, to: rookSquare });
    assert.ok(move);
    const pieces = game.getBoardPieces();
    assert.equal(pieces.find(piece => piece.square === kingDestination)?.type, 'k');
    assert.equal(pieces.find(piece => piece.square === rookDestination)?.type, 'r');
  }
});

test('does not offer or execute castling through check', () => {
  const game = new GameState('r3k2r/8/8/8/2b5/8/8/R3K2R w KQkq - 0 1');
  assert.ok(!game.legalMovesFrom('e1').includes('h1'));
  assert.equal(game.makeMove({ from: 'e1', to: 'h1' }), null);
});

test('supports en passant and every promotion choice', () => {
  const enPassant = new GameState('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1');
  assert.ok(enPassant.legalMovesFrom('e5').includes('d6'));
  assert.equal(enPassant.makeMove({ from: 'e5', to: 'd6' })?.flags, 'e');
  assert.ok(!enPassant.getBoardPieces().some(piece => piece.square === 'd5'));

  for (const promotion of ['q', 'r', 'b', 'n']) {
    const game = new GameState('4k3/P7/8/8/8/8/8/4K3 w - - 0 1');
    assert.ok(game.makeMove({ from: 'a7', to: 'a8', promotion }));
    assert.equal(game.getBoardPieces().find(piece => piece.square === 'a8')?.type, promotion);
  }
});

test('rejects moves that leave the king in check', () => {
  const game = new GameState('4r1k1/8/8/8/8/8/4R3/4K3 w - - 0 1');
  assert.ok(!game.legalMovesFrom('e2').includes('d2'));
  assert.equal(game.makeMove({ from: 'e2', to: 'd2' }), null);
});
