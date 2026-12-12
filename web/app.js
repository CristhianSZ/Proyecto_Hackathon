const $ = (id) => document.getElementById(id);
let selected = null;
let overview = null;
const number = (value) => value == null ? '—' : new Intl.NumberFormat('es-AR', {maximumFractionDigits: 0}).format(value);
const labels = {coverage:'Cobertura insuficiente', identifiers:'Identificadores incompletos o duplicados', source_identifiers:'Identificadores inválidos en la fuente', unknown_identifiers:'Registros ausentes de la fuente', freshness:'Datos desactualizados o sin fecha válida', required_field:'Campo obligatorio incompleto', invalid_number:'Valor numérico inválido', source_mismatch:'Contradicción con la fuente', median_change:'Cambio en la mediana', source_empty:'Fuente vacía'};

async function request(path, options) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'No se pudo completar la solicitud');
  return body;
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
  const reference = result?.baseline || overview.baseline;
  const current = result?.metrics || reference;
  $('count').textContent = number(current.count);
  $('count-ref').textContent = `Referencia ${number(reference.count)}`;
  $('median').textContent = number(current.median);
  $('median-ref').textContent = `Referencia ${number(reference.median)}`;
  $('published').textContent = number(overview.published?.metrics.median);
  $('status').textContent = result ? (result.status === 'retained' ? 'Lote retenido' : 'Lote aprobado') : 'Esperando ejecución';
  $('status').className = `badge ${result?.status || 'neutral'}`;
  $('investigate').disabled = !result || !result.findings.length;
  $('investigation').hidden = !result?.investigations?.length;
  if (result?.investigations?.length) { const report = result.investigations[result.investigations.length - 1]; $('investigation').textContent = (report.warning ? `${report.warning}\n\n` : '') + report.text; }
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
    if (finding.examples.length) {const examples=document.createElement('div'); examples.textContent=`Ejemplos: ${JSON.stringify(finding.examples.slice(0,3))}`; item.appendChild(examples);}
    box.appendChild(item);
  }
  drawChart(reference,current);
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
$('run').onclick = async () => {
  $('run').disabled = true;
  try { const result = await request('/api/runs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario:$('scenario').value,percent:Number($('percent').value)})}); await refresh(result); }
  catch (error) { $('findings').textContent = error.message; }
  finally { $('run').disabled = false; }
};
$('investigate').onclick = async () => {
  const box = $('investigation'); const runId = selected.run_id; $('investigate').disabled = true; box.hidden = false; box.textContent = 'Consultando la evidencia y generando el análisis. Ollama puede tardar varios minutos...';
  try {const result = await request(`/api/investigate/${runId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); if (selected?.run_id === runId) box.textContent = (result.warning ? `${result.warning}\n\n` : '') + result.text + (result.steps ? `\n\nHerramientas consultadas: ${result.steps.map(step=>step.tool).join(', ')}` : '');}
  catch (error) {box.textContent = error.message;}
  finally { if (selected?.run_id === runId) $('investigate').disabled = !selected.findings.length; }
};
$('save-resolution').onclick = async () => {
  try {
    selected = await request(`/api/resolve/${selected.run_id}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({note:$('resolution').value})});
    $('resolution-message').textContent = 'Nota guardada. El lote permanece retenido.';
  } catch (error) { $('resolution-message').textContent = error.message; }
};
refresh(null).catch(error => $('findings').textContent = error.message);
