import unittest
from copy import deepcopy

from silencio.aws.investigation_store import InvestigationStore

ID = "93a0ecdb-bf26-45a4-bc26-15b910489422"


class ConditionalFailure(Exception):
    response = {"Error": {"Code": "ConditionalCheckFailedException"}}


class FakeTable:
    def __init__(self):
        self.items = {}

    def get_item(self, Key, ConsistentRead):
        self.assert_consistent = ConsistentRead
        item = self.items.get((Key["pk"], Key["sk"]))
        return {"Item": deepcopy(item)} if item else {}

    def put_item(self, Item, ConditionExpression, ExpressionAttributeValues=None):
        key = (Item["pk"], Item["sk"])
        if key in self.items and (ExpressionAttributeValues is None or
                                  self.items[key]["created_at"] >= ExpressionAttributeValues[":created"]):
            raise ConditionalFailure()
        self.items[key] = deepcopy(Item)

    def update_item(self, Key, UpdateExpression, ConditionExpression, ExpressionAttributeNames=None, ExpressionAttributeValues=None, ReturnValues=None):
        item = self.items.get((Key["pk"], Key["sk"]))
        v = ExpressionAttributeValues
        if UpdateExpression.startswith("ADD used"):
            used = (item or {}).get("used", 0)
            if used >= v[":limit"]:
                raise ConditionalFailure()
            self.items[(Key["pk"], Key["sk"])] = {"used": used + 1}
            return {}
        if "lease_token = :token, lease_until" in UpdateExpression:
            if not item or item["status"] != "pending":
                raise ConditionalFailure()
            item.update(status="processing", lease_token=v[":token"], lease_until=v[":until"])
        elif "recovery_count" in UpdateExpression:
            if not item or item["status"] != "processing" or item["lease_until"] >= v[":now"] or item.get("recovery_count", 0) >= 1:
                raise ConditionalFailure()
            item.update(status="pending", recovery_count=item.get("recovery_count", 0) + 1)
            del item["lease_token"], item["lease_until"]
        elif "SET #status = :failed REMOVE" in UpdateExpression:
            if not item or item["status"] != "processing" or item["lease_until"] >= v[":now"] or item.get("recovery_count", 0) < 1:
                raise ConditionalFailure()
            item.update(status="failed")
            del item["lease_token"], item["lease_until"]
        else:
            if not item or item["status"] != "processing" or item["lease_token"] != v[":token"] or item["lease_until"] < v[":now"]:
                raise ConditionalFailure()
            item.update(status=v[":status"], result_key=v[":result"])
            del item["lease_token"], item["lease_until"]
        return {"Attributes": deepcopy(item)}


class InvestigationStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = InvestigationStore(FakeTable())

    def test_idempotency_and_owner_isolation(self):
        self.store.create("ana", ID, "run-1", 0)
        self.assertEqual(self.store.create("ana", ID, "run-1", 1)["created_at"], 0)
        with self.assertRaises(ValueError):
            self.store.create("ana", ID, "run-2", 1)
        self.assertIsNone(self.store.get("otra", ID))

    def test_expired_worker_cannot_overwrite_new_attempt(self):
        self.store.create("ana", ID, "run-1", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.claim("ana", ID, "new", 5, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.claim("ana", ID, "new", 12, 10)
        self.store.recover_expired("ana", ID, 12)
        self.store.claim("ana", ID, "new", 12, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.finish("ana", ID, "old", 13, "completed", "r.json")
        self.assertEqual(self.store.finish("ana", ID, "new", 13, "completed", "r.json")["status"], "completed")

    def test_expired_lease_can_be_recovered_once(self):
        self.store.create("ana", ID, "run-1", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.recover_expired("ana", ID, 11)
        self.assertEqual(self.store.recover_expired("ana", ID, 12)["status"], "pending")
        self.store.claim("ana", ID, "new", 12, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.finish("ana", ID, "old", 13, "completed", "old.json")
        with self.assertRaises(ConditionalFailure):
            self.store.recover_expired("ana", ID, 23)

    def test_exhausted_expired_attempt_can_be_closed_without_stale_write(self):
        self.store.create("ana", ID, "run-1", 0)
        self.store.claim("ana", ID, "old", 1, 10)
        self.store.recover_expired("ana", ID, 12)
        self.store.claim("ana", ID, "new", 12, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.fail_expired("ana", ID, 22)
        self.assertEqual(self.store.fail_expired("ana", ID, 23)["status"], "failed")
        with self.assertRaises(ConditionalFailure):
            self.store.finish("ana", ID, "new", 23, "completed", "late.json")
