"""Lectura acotada de lotes privados de S3 mediante un cliente inyectado."""

from pathlib import PurePosixPath

from silencio.io import parse_records

MAX_BYTES = 5 * 1024 * 1024


def load_s3_records(client, bucket, key):
    if not isinstance(bucket, str) or not bucket or not isinstance(key, str) or not key:
        raise ValueError("Se necesita un bucket y una clave")
    response = client.get_object(Bucket=bucket, Key=key)
    stream = response["Body"]
    try:
        if response.get("ContentLength", 0) > MAX_BYTES:
            raise ValueError("El archivo supera los 5 MB")
        data = stream.read(MAX_BYTES + 1)
        return parse_records(data, PurePosixPath(key).suffix)
    finally:
        stream.close()
