import io
import json
import unittest

from silencio.aws.objects import load_s3_records, MAX_BYTES


class FakeS3:
    def __init__(self, data, length=None):
        self.stream = io.BytesIO(data)
        self.length = len(data) if length is None else length
        self.calls = []

    def get_object(self, **kwargs):
        self.calls.append(kwargs)
        return {"Body": self.stream, "ContentLength": self.length}


class S3InputTests(unittest.TestCase):
    def test_reads_json_and_closes_stream(self):
        client = FakeS3(json.dumps([{"id": "1"}]).encode())
        self.assertEqual(load_s3_records(client, "bucket", "entrada/datos.json"), [{"id": "1"}])
        self.assertEqual(client.calls, [{"Bucket": "bucket", "Key": "entrada/datos.json"}])
        self.assertTrue(client.stream.closed)

    def test_rejects_oversized_body_even_if_metadata_is_wrong(self):
        client = FakeS3(b"x" * (MAX_BYTES + 1), length=1)
        with self.assertRaises(ValueError):
            load_s3_records(client, "bucket", "lote.json")
        self.assertTrue(client.stream.closed)

    def test_rejects_invalid_json_shape(self):
        client = FakeS3(b'{"unexpected": 1}')
        with self.assertRaises(ValueError):
            load_s3_records(client, "bucket", "lote.json")
        self.assertTrue(client.stream.closed)
