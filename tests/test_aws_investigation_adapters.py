import io
import json
import unittest
import uuid

from silencio.aws.investigation_adapters import make_dispatch, make_reports

OWNER = "user-1"


class FakeLambda:
    def __init__(self, status=202):
        self.status, self.calls = status, []

    def invoke(self, **kw):
        self.calls.append(kw)
        return {"StatusCode": self.status}


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, **kw):
        self.objects[Key] = Body

    def get_object(self, Bucket, Key):
        body = self.objects[Key]
        return {"Body": io.BytesIO(body), "ContentLength": len(body)}


class AdaptersTest(unittest.TestCase):
    def test_dispatch_invokes_async_and_rejects_non_202(self):
        iid = str(uuid.uuid4())
        client = FakeLambda()
        make_dispatch(client, "fn")(OWNER, iid)
        self.assertEqual(client.calls[0]["InvocationType"], "Event")
        with self.assertRaises(RuntimeError):
            make_dispatch(FakeLambda(500), "fn")(OWNER, iid)

    def test_report_roundtrip_and_owner_isolation(self):
        s3, iid, tok = FakeS3(), str(uuid.uuid4()), str(uuid.uuid4())
        save, load = make_reports(s3, "b")
        key = save(OWNER, iid, tok, {"ok": 1})
        self.assertEqual(load(OWNER, iid, key), {"ok": 1})
        with self.assertRaises(ValueError):
            load("otro", iid, key)

    def test_rejects_oversized_report(self):
        save, _ = make_reports(FakeS3(), "b")
        with self.assertRaises(ValueError):
            save(OWNER, str(uuid.uuid4()), str(uuid.uuid4()), {"x": "a" * 1024 * 1024})


if __name__ == "__main__":
    unittest.main()
