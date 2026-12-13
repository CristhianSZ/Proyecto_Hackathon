// Graba el inicio de sesión hasta el formulario vacío; no introduce credenciales.
import {chromium} from 'playwright';
import {mkdir, rename} from 'node:fs/promises';
import {resolve} from 'node:path';
await mkdir('recordings/.raw', {recursive:true});
const browser = await chromium.launch({channel:'msedge',headless:true});
const context = await browser.newContext({viewport:{width:1920,height:1080},recordVideo:{dir:'recordings/.raw',size:{width:1920,height:1080}}});
const page = await context.newPage(), video = page.video();
try {
  await page.goto('https://main.d2czy28tdv2sn5.amplifyapp.com/', {waitUntil:'domcontentloaded'});
  await page.locator('#login-managed-btn').waitFor({timeout:30000});
  await page.waitForTimeout(2500);
  await page.locator('#login-managed-btn').click();
  await page.waitForLoadState('domcontentloaded');
  await page.waitForTimeout(4000);
} finally { await context.close(); await browser.close(); }
await rename(await video.path(),resolve('recordings/login-actual.webm'));
