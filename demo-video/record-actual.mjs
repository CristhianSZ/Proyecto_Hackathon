// Toma actual del laboratorio local; no captura credenciales ni llama a Bedrock.
import { chromium } from 'playwright';
import { mkdir, rename, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
await mkdir('recordings/.raw', { recursive: true });
const browser = await chromium.launch({ channel: 'msedge', headless: true });
const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: 'recordings/.raw', size: { width: 1920, height: 1080 } } });
const page = await context.newPage();
const video = page.video(), start = Date.now(), marks = [];
const mark = name => marks.push({name, seconds: (Date.now() - start) / 1000});
async function scenario(name, value, state, hold=10000) {
  await page.locator('#scenario').scrollIntoViewIfNeeded();
  mark(name + '-start');
  await page.locator('#scenario').selectOption(value);
  await page.locator('#run').click();
  await page.locator('#status.' + state).waitFor({timeout: 30000});
  await page.waitForTimeout(hold);
  mark(name + '-end');
}
try {
  await page.goto('http://127.0.0.1:8765/', {waitUntil: 'domcontentloaded'});
  await scenario('limpio', 'clean', 'approved');
  await scenario('perdida', 'missing', 'retained', 12000);
  await page.locator('#findings').scrollIntoViewIfNeeded();
  mark('evidencia-start'); await page.waitForTimeout(10000); mark('evidencia-end');
  await scenario('legitimo', 'legitimate_change', 'approved', 11000);
  await page.locator('#bench-run').scrollIntoViewIfNeeded();
  mark('banco-start');
  await page.locator('#bench-run').click();
  await page.locator('#bench-summary').getByText('25 de 25').waitFor({timeout:30000});
  await page.waitForTimeout(14000); mark('banco-end');
  await page.locator('#bench-gaps').scrollIntoViewIfNeeded();
  mark('limites-start'); await page.waitForTimeout(13000); mark('limites-end');
} finally { await context.close(); await browser.close(); }
await rename(await video.path(), resolve('recordings/actual-local.webm'));
await writeFile('recordings/actual-markers.json', JSON.stringify({version:1,video:'recordings/actual-local.webm',markers:marks},null,2));
