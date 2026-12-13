const $ = (id) => document.getElementById(id);
let selected = null;
let overview = null;
let selectedJob = null;
let pollTimer = null;
let pollingUntil = 0;
const number = (value) => value == null ? '—' : new Intl.NumberFormat('es-AR', {maximumFractionDigits: 0}).format(value);
const labels = {coverage:'Cobertura insuficiente', identifiers:'Identificadores incompletos o duplicados', source_identifiers:'Identificadores inválidos en la fuente', unknown_identifiers:'Registros ausentes de la fuente', freshness:'Datos desactualizados o sin fecha válida', required_field:'Campo obligatorio incompleto', invalid_number:'Valor numérico inválido', source_mismatch:'Contradicción con la fuente', median_change:'Cambio en la mediana', source_empty:'Fuente vacía'};
const nextSteps = {coverage:'Revisá la extracción y los filtros aplicados antes de volver a evaluar.', source_mismatch:'Compará los valores procesados con los conservados de la fuente.', median_change:'Contrastá el cambio con la fuente y el contexto antes de concluir que hay un error.', identifiers:'Revisá identificadores faltantes y duplicados.', freshness:'Comprobá la fecha de captura y la expectativa de actualización.'};
const scenarioInfo = {
  duplicate_ids: 'Se repiten identificadores en la salida; el control de IDs debería retenerla.',
  missing_fuel: 'El combustible no es obligatorio en esta demo: el error puede pasar inadvertido.',
  unexpected_category: 'La política actual no valida el catálogo de combustibles: un valor nuevo pasa sin señal.',
  renamed_price: 'Se renombra el campo de precio en los registros afectados; la comparación con la fuente debería detectarlo.',
  source_price_error: 'Fuente y salida comparten precios incorrectos: compararlas no revela la contradicción.'
};

const CFG = window.CONFIG || {};
let token = null;
try { token = sessionStorage.getItem('sc_token'); } catch (e) {}

async function request(path, options = {}) {
  const headers = {...(options.headers || {}), ...(token ? {Authorization: token} : {})};
  let response;
  try { response = await fetch((CFG.apiBase || '') + path, {...options, headers}); }
  catch (_) { throw new Error('No pudimos conectar con el servicio. Revisá tu conexión y volvé a intentarlo.'); }
  if (response.status === 401 && CFG.apiBase) { showLogin('Tu sesión venció. Iniciá sesión de nuevo.'); throw new Error('Iniciá sesión para continuar'); }
  let body;
  try { body = await response.json(); }
  catch (_) { throw new Error('El servicio no respondió como esperábamos. Esperá unos momentos y volvé a intentarlo.'); }
  if (!response.ok) throw new Error(response.status >= 500 ? 'El servicio no está disponible. Esperá unos momentos y volvé a intentarlo.' : (body.error || 'No se pudo completar la solicitud. Volvé a intentarlo.'));
  return body;
}

