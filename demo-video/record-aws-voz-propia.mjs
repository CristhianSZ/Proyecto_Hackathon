// La sesión se inicia en una ventana sin grabación. El token solo pasa en memoria
// a una segunda sesión de Playwright con video; nunca se guarda ni imprime.
import { chromium } from 'playwright';
import { mkdir, rename, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const url = 'https://main.d2czy28tdv2sn5.amplifyapp.com/';
await mkdir('recordings/.raw', {recursive:true});
const browser = await chromium.launch({channel:'msedge', headless:false});
const auth = await browser.newContext({viewport:{width:1920,height:1080}});
const login = await auth.newPage();
let recording;
try {
  await login.goto(url, {waitUntil:'domcontentloaded'});
  console.log('Iniciá sesión en la ventana que se abrió. El ingreso no se graba.');
  await login.locator('#logout').waitFor({state:'visible', timeout:600000});
  const token = await login.evaluate(() => sessionStorage.getItem('sc_token'));
  if (!token) throw new Error('La sesión no contiene el token esperado.');
  recording = await browser.newContext({viewport:{width:1920,height:1080},recordVideo:{dir:'recordings/.raw',size:{width:1920,height:1080}}});
  await recording.addInitScript(value => sessionStorage.setItem('sc_token', value), token);
  const page = await recording.newPage();
  const video = page.video(), started = Date.now(), markers = [];
  const mark = name => markers.push({name,seconds:(Date.now()-started)/1000});
  const pause = ms => page.waitForTimeout(ms);
  await page.goto(url,{waitUntil:'domcontentloaded'});
  await page.locator('#logout').waitFor({state:'visible',timeout:30000});
  mark('panel-start'); await pause(9000); mark('panel-end');
  async function scenario(id,value,state) {
    await page.locator('#scenario').scrollIntoViewIfNeeded(); mark(id+'-start');
    await page.locator('#scenario').selectOption(value); await page.locator('#run').click();
    await page.locator('#status.'+state).waitFor({timeout:30000});
    await pause(10000); mark(id+'-end');
  }
  await scenario('limpio','clean','approved');
  await scenario('perdida','missing','retained');
  await page.locator('#findings').scrollIntoViewIfNeeded();
  mark('evidencia-start'); await pause(9000); mark('evidencia-end');
  mark('ia-solicitud-start'); await page.locator('#investigate').click();
  await pause(1500); mark('ia-solicitud-end');
  await page.locator('#investigation .report-head').first().waitFor({state:'visible',timeout:180000});
  mark('ia-resultado-start'); await pause(18000); mark('ia-resultado-end');
  await scenario('legitimo','legitimate_change','approved');
  await page.locator('#bench-run').scrollIntoViewIfNeeded(); mark('banco-start');
  await page.locator('#bench-run').click();
  await page.locator('#bench-summary .stat').first().waitFor({state:'visible',timeout:30000});
  await pause(13000); mark('banco-end');
  await page.locator('#bench-gaps').scrollIntoViewIfNeeded(); mark('limites-start');
  await pause(15000); mark('limites-end');
  await recording.close(); recording = undefined;
  await rename(await video.path(),resolve('recordings/aws-voz-propia.webm'));
  await writeFile('recordings/aws-voz-propia-markers.json', JSON.stringify({version:1,video:'recordings/aws-voz-propia.webm',markers},null,2));
  console.log('Grabación de AWS finalizada.');
} finally {
  if (recording) await recording.close();
  await auth.close(); await browser.close();
}
