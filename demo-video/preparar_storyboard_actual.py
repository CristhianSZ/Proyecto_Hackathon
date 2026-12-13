"""Monta la toma actual, acceso real y evidencia AWS obtenida previamente."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
old = json.loads((root / 'storyboard-aws.json').read_text(encoding='utf-8'))
previous = {s['id']: s for s in old['scenes']}
markers = json.loads((root / 'recordings/actual-markers.json').read_text(encoding='utf-8'))
t = {m['name']: m['seconds'] for m in markers['markers']}
def local(id, marker, caption):
    return {'id': id, 'purpose': caption, 'kind': 'video', 'source': 'recordings/actual-local.webm',
            'trim': {'start': t[marker+'-start'], 'end': t[marker+'-end']},
            'caption': {'text': 'Ensayo local: ' + caption, 'placement': 'bottom'}, 'camera': None, 'transition': 'cut'}
login = {'id':'login-actual','purpose':'Abrir Cognito sin credenciales','kind':'video',
         'source':'recordings/login-actual.webm','trim':{'start':1.5,'end':9.0},
         'caption':{'text':'Acceso real con Amazon Cognito','placement':'bottom'},'camera':None,'transition':'cut'}
report = previous['cloud-report'].copy()
report['caption'] = {'text':'Captura de una investigación anterior en AWS','placement':'bottom'}
old['scenes'] = [login,
    local('limpio','limpio','evaluamos un lote limpio'),
    local('perdida','perdida','la pérdida de registros retiene el lote'),
    local('evidencia','evidencia','evidencia y control de cobertura'),
    report,
    local('legitimo','legitimo','una variación puede ser legítima'),
    local('banco-actual','banco','45 simulaciones para evaluar controles'),
    local('limites-actual','limites','ocho puntos ciegos de esta batería'),
    previous['cloud-backend'],previous['cloud-storage'],previous['cloud-identity'],previous['cloud-architecture']]
old['video']['duration_limit'] = 300
(root / 'storyboard-actual.json').write_text(json.dumps(old,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
