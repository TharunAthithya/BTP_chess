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

  await page.getByRole('button', { name: 'Black', exact: true }).click();
  await page.getByRole('button', { name: 'START MATCH', exact: true }).click();
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 1);
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().currentTurn), 'b');
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().matchConfig.actualPlayerColor), 'b');
  await page.screenshot({ path: '../backend/scratch/play-black-ready.png' });
  await page.waitForTimeout(1500); // Let the board complete its Black-side rotation.
  await page.mouse.click(665, 612);
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().selectedSquare), 'e7');
  await page.mouse.click(670, 463);
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 3);
  console.log('PASS real backend: White opening, Black input, White reply');
  await page.evaluate(async () => {
    const s = window.clockTestStore;
    window.originalBotMove = window.clockTestAPI.getAIMove;
    window.clockTestAPI.getAIMove = async () => { throw Error('Simulated outage'); };
    s.getState().startMatch({timeControl:'3+2',playAs:'b',botStrength:'intermediate'});
    await Promise.resolve();
    if (!s.getState().engineError || s.getState().turnStartedAt !== null) throw Error('Failed request clock not paused');
    window.clockTestAPI.getAIMove = window.originalBotMove;
  });
  await page.getByRole('button', { name: 'Retry move', exact: true }).click();
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 1 && !window.clockTestStore.getState().aiThinking);
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().engineError), false);
  console.log('PASS bot failure pauses clock and Retry resumes Black game');
  await page.waitForTimeout(1200);
  await page.mouse.move(665, 612);
  await page.mouse.down();
  await page.mouse.move(670, 463, { steps: 10 });
  await page.mouse.up();
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 3);
  console.log('PASS Black drag-to-move on the rotated board');
  const stale = await page.evaluate(async () => {
    const s = window.clockTestStore;
    let resolveOld;
    window.clockTestAPI.getAIMove = () => new Promise(resolve => {resolveOld = resolve;});
    s.getState().startMatch({timeControl:'10+0',playAs:'b',botStrength:'beginner'});
    s.getState().startMatch({timeControl:'10+0',playAs:'w',botStrength:'beginner'});
    resolveOld({coach_move:'e4'});
    await Promise.resolve();
    window.clockTestAPI.getAIMove = window.originalBotMove;
    return s.getState().moveHistory.length === 0 && !s.getState().aiThinking && s.getState().currentTurn === 'w';
  });
  assert.ok(stale, 'stale opening response changed new game');
  console.log('PASS stale opening cannot modify a replacement game');
  await page.waitForTimeout(1500);
  await page.mouse.click(775, 612);
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().selectedSquare), 'e2');
  await page.mouse.click(770, 463);
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 2);
  console.log('PASS White click-to-move regression');
  await page.evaluate(() => {
    const random = Math.random;
    try {
      Math.random = () => 0.75;
      window.clockTestStore.getState().startMatch({timeControl:'10+0',playAs:'random',botStrength:'intermediate'});
    } finally { Math.random = random; }
  });
  await page.waitForFunction(() => window.clockTestStore.getState().moveHistory.length === 1);
  assert.equal(await page.evaluate(() => window.clockTestStore.getState().matchConfig.actualPlayerColor), 'b');
  console.log('PASS Random resolving to Black requests White opening');
  assert.deepEqual(errors, []);
} finally { await browser.close(); }