// --- Autenticación: login administrado de Cognito con PKCE; el formulario propio queda como respaldo ---
const pkceOn = !!(CFG.domain && window.PKCE);
const redirectUri = location.origin + '/';
const store = {
  get: (k) => { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
  set: (k, v) => { try { sessionStorage.setItem(k, v); } catch (e) {} },
  del: (k) => { try { sessionStorage.removeItem(k); } catch (e) {} },
};

function showLogin(message) {
  token = null; store.del('sc_token'); $('logout').hidden = true;
  $('login').hidden = false;
  $('login-legacy').hidden = pkceOn;
  $('login-managed').hidden = !pkceOn;
  $('login-error').textContent = message || '';
}

function afterLogin() {
  $('login').hidden = true; $('logout').hidden = false;
  loadOverview();
}

async function startLogin() {
  const verifier = PKCE.random(48), state = PKCE.random(16);
  store.set('sc_verifier', verifier); store.set('sc_state', state);
  location.assign(PKCE.authorizeUrl(CFG, redirectUri, state, await PKCE.challenge(verifier)));
}

async function finishLogin(params) {
  const verifier = store.get('sc_verifier'), state = store.get('sc_state');
  store.del('sc_verifier'); store.del('sc_state');
  history.replaceState(null, '', location.pathname);   // el código es de un solo uso: no dejarlo en la barra de direcciones
  if (!verifier || !state || params.get('state') !== state) throw new Error('La respuesta de inicio de sesión no coincide con la solicitud. Intentá de nuevo.');
  const response = await fetch(`https://${CFG.domain}/oauth2/token`, {method: 'POST',
    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
    body: new URLSearchParams({grant_type: 'authorization_code', client_id: CFG.clientId, code: params.get('code'),
      redirect_uri: redirectUri, code_verifier: verifier})});
  const body = await response.json();
  if (!response.ok || !body.id_token) throw new Error('No se pudo completar el inicio de sesión.');
  token = body.id_token; store.set('sc_token', token);
}

function logout() {
  token = null; store.del('sc_token');
  if (pkceOn) location.assign(PKCE.logoutUrl(CFG, redirectUri)); else showLogin();
}

async function login() {   // respaldo: formulario propio con USER_PASSWORD_AUTH
  $('login-error').textContent = '';
  try {
    const response = await fetch(`https://cognito-idp.${CFG.region}.amazonaws.com/`, {method: 'POST',
      headers: {'Content-Type': 'application/x-amz-json-1.1', 'X-Amz-Target': 'AWSCognitoIdentityProviderService.InitiateAuth'},
      body: JSON.stringify({AuthFlow: 'USER_PASSWORD_AUTH', ClientId: CFG.clientId,
        AuthParameters: {USERNAME: $('user').value, PASSWORD: $('pass').value}})});
    const body = await response.json();
    if (!response.ok || !body.AuthenticationResult) throw new Error(body.message || 'Credenciales inválidas');
    token = body.AuthenticationResult.IdToken; store.set('sc_token', token);
    $('pass').value = '';
    afterLogin();
  } catch (error) { $('login-error').textContent = error.message; }
}

async function boot() {
  if (!CFG.apiBase) return loadOverview();
  document.querySelector('.env').lastChild.textContent = ' Nube · AWS';
  $('login-btn').onclick = login; $('login-managed-btn').onclick = startLogin; $('logout').onclick = logout;
  const params = new URLSearchParams(location.search);
  if (pkceOn && params.has('code')) {
    try { await finishLogin(params); } catch (error) { return showLogin(error.message); }
  } else if (params.has('error')) {
    history.replaceState(null, '', location.pathname);
    return showLogin('El inicio de sesión fue cancelado o rechazado.');
  }
  if (!token || (window.PKCE && PKCE.expiry(token) <= Date.now())) return showLogin(token ? 'Tu sesión venció. Iniciá sesión de nuevo.' : '');
  afterLogin();
}

function renderReport(box, text, warning) {
  box.replaceChildren();
  const lines = ((warning ? warning + '\n\n' : '') + text).split('\n');
  for (const raw of lines) {
    const line = raw.replace(/^\s*(#+|\d+\.)\s*/, '').replace(/^\s*[-*]\s+/, '• ');
    if (!line.trim()) continue;
    const p = document.createElement('p'); p.className = 'report-line';
    const head = /^(\*\*)?(HECHOS|HIPÓTESIS|HIPOTESIS|PRÓXIMO PASO|PROXIMO PASO)/i.test(line.trim());
    line.split(/\*\*/).forEach((part, i) => { const n = i % 2 ? document.createElement('strong') : document.createTextNode(part); if (i % 2) n.textContent = part; p.appendChild(n); });
    if (head) p.classList.add('report-head');
    box.appendChild(p);
  }
}

function drawChart(baseline, candidate) {
  const root = $('chart');
  root.replaceChildren();
  const groups = [...new Set([...Object.keys(baseline.groups), ...Object.keys(candidate.groups)])];
  const max = Math.max(1, ...Object.values(baseline.groups), ...Object.values(candidate.groups));
  for (const name of groups) {
    const row = document.createElement('div'); row.className = 'bar-row';
    const label = document.createElement('span'); label.textContent = name;
    const bars = document.createElement('div'); bars.className = 'bars';
    for (const [type, value] of [['ref',baseline.groups[name]],['current',candidate.groups[name]]]) {
      const bar = document.createElement('div'); bar.className = `bar ${type}`;
      bar.style.width = `${Math.max(0, (value || 0) / max * 100)}%`;
      bar.title = `${type === 'ref' ? 'Referencia' : 'Evaluado'}: ${number(value)}`;
      bars.appendChild(bar);
    }
    row.append(label,bars); root.appendChild(row);
  }
}

function render(result) {
  selected = result;
  clearTimeout(pollTimer); selectedJob = null; pollingUntil = Date.now() + 60000; $('retry-investigation').hidden = true;
  const reference = result?.baseline || overview.baseline;
  const current = result?.metrics || reference;
  $('count').textContent = number(current.count);
  $('count-ref').textContent = `Referencia ${number(reference.count)}`;
  $('median').textContent = number(current.median);
  $('median-ref').textContent = `Referencia ${number(reference.median)}`;
  $('published').textContent = number(overview.published?.metrics.median);
  const comparison = result?.comparison;
  if (!result) $('decision-summary').textContent = 'Ejecutá un experimento para comparar los resultados.';
  else {
    const missing = comparison?.missing_reference_ids;
    const difference = comparison?.median_percent;
    const counts = `Referencia: ${number(reference.count)} registros. Lote evaluado: ${number(current.count)}.`;
    const missingText = missing == null ? ' No hay una comparación de identificadores disponible para esta ejecución.' : ` Faltan ${number(missing)} identificadores de la referencia.`;
    const medianText = difference == null ? ' No se dispone de variación porcentual de la mediana.' : ` La mediana del lote varía ${difference >= 0 ? '+' : ''}${difference.toFixed(1)} % frente a la referencia.`;
    const context = result.scenario === 'legitimate_change' ? ' Simulación: el cambio está presente en la fuente y en la salida; una señal estadística no demuestra un error.' : (scenarioInfo[result.scenario] ? ` Simulación: ${scenarioInfo[result.scenario]}` : '');
    $('decision-summary').textContent = counts + missingText + medianText + context;
  }
  const publicationScope = CFG.apiBase && overview.publication_scope !== 'owner_pointer' ? 'entre las ejecuciones recientes consultadas' : 'disponible';
  $('decision-publication').textContent = overview.published ? `Último lote aprobado ${publicationScope}: mediana ${number(overview.published.metrics.median)}. Verificá su procedencia antes de usarlo.` : `No hay un lote aprobado ${publicationScope} para comparar.`;
  $('status').textContent = result ? (result.status === 'retained' ? 'Lote retenido' : 'Lote aprobado') : 'Esperando ejecución';
  $('status').className = `badge ${result?.status || 'neutral'}`;
  $('investigate').disabled = !result || !result.findings.length;
  $('investigation').hidden = !result?.investigations?.length;
  if (result?.investigations?.length) { const report = result.investigations[result.investigations.length - 1]; renderReport($('investigation'), report.text, report.warning); }
  $('resolution-area').hidden = result?.status !== 'retained';
  $('resolution').value = result?.resolution || '';
  $('resolution-message').textContent = '';
  const box = $('findings'); box.replaceChildren();
  if (!result) box.textContent = 'Ejecutá un experimento para ver los controles y su evidencia.';
  else if (!result.findings.length) box.textContent = 'No se encontraron señales en los controles configurados.';
  else for (const finding of result.findings) {
    const item = document.createElement('div'); item.className = 'finding';
    const title = document.createElement('strong'); title.textContent = `${labels[finding.rule] || finding.rule} · ${finding.blocking ? 'bloqueante' : 'señal'}`;
    const detail = document.createElement('div'); detail.textContent = `Observado: ${JSON.stringify(finding.observed)} · Referencia o umbral: ${JSON.stringify(finding.expected)}`;
    item.append(title,detail);
    const advice = document.createElement('div'); advice.textContent = `Próximo paso sugerido: ${nextSteps[finding.rule] || 'Revisá la evidencia y la configuración del control antes de decidir.'}`; item.appendChild(advice);
    if (finding.examples.length) {const examples=document.createElement('div'); examples.textContent=`Ejemplos: ${JSON.stringify(finding.examples.slice(0,3))}`; item.appendChild(examples);}
    box.appendChild(item);
  }
  drawChart(reference,current);
  if (result) restoreJob(result.run_id);
}

async function restoreJob(runId) {
  try { const job = await request(`/api/runs/${encodeURIComponent(runId)}/job`); if (selected?.run_id === runId && job) showJob(job); }
  catch (error) { if (selected?.run_id === runId) { $('investigation').hidden = false; $('investigation').textContent = error.message; } }
}

function showJob(job) {
  if (selected?.run_id !== job.run_id) return;
  selectedJob = job;
  const box = $('investigation'); box.hidden = false;
  const active = ['pending','processing'].includes(job.status);
  $('investigate').disabled = active || !selected.findings.length;
  $('retry-investigation').hidden = job.status !== 'failed' || job.manual_retries >= 1;
  if (active) {
    box.textContent = `${job.status === 'pending' ? 'Investigación pendiente' : 'Investigación en curso'} · intento ${Math.max(job.attempts, 1)} de 2. La evidencia sigue disponible.`;
    clearTimeout(pollTimer);
    if (document.hidden || Date.now() >= pollingUntil) { box.textContent += ' Seleccioná de nuevo la ejecución para actualizar el estado.'; return; }
    pollTimer = setTimeout(async () => { try { const current = await request(`/api/jobs/${job.id}`); if (selected?.run_id === job.run_id && selectedJob?.id === job.id) showJob(current); } catch (error) { if (selected?.run_id === job.run_id) { box.textContent = `No se pudo consultar el estado: ${error.message}. Volvé a seleccionar la ejecución.`; $('investigate').disabled = false; } } }, 5000);
  } else if (job.status === 'failed') box.textContent = job.manual_retries >= 1 ? 'La investigación agotó sus intentos automáticos y su reintento manual. La evidencia sigue disponible.' : 'No se pudo completar la investigación después de dos intentos. Podés solicitar un reintento manual. La evidencia sigue disponible.';
  else renderReport(box, job.report?.text || 'Investigación terminada.', job.report?.warning);
}

async function refresh(result) {
  overview = await request('/api/overview');
  const history = $('history'); history.replaceChildren();
  for (const run of overview.runs.slice(0,8)) {
    const button = document.createElement('button');
    button.textContent = `${new Date(run.created).toLocaleString('es-AR')} · ${run.status === 'retained' ? 'Retenido' : 'Aprobado'} · ${run.run_id.slice(0,8)}`;
    button.onclick = async () => { try { render(await request(`/api/runs/${run.run_id}`)); $('run-message').hidden = true; } catch (error) { showNotice(error.message); } };
    history.appendChild(button);
  }
  render(result);
}

function showNotice(message) {
  $('connection-message').textContent = message;
  $('connection-message').hidden = false;
  $('refresh-data').hidden = false;
}
async function loadOverview() {
  try { await refresh(selected); $('connection-message').hidden = true; $('refresh-data').hidden = true; }
  catch (error) { showNotice(error.message); }
}
$('refresh-data').onclick = loadOverview;
window.addEventListener('offline', () => showNotice('Sin conexión a Internet. Revisá tu conexión y luego actualizá los datos.'));
window.addEventListener('online', () => showNotice('La conexión volvió. Actualizá los datos para comprobar el servicio.'));

$('percent').oninput = () => $('percent-value').textContent = `${$('percent').value} %`;
$('scenario').onchange = () => $('scenario-info').textContent = scenarioInfo[$('scenario').value] || 'Cada experimento utiliza una copia de la muestra de referencia.';
$('run').onclick = async () => {
  $('run').disabled = true;
  $('run-message').hidden = false; $('run-message').textContent = 'Ejecutando experimento…';
  try { const result = await request('/api/runs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario:$('scenario').value,percent:Number($('percent').value)})}); await refresh(result); $('run-message').hidden = true; }
  catch (error) { $('run-message').textContent = `${error.message} No pudimos confirmar la nueva ejecución. Los resultados visibles son anteriores; actualizá y revisá ejecuciones recientes antes de repetirla.`; $('refresh-data').hidden = false; }
  finally { $('run').disabled = false; }
};
$('investigate').onclick = async () => {
  const runId = selected.run_id; $('investigate').disabled = true;
  try { const job = await request('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({run_id:runId})}); if (selected?.run_id === runId) { pollingUntil = Date.now() + 60000; showJob(job); } }
  catch (error) { if (selected?.run_id === runId) { $('investigation').hidden = false; $('investigation').textContent = error.message; $('investigate').disabled = false; } }
};
$('retry-investigation').onclick = async () => {
  const job = selectedJob; if (!job) return;
  $('retry-investigation').disabled = true;
  try { const current = await request(`/api/jobs/${job.id}/retry`, {method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); pollingUntil = Date.now() + 60000; showJob(current); }
  catch (error) { if (selectedJob?.id === job.id) $('investigation').textContent = error.message; }
  finally { $('retry-investigation').disabled = false; }
};
$('save-resolution').onclick = async () => {
  try {
    selected = await request(`/api/resolve/${selected.run_id}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({note:$('resolution').value})});
    $('resolution-message').textContent = 'Nota guardada. El lote permanece retenido.';
  } catch (error) { $('resolution-message').textContent = error.message; }
};

// --- Banco de pruebas ---
let benchCatalog = null, benchOut = null, benchFilter = 'all';
const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
const pct = (v) => v == null ? 'no evaluable' : `${Math.round(v * 100)} %`;
const ruleName = (r) => labels[r] || r;
const KIND = {error: 'Error', valid_change: 'Cambio válido', blind_spot: 'Punto ciego'};
const FILTERS = [['all', 'Todos'], ['error', 'Errores'], ['valid_change', 'Cambios válidos'], ['blind_spot', 'Puntos ciegos']];

function verdictChip(r) {
  const v = r.verdict, blind = r.kind === 'blind_spot';
  if (blind && v === 'false_negative') return ['Pasa sin señal', 'warn'];
  if (blind && v.startsWith('detected')) return ['Detectado con esta política', 'ok'];
  return ({detected: ['Detectado', 'ok'], detected_other_rule: ['Detectado con otra regla', 'warn'], approved: ['Aprobado', 'ok'],
    approved_missing_signal: ['Aprobado sin la señal esperada', 'warn'], false_negative: ['No detectado', 'bad'],
    false_positive: ['Bloqueo incorrecto', 'bad'], comparability_mismatch: ['Comparabilidad distinta', 'bad']})[v] || [v, 'warn'];
}

function statCard(title, value, note, ratio, tone) {
  const card = el('article', `stat ${tone}`);
  card.append(el('span', 'stat-title', title), el('strong', null, value), el('small', null, note));
  if (ratio != null) { const bar = el('div', 'bar-track'); const fill = el('div', 'bar-fill'); fill.style.width = `${Math.round(ratio * 100)}%`; bar.appendChild(fill); card.appendChild(bar); }
  return card;
}

function renderBenchSummary(out) {
  const s = out.summary, open = s.blind_spots.filter(b => !b.caught).length, caught = s.blind_spots.length - open;
  const box = $('bench-summary'); box.replaceChildren(
    statCard('ERRORES DETECTADOS', `${s.caught} de ${s.errors_to_catch}`, `Cobertura ${pct(s.recall)}`, s.recall, s.missed ? 'bad' : 'ok'),
    statCard('CAMBIOS VÁLIDOS BLOQUEADOS', `${s.wrongly_blocked} de ${s.valid_changes}`, `Falsos positivos ${pct(s.false_positive_rate)}`, s.false_positive_rate == null ? null : 1 - s.false_positive_rate, s.wrongly_blocked ? 'bad' : 'ok'),
    statCard('PUNTOS CIEGOS', String(open), caught ? `${caught} más se detectan con esta política` : 'Errores conocidos que hoy pasan sin señal', null, open ? 'warn' : 'ok'));
}

function renderBenchGaps(out) {
  const gaps = out.results.filter(r => r.kind === 'blind_spot'), box = $('bench-gaps');
  box.hidden = !gaps.length; box.replaceChildren();
  if (!gaps.length) return;
  const open = gaps.filter(r => r.verdict === 'false_negative').length;
  box.append(el('h4', null, 'Lo que los controles no ven hoy'),
    el('p', 'gaps-lead', `${open} de ${gaps.length} errores conocidos pasan sin ninguna señal. No son fallos de la prueba: son límites actuales de los controles, y esto es lo que cerraría cada uno.`));
  const grid = el('div', 'gaps-grid');
  for (const r of gaps) {
    const [text, tone] = verdictChip(r), card = el('article', 'gap-card');
    const head = el('div', 'gap-head'); head.append(el('strong', null, r.description || r.id), el('span', `chip ${tone}`, text));
    card.append(head, el('p', null, r.gap || 'Sin explicación registrada.'));
    grid.appendChild(card);
  }
  box.appendChild(grid);
}

function renderBenchTable() {
  const out = benchOut, changed = new Set((out.changes || []).map(c => c.id));
  const filters = $('bench-filters'); filters.replaceChildren();
  for (const [key, label] of FILTERS) {
    const n = key === 'all' ? out.results.length : out.results.filter(r => r.kind === key).length;
    const chip = el('button', `chip-btn${benchFilter === key ? ' active' : ''}`, `${label} · ${n}`);
    chip.onclick = () => { benchFilter = key; renderBenchTable(); };
    filters.appendChild(chip);
  }
  const table = el('table', 'bench-table'), head = table.createTHead().insertRow();
  for (const h of ['Caso', 'Tipo', 'Esperado', 'Señales detectadas', 'Resultado']) head.appendChild(el('th', null, h));
  const body = table.createTBody();
  for (const r of out.results.filter(r => benchFilter === 'all' || r.kind === benchFilter)) {
    const row = body.insertRow(); if (changed.has(r.id)) row.className = 'changed';
    const first = row.insertCell(); first.append(el('strong', null, r.id), el('small', null, r.description));
    row.insertCell().textContent = KIND[r.kind];
    row.insertCell().textContent = r.expected.decision === 'retain' ? 'Bloquear' : 'Aprobar';
    const signals = row.insertCell();
    if (r.observed.signals.length) for (const sig of r.observed.signals) signals.appendChild(el('span', 'tag', ruleName(sig))); else signals.textContent = '—';
    const [text, tone] = verdictChip(r); row.insertCell().appendChild(el('span', `chip ${tone}`, text));
  }
  $('bench-table').replaceChildren(table);
}

function showBench(out) {
  benchOut = out;
  renderBenchSummary(out); renderBenchGaps(out); renderBenchTable();
  $('bench-detail').hidden = false;
  const notes = [];
  if (out.changes?.length) notes.push(`${out.changes.length} caso(s) cambiaron respecto de la corrida anterior (resaltados en la tabla).`);
  if (out.sample_matches === false) notes.push('El catálogo importado se creó con otra muestra de datos.');
  $('bench-message').textContent = notes.join(' ') || `${out.summary.cases} casos ejecutados sobre copias. Los resultados son de simulaciones, no de producción.`;
}

async function runBench() {
  $('bench-run').disabled = true; $('bench-message').textContent = 'Ejecutando…';
  try {
    const body = {};
    if (benchCatalog) body.catalog = benchCatalog;
    const cov = $('bench-cov').value; if (cov !== '') body.policy = {min_coverage: Number(cov)};
    showBench(await request('/api/bench', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}));
  } catch (error) { $('bench-message').textContent = `${error.message} Los resultados visibles corresponden al banco anterior.`; }
  finally { $('bench-run').disabled = false; }
}
$('bench-run').onclick = runBench;
$('bench-file').onchange = async (event) => {
  const file = event.target.files[0]; if (!file) return;
  try { if (file.size > 200000) throw new Error('El archivo supera 200 KB'); benchCatalog = JSON.parse(await file.text()); $('bench-message').textContent = `Catálogo «${file.name}» cargado. Pulsá Ejecutar banco.`; }
  catch (error) { benchCatalog = null; $('bench-message').textContent = `Archivo inválido: ${error.message}`; }
};
$('bench-export').onclick = async () => {
  let data; try { data = await request('/api/bench/catalog'); } catch (error) { $('bench-message').textContent = error.message; return; }
  const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'})); link.download = 'catalogo-banco-pruebas.json'; link.click(); URL.revokeObjectURL(link.href);
};

boot();
