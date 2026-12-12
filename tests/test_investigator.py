import sys
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from silencio.investigator import investigate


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
    def test_agent_queries_evidence_before_answer(self):
        client = FakeBedrock()
        run = {"run_id": "abc", "findings": [{"rule": "coverage"}], "metrics": {}, "baseline": {}, "status": "retained"}
        with patch.dict(sys.modules, {"boto3": SimpleNamespace(client=lambda *args, **kwargs: client)}):
            report = investigate(run)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["steps"][0]["tool"], "obtener_evidencia")
        self.assertEqual(client.calls[1]["messages"][-1]["content"][0]["toolResult"]["content"][0]["json"]["run_id"], "abc")
