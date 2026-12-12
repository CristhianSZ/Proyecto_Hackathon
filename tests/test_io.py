import json
import tempfile
import unittest
from pathlib import Path

from silencio.io import load_records


class InputTests(unittest.TestCase):
    def test_csv_and_json(self):
        with tempfile.TemporaryDirectory() as folder:
            csv_path = Path(folder) / "dataset.csv"
            json_path = Path(folder) / "dataset.json"
            csv_path.write_text("id,value\n1,42\n", encoding="utf-8")
            json_path.write_text(json.dumps([{"id": "1", "value": "42"}]), encoding="utf-8")
            self.assertEqual(load_records(csv_path), load_records(json_path))

    def test_rejects_invalid_json_shape(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.json"
            path.write_text('{"items": []}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_records(path)
