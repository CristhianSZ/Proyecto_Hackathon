import json
import unittest

from silencio.aws.investigation_api import make_handler
from silencio.aws.investigation_store import InvestigationStore
from test_aws_investigation_store import FakeTable, ID


def event(method, route, owner="ana", body=None, investigation_id=ID):
    return {"routeKey": route, "requestContext": {"http": {"method": method},
            "authorizer": {"jwt": {"claims": {"sub": owner}}}},
            "body": json.dumps(body) if body is not None else None,
            "pathParameters": {"investigation_id": investigation_id}}


class InvestigationApiTests(unittest.TestCase):
    def setUp(self):
        self.jobs = []
        self.store = InvestigationStore(FakeTable())
        self.handler = make_handler(self.store, lambda owner, rid: {"findings": [1]} if owner == "ana" and rid == "r" else None,
                                    lambda owner, iid: self.jobs.append((owner, iid)), lambda: 100)

    def test_auth_and_owner_isolation(self):
        self.assertEqual(self.handler(event("POST", "POST /investigations", "", {"run_id": "r", "investigation_id": ID}))["statusCode"], 401)
        self.assertEqual(self.handler(event("POST", "POST /investigations", "otra", {"run_id": "r", "investigation_id": ID}))["statusCode"], 404)
        self.assertEqual(self.handler(event("GET", "GET /investigations/{investigation_id}", "otra"))["statusCode"], 404)
        self.assertEqual(self.jobs, [])

    def test_retry_recovers_dispatch_failure_with_same_identifier(self):
        calls = []
        def dispatch(owner, iid):
            calls.append(iid)
            if len(calls) == 1:
                raise RuntimeError("queue unavailable")
        handler = make_handler(self.store, lambda owner, rid: {"findings": [1]}, dispatch, lambda: 100)
        request = event("POST", "POST /investigations", body={"run_id": "r", "investigation_id": ID})
        self.assertEqual(handler(request)["statusCode"], 503)
        self.assertEqual(handler(request)["statusCode"], 202)
        self.assertEqual(len(calls), 2)
        result = handler(event("GET", "GET /investigations/{investigation_id}"))
        self.assertEqual(json.loads(result["body"])["status"], "pending")
        self.assertNotIn("pk", result["body"])

    def test_same_identifier_cannot_change_run(self):
        first = event("POST", "POST /investigations", body={"run_id": "r", "investigation_id": ID})
        self.assertEqual(self.handler(first)["statusCode"], 202)
        other = make_handler(self.store, lambda owner, rid: {"findings": [1]}, lambda *args: None, lambda: 101)
        self.assertEqual(other(event("POST", "POST /investigations", body={"run_id": "other", "investigation_id": ID}))["statusCode"], 400)

    def test_retry_expired_job_requires_owner_and_recovers_once(self):
        self.store.create("ana", ID, "r", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        retry = "POST /investigations/{investigation_id}/retry"
        status = self.handler(event("GET", "GET /investigations/{investigation_id}"))
        self.assertTrue(json.loads(status["body"])["retry_available"])
        self.assertEqual(self.handler(event("POST", retry, owner="otra"))["statusCode"], 404)
        self.assertEqual(self.handler(event("POST", retry))["statusCode"], 202)
        self.assertEqual(self.jobs, [("ana", ID)])
        self.store.claim("ana", ID, "new", 100, 10)
        self.assertEqual(self.handler(event("POST", retry))["statusCode"], 409)

    def test_lost_pending_event_can_be_redispatched_by_owner(self):
        self.store.create("ana", ID, "r", 0)
        retry = "POST /investigations/{investigation_id}/retry"
        status = self.handler(event("GET", "GET /investigations/{investigation_id}"))
        self.assertTrue(json.loads(status["body"])["retry_available"])
        self.assertEqual(self.handler(event("POST", retry, owner="otra"))["statusCode"], 404)
        self.assertEqual(self.handler(event("POST", retry))["statusCode"], 202)
        self.assertEqual(self.jobs, [("ana", ID)])

    def test_retry_does_not_interrupt_active_worker(self):
        self.store.create("ana", ID, "r", 0)
        self.store.claim("ana", ID, "active", 99, 10)
        retry = event("POST", "POST /investigations/{investigation_id}/retry")
        self.assertEqual(self.handler(retry)["statusCode"], 409)
        self.assertEqual(self.jobs, [])

    def test_retry_closes_exhausted_expired_job_without_dispatch(self):
        self.store.create("ana", ID, "r", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        self.store.recover_expired("ana", ID, 12)
        self.store.claim("ana", ID, "new", 12, 10)
        status = self.handler(event("GET", "GET /investigations/{investigation_id}"))
        self.assertTrue(json.loads(status["body"])["retry_available"])
        self.assertEqual(json.loads(status["body"])["recovery_action"], "mark_failed")
        result = self.handler(event("POST", "POST /investigations/{investigation_id}/retry"))
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(json.loads(result["body"])["status"], "failed")
        self.assertEqual(self.jobs, [])

    def test_recovery_dispatch_failure_can_use_original_post(self):
        self.store.create("ana", ID, "r", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        calls = []
        def dispatch(owner, iid):
            calls.append(iid)
            if len(calls) == 1:
                raise RuntimeError("dispatch unavailable")
        handler = make_handler(self.store, lambda owner, rid: {"findings": [1]}, dispatch, lambda: 100)
        retry = event("POST", "POST /investigations/{investigation_id}/retry")
        self.assertEqual(handler(retry)["statusCode"], 503)
        original = event("POST", "POST /investigations", body={"run_id": "r", "investigation_id": ID})
        self.assertEqual(handler(original)["statusCode"], 202)
        self.assertEqual(len(calls), 2)
