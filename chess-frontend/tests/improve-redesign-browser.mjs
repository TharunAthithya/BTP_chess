import { createRequire } from 'node:module';
import assert from 'node:assert/strict';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const browser = await chromium.launch({ headless: true, channel: process.env.IMPROVE_BROWSER_CHANNEL || 'msedge' });

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(process.env.IMPROVE_TEST_URL || 'http://127.0.0.1:5174/#improve');
  await page.evaluate(() => {
    localStorage.setItem('aura_user_id', 'tharun');
    sessionStorage.removeItem('improve:tharun');
  });
  await page.reload();
  await page.getByText('TODAY’S FOCUS', { exact: true }).waitFor();
  await page.getByText('WHAT THIS WEAKNESS MEANS', { exact: true }).waitFor();
  await page.getByText('HOW TO OVERCOME IT', { exact: true }).waitFor();
  await page.getByText('YOU ARE HERE', { exact: true }).waitFor();
  assert.equal(await page.getByText('How this is prioritized', { exact: true }).count(), 0);
  assert.equal(await page.getByText(/From your games/).count(), 0);
  assert.equal(await page.locator('.improve-checklist li').count(), 3);
  assert.equal(await page.locator('.improve-timeline li').count(), 5);
  await page.screenshot({ path: '../backend/scratch/improve-redesign-dashboard.png', fullPage: true });

  await page.getByRole('button', { name: /Continue training|Start practice/ }).first().click();
  await page.getByText('FRESH PRACTICE POSITION', { exact: true }).waitFor({ timeout: 35000 });
  await page.getByText('YOUR OBJECTIVE', { exact: true }).waitFor();
  assert.equal(await page.locator('[aria-label^="Interactive chessboard"]').count(), 1);
  assert.match(await page.locator('.improve-training-intro').innerText(), /LEVEL [123] OF 3/i);
  await page.locator('[aria-label^="Interactive chessboard"]').scrollIntoViewIfNeeded();
  await page.waitForTimeout(1800);
  await page.screenshot({ path: '../backend/scratch/improve-redesign-practice.png' });
  assert.deepEqual(errors, []);
  console.log('PASS focused explanation, action points, timeline, and fresh 3D practice board');
} finally {
  await browser.close();
}
