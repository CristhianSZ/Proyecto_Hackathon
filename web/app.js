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
  duplicate_ids: 'El libro advierte sobre duplicados (p. 88). Se repiten identificadores en la salida; el control de IDs debería retenerla.',
  missing_fuel: 'El libro menciona nulos inesperados (p. 88). El combustible no es obligatorio en esta demo: el error puede pasar inadvertido.',
  unexpected_category: 'El libro propone revisar categorías inesperadas (p. 487). La política actual no valida el catálogo de combustibles.',
  renamed_price: 'El libro advierte sobre cambios de esquema (pp. 451–452). Se renombra el campo de precio en los registros afectados.',
  source_price_error: 'El libro advierte que los errores pueden originarse en fuentes externas (p. 487). Fuente y salida comparten precios incorrectos: compararlas no revela la contradicción.'
};

const CFG = window.CONFIG || {};
let token = null;
try { token = sessionStorage.getItem('sc_token'); } catch (e) {}

async function request(path, options = {}) {
  const headers = {...(options.headers || {}), ...(token ? {Authorization: token} : {})};
  const response = await fetch((CFG.apiBase || '') + path, {...options, headers});
  if (response.status === 401 && CFG.apiBase) { showLogin('Tu sesión venció. Iniciá sesión de nuevo.'); throw new Error('Iniciá sesión para continuar'); }
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'No se pudo completar la solicitud');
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
  refresh(null).catch(error => $('findings').textContent = error.message);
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
  if (!CFG.apiBase) return refresh(null).catch(error => $('findings').textContent = error.message);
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
    button.onclick = async () => render(await request(`/api/runs/${run.run_id}`));
    history.appendChild(button);
  }
  render(result);
}

$('percent').oninput = () => $('percent-value').textContent = `${$('percent').value} %`;
$('scenario').onchange = () => $('scenario-info').textContent = scenarioInfo[$('scenario').value] || 'Cada experimento utiliza una copia de la muestra de referencia.';
$('run').onclick = async () => {
  $('run').disabled = true;
  try { const result = await request('/api/runs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario:$('scenario').value,percent:Number($('percent').value)})}); await refresh(result); }
  catch (error) { $('findings').textContent = error.message; }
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

// --- Banco de pruebas (solo en el laboratorio local) ---
let benchCatalog = null;
const verdictText = {detected:'Detectado', detected_other_rule:'Detectado con otra regla', false_negative:'No detectado', approved:'Aprobado', approved_missing_signal:'Aprobado sin la señal esperada', false_positive:'Bloqueo incorrecto', comparability_mismatch:'Comparabilidad distinta'};
const pct = (v) => v == null ? 'no evaluable' : `${(v * 100).toFixed(0)} %`;
function benchCard(title, value, note) {
  const card = document.createElement('article'); card.className = 'metric';
  const t = document.createElement('span'); t.textContent = title;
  const v = document.createElement('strong'); v.textContent = value;
  const n = document.createElement('small'); n.textContent = note;
  card.append(t, v, n); return card;
}
function showBench(out) {
  const s = out.summary, box = $('bench-summary'); box.replaceChildren();
  box.append(benchCard('ERRORES DETECTADOS', `${s.caught} de ${s.errors_to_catch}`, `Cobertura ${pct(s.recall)}`),
             benchCard('CAMBIOS VÁLIDOS BLOQUEADOS', `${s.wrongly_blocked} de ${s.valid_changes}`, `Falsos positivos ${pct(s.false_positive_rate)}`),
             benchCard('PUNTOS CIEGOS', String(s.blind_spots.length), s.blind_spots.map(b => b.caught ? `${b.id} (detectado)` : b.id).join(', ') || 'Ninguno'));
  const table = document.createElement('table'); table.className = 'bench-table';
  const head = table.createTHead().insertRow();
  for (const h of ['Caso', 'Tipo', 'Esperado', 'Observado', 'Señales', 'Resultado']) { const th = document.createElement('th'); th.textContent = h; head.appendChild(th); }
  const body = table.createTBody();
  const changed = new Set((out.changes || []).map(c => c.id));
  for (const r of out.results) {
    const row = body.insertRow(); row.title = r.description;
    if (changed.has(r.id)) row.className = 'changed';
    const kind = {error:'Error', valid_change:'Cambio válido', blind_spot:'Punto ciego'}[r.kind];
    const cells = [r.id, kind, r.expected.decision === 'retain' ? 'Bloquear' : 'Aprobar', r.observed.decision === 'retain' ? 'Bloqueó' : 'Aprobó', r.observed.signals.join(', ') || '—', verdictText[r.verdict] || r.verdict];
    cells.forEach((text, i) => { const td = row.insertCell(); td.textContent = text; if (i === 5) td.className = `verdict ${r.verdict}`; });
  }
  $('bench-table').replaceChildren(table);
  const notes = [];
  if (out.changes?.length) notes.push(`${out.changes.length} caso(s) cambiaron respecto de la corrida anterior (resaltados).`);
  if (out.sample_matches === false) notes.push('El catálogo importado se creó con otra muestra de datos.');
  $('bench-message').textContent = notes.join(' ');
}
async function runBench() {
  $('bench-run').disabled = true; $('bench-message').textContent = 'Ejecutando…';
  try {
    const body = {};
    if (benchCatalog) body.catalog = benchCatalog;
    const cov = $('bench-cov').value; if (cov !== '') body.policy = {min_coverage: Number(cov)};
    showBench(await request('/api/bench', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)}));
  } catch (error) { $('bench-message').textContent = error.message; }
  finally { $('bench-run').disabled = false; }
}
$('bench-run').onclick = runBench;
$('bench-file').onchange = async (event) => {
  const file = event.target.files[0]; if (!file) return;
  try { if (file.size > 200000) throw new Error('El archivo supera 200 KB'); benchCatalog = JSON.parse(await file.text()); $('bench-message').textContent = `Catálogo «${file.name}» cargado. Pulsá Ejecutar banco.`; }
  catch (error) { benchCatalog = null; $('bench-message').textContent = `Archivo inválido: ${error.message}`; }
};
$('bench-export').onclick = async () => {
  const data = await request('/api/bench/catalog');
  const link = document.createElement('a'); link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type:'application/json'})); link.download = 'catalogo-banco-pruebas.json'; link.click(); URL.revokeObjectURL(link.href);
};

boot();
