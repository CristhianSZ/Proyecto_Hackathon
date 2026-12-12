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

    def put_item(self, Item, ConditionExpression):
        key = (Item["pk"], Item["sk"])
        if key in self.items:
            raise ConditionalFailure()
        self.items[key] = deepcopy(Item)

    def update_item(self, Key, UpdateExpression, ConditionExpression, ExpressionAttributeNames, ExpressionAttributeValues, ReturnValues):
        item = self.items.get((Key["pk"], Key["sk"]))
        v = ExpressionAttributeValues
        if "lease_token = :token, lease_until" in UpdateExpression:
            if not item or not (item["status"] == "pending" or (item["status"] == "processing" and item["lease_until"] < v[":now"])):
                raise ConditionalFailure()
            item.update(status="processing", lease_token=v[":token"], lease_until=v[":until"])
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
        self.store.claim("ana", ID, "new", 12, 10)
        with self.assertRaises(ConditionalFailure):
            self.store.finish("ana", ID, "old", 13, "completed", "r.json")
        self.assertEqual(self.store.finish("ana", ID, "new", 13, "completed", "r.json")["status"], "completed")
