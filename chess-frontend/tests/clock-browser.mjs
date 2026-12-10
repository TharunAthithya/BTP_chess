// Run against the Vite dev server: PLAYWRIGHT_MODULE may point to a bundled installation.
import { createRequire } from 'node:module';
import assert from 'node:assert/strict';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, channel: process.env.CLOCK_BROWSER_CHANNEL || 'msedge' });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.CLOCK_TEST_URL || 'http://127.0.0.1:5174');
  await page.locator('#btn-play').click();
  await page.getByRole('heading', { name: 'New Game', exact: true }).waitFor({ timeout: 30000 });
  await page.evaluate(async () => {
    // Use Vite's current module URL, including its HMR timestamp, to share the UI store.
    const source = await (await fetch('/src/App.tsx')).text();
    const moduleUrl = source.match(/from ["']([^"']*store\/gameStore[^"']*)["']/)[1];
    window.clockTestStore = (await import(moduleUrl)).useGameStore;
    const storeSource = await (await fetch(moduleUrl)).text();
    const apiUrl = storeSource.match(/from ["']([^"']*services\/coach-api[^"']*)["']/)[1];
    window.clockTestAPI = (await import(apiUrl)).CoachAPI;
  });
  const results = await page.evaluate(async () => {
    const store = window.clockTestStore;
    const CoachAPI = window.clockTestAPI;
    const originalNow = Date.now;
    const originalMove = CoachAPI.getAIMove;
    const originalReview = CoachAPI.reviewGame;
    let now = 100000;
    Date.now = () => now;
    CoachAPI.reviewGame = async () => ({});
    const config = { timeControl: '3+2', playAs: 'w', botStrength: 'beginner' };
    const results = [];
    try {
      CoachAPI.getAIMove = async () => { now += 3000; return { coach_move: 'e5' }; };
      store.getState().startMatch(config);
      store.getState().handleTimeout();
      results.push(['initial control', store.getState().whiteTime === 180 && store.getState().blackTime === 180 && store.getState().matchActive]);
      now += 5000;
      store.getState().selectSquare('e2');
      store.getState().selectSquare('e4');
      await Promise.resolve();
      results.push(['both turns and increments', store.getState().whiteTime === 177 && store.getState().blackTime === 179 && store.getState().currentTurn === 'w']);
      store.getState().startMatch(config);
      now += 181000;
      store.getState().submitMove({ from: 'e2', to: 'e4' });
      results.push(['expired human cannot move or regain increment', store.getState().status === 'timeout' && store.getState().whiteTime === 0 && store.getState().moveHistory.length === 0]);
      store.getState().handleTimeout();
      results.push(['finished time stays frozen', store.getState().blackTime === 180 && store.getState().turnStartedAt === null]);
      CoachAPI.getAIMove = async () => { now += 181000; return { coach_move: 'e5' }; };
      store.getState().startMatch(config);
      store.getState().submitMove({ from: 'e2', to: 'e4' });
      await Promise.resolve();
      results.push(['expired bot response rejected', store.getState().status === 'timeout' && store.getState().blackTime === 0 && store.getState().moveHistory.length === 1]);
      store.getState().resetGame();
      results.push(['reset clears clock', store.getState().whiteTime === 0 && store.getState().blackTime === 0 && store.getState().turnStartedAt === null]);
    } finally {
      Date.now = originalNow;
      CoachAPI.getAIMove = originalMove;
      CoachAPI.reviewGame = originalReview;
    }
    store.getState().startMatch({ ...config, timeControl: '10+0' });
    return results;
  });
  for (const [name, passed] of results) { assert.ok(passed, name); console.log(`PASS ${name}`); }
  await page.waitForTimeout(1200);
  await page.screenshot({ path: '../backend/scratch/clock-updated.png' });
  await page.evaluate(async () => {
    const store = window.clockTestStore;
    const CoachAPI = window.clockTestAPI;
    CoachAPI.getAIMove = () => new Promise(() => {});
    CoachAPI.reviewGame = async () => ({});
    store.getState().submitMove({ from: 'e2', to: 'e4' });
  });
  await page.waitForTimeout(500);
  await page.screenshot({ path: '../backend/scratch/clock-black-turn.png' });
  await page.evaluate(async () => {
    const store = window.clockTestStore;
    store.setState({ turnStartedAt: Date.now() - 601000 });
    store.getState().handleTimeout();
  });
  await page.getByRole('alert').getByText('Black ran out of time').waitFor({ timeout: 5000 });
  assert.equal(await page.getByRole('heading', { name: 'New Game', exact: true }).count(), 0);
  console.log('PASS timeout result remains visible');
  assert.deepEqual(errors, [], 'browser runtime errors');
  console.log('PASS browser runtime and screenshot');
} finally { await browser.close(); }

