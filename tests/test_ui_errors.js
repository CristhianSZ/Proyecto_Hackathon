const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const elements = {};
function element(id) {
  return elements[id] ||= {hidden: false, textContent: '', value: '50', disabled: false};
}
const context = {console, Intl, URLSearchParams, setTimeout, clearTimeout,
  document: {getElementById: element, querySelector: () => ({lastChild: {}})},
  window: {CONFIG: {apiBase: 'https://example.invalid'}, addEventListener() {}},
  sessionStorage: {getItem: () => null, removeItem() {}},
  location: {origin: 'https://example.invalid', search: '', pathname: '/'},
  history: {replaceState() {}}, fetch: async () => { throw Error('network'); }};
vm.createContext(context);
vm.runInContext(fs.readFileSync('web/app.js', 'utf8'), context);

(async () => {
  await assert.rejects(vm.runInContext("request('/api/overview')", context), /No pudimos conectar/);
  await element('run').onclick();
  assert.match(element('run-message').textContent, /resultados visibles son anteriores/);
  assert.equal(element('refresh-data').hidden, false);
  assert.equal(element('run').disabled, false);
  context.fetch = async () => ({ok: false, status: 502, json: async () => { throw Error('HTML'); }});
  await assert.rejects(vm.runInContext("request('/api/overview')", context), /servicio no respondió/);
  context.fetch = async () => ({ok: false, status: 429, json: async () => ({error: 'Límite diario alcanzado'})});
  await assert.rejects(vm.runInContext("request('/api/overview')", context), /Límite diario/);
  console.log('Mensajes de red, ejecución fallida y límites: OK');
})().catch(error => { console.error(error); process.exitCode = 1; });
