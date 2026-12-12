import sys
import unittest
import io
import json
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from silencio.investigator import investigate, investigate_ollama


class FakeBedrock:
    def __init__(self):
        self.calls = []

    def converse(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        if len(self.calls) == 1:
            return {"output": {"message": {"role": "assistant", "content": [
                {"toolUse": {"toolUseId": "a", "name": "obtener_evidencia", "input": {}}}]}}}
        return {"output": {"message": {"role": "assistant", "content": [{"text": "Evidencia revisada"}]}}}


class InvestigatorTests(unittest.TestCase):
    def test_ollama_reads_evidence_before_answering(self):
        replies = [
            {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "obtener_evidencia", "arguments": {}}}]}},
            {"message": {"role": "assistant", "content": "La cobertura es baja."}},
        ]
        requests = []
        def respond(request, timeout):
            requests.append(json.loads(request.data))
            return io.BytesIO(json.dumps(replies.pop(0)).encode())
        run = {"run_id": "abc", "findings": [{"rule": "coverage"}], "metrics": {}, "baseline": {}, "status": "retained"}
        with patch("silencio.investigator.urlopen", side_effect=respond):
            report = investigate_ollama(run)
        self.assertEqual(report["provider"], "ollama")
        self.assertEqual(report["steps"][0]["result"]["run_id"], "abc")
        self.assertEqual(json.loads(requests[1]["messages"][-1]["content"])["run_id"], "abc")
        self.assertIn("Mediana", report["steps"][0]["result"]["definitions"]["metrics.groups"])

    def test_truncated_ollama_answer_is_marked_partial(self):
        replies = [
            {"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "obtener_evidencia", "arguments": {}}}]}},
            {"done_reason": "length", "message": {"role": "assistant", "content": "Respuesta cortada"}},
        ]
        run = {"run_id": "abc", "findings": [], "metrics": {}, "baseline": {}, "status": "retained"}
        with patch("silencio.investigator.urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(replies.pop(0)).encode())):
            report = investigate_ollama(run)
        self.assertEqual(report["status"], "partial")
        self.assertIn("cortó", report["warning"])

    def test_ollama_cannot_answer_without_evidence(self):
        reply = io.BytesIO(b'{"message":{"role":"assistant","content":"Sin evidencia"}}')
        with patch("silencio.investigator.urlopen", return_value=reply):
            with self.assertRaises(RuntimeError):
                investigate_ollama({})

    def test_agent_queries_evidence_before_answer(self):
        client = FakeBedrock()
        run = {"run_id": "abc", "findings": [{"rule": "coverage"}], "metrics": {}, "baseline": {}, "status": "retained"}
        with patch.dict(sys.modules, {"boto3": SimpleNamespace(client=lambda *args, **kwargs: client)}):
            report = investigate(run)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["steps"][0]["tool"], "obtener_evidencia")
        self.assertEqual(client.calls[1]["messages"][-1]["content"][0]["toolResult"]["content"][0]["json"]["run_id"], "abc")
        self.assertIn("medianas", client.calls[0]["messages"][0]["content"][0]["text"])
        self.assertIn("definitions", report["steps"][0]["result"])
