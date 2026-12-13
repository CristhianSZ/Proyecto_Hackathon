// Graba una ejecución real del banco local con una base de demo aislada.
import { chromium } from 'playwright';
import { mkdir, rename, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

await mkdir('recordings/.raw', { recursive: true });
const browser = await chromium.launch({ channel: 'msedge', headless: true });
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: 'recordings/.raw', size: { width: 1920, height: 1080 } } });
const page = await context.newPage();
const video = page.video();
const start = Date.now();
const markers = [];
const mark = (name) => markers.push({ name, seconds: (Date.now() - start) / 1000 });
try {
  await page.goto('http://127.0.0.1:8765/', { waitUntil: 'domcontentloaded' });
  await page.locator('#bench-run').scrollIntoViewIfNeeded();
  mark('banco-start');
  await page.waitForTimeout(1000);
  await page.locator('#bench-run').click();
  await page.locator('#bench-summary').getByText('17 de 17').waitFor({ timeout: 30000 });
  await page.waitForTimeout(9000);
  mark('banco-end');
} finally {
  await context.close();
  await browser.close();
}
await rename(await video.path(), resolve('recordings/banco-local.webm'));
await writeFile('recordings/banco-markers.json', JSON.stringify({ version: 1, video: 'recordings/banco-local.webm', markers }, null, 2));
