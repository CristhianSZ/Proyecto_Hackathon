"""Añade una grabación local real a la edición previa con evidencia AWS."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent
story = json.loads((root / 'storyboard-aws.json').read_text(encoding='utf-8'))
marks = json.loads((root / 'recordings/banco-markers.json').read_text(encoding='utf-8'))
times = {item['name']: item['seconds'] for item in marks['markers']}
scene = {'id': 'banco-local', 'purpose': 'Ejecutar el banco y mostrar sus límites',
         'kind': 'video', 'source': 'recordings/banco-local.webm',
         'trim': {'start': times['banco-start'], 'end': times['banco-end']},
         'caption': {'text': 'Ensayo local: 17 casos detectados; 3 puntos ciegos aparte', 'placement': 'bottom'},
         'camera': None, 'transition': 'cut'}
story['scenes'].insert(-1, scene)
story['video']['duration_limit'] = 300
(root / 'storyboard-banco.json').write_text(json.dumps(story, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
