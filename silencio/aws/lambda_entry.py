"""Punto de entrada Lambda: API HTTP (JWT) y worker asíncrono con clientes reales."""
import json
import os

import boto3

from silencio.aws.investigation_adapters import make_dispatch, make_reports
from silencio.aws.investigation_api import make_handler
from silencio.aws.investigation_store import InvestigationStore
from silencio.aws.investigation_worker import make_worker
from silencio.aws.panel_api import make_panel
from silencio.investigator import investigate

import time

BUCKET, TABLE = os.environ["DATA_BUCKET"], os.environ["STATE_TABLE"]
s3 = boto3.client("s3")
store = InvestigationStore(boto3.resource("dynamodb").Table(TABLE))
save, load = make_reports(s3, BUCKET)


def get_run(owner, run_id):
    # ponytail: las ejecuciones viven en S3 como runs/<owner>/<run_id>.json; sin listado ni índice.
    try:
        body = s3.get_object(Bucket=BUCKET, Key=f"runs/{owner}/{run_id}.json")["Body"].read(1024 * 1024)
    except s3.exceptions.NoSuchKey:
        return None
    return json.loads(body)


api = make_handler(store, get_run, make_dispatch(boto3.client("lambda"), os.environ["AWS_LAMBDA_FUNCTION_NAME"]),
                   time.time)
worker = make_worker(store, get_run, investigate, save, time.time)


class _Io:
    def get(self, key):
        try:
            return json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read(1024 * 1024))
        except s3.exceptions.NoSuchKey:
            return None

    def put(self, key, value):
        s3.put_object(Bucket=BUCKET, Key=key, Body=json.dumps(value, ensure_ascii=False).encode(),
                      ContentType="application/json")

    def recent(self, prefix, n):
        pages = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=prefix)
        objs = sorted((o for p in pages for o in p.get("Contents", [])), key=lambda o: o["LastModified"], reverse=True)
        return [o["Key"] for o in objs[:n]]


panel = make_panel(store, _Io(), make_dispatch(boto3.client("lambda"), os.environ["AWS_LAMBDA_FUNCTION_NAME"]), load, time.time)


def handler(event, context=None):
    if "investigation_id" in event and "owner" in event:
        return worker(event, context)
    return (panel if event.get("rawPath", "").startswith("/api/") else api)(event, context)
