"""Monta tomas AWS sin subtítulos ni audio; el usuario añade su narración."""
import json
from pathlib import Path
root = Path(__file__).resolve().parent
base = json.loads((root/'storyboard-actual.json').read_text(encoding='utf-8'))
marks = json.loads((root/'recordings/aws-voz-propia-markers.json').read_text(encoding='utf-8'))
t = {m['name']:m['seconds'] for m in marks['markers']}
def scene(name):
    return {'id':name, 'purpose':'Interacción real en AWS: '+name, 'kind':'video',
            'source':'recordings/aws-voz-propia.webm',
            'trim':{'start':t[name+'-start'],'end':t[name+'-end']},
            'caption':None,'camera':None,'transition':'cut'}
login = base['scenes'][0].copy(); login['caption'] = None
architecture = next(s for s in base['scenes'] if s['id']=='cloud-architecture').copy()
architecture['caption'] = None; architecture['duration'] = 16
base['video']['audio'] = False
base['caption_style']['enabled'] = False
base['scenes'] = [login] + [scene(x) for x in ('panel','limpio','perdida','evidencia','ia-solicitud','ia-resultado','legitimo','banco','limites')] + [architecture]
(root/'storyboard-voz-propia.json').write_text(json.dumps(base,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
