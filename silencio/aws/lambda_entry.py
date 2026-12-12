"""Punto de entrada Lambda: API HTTP (JWT) y worker asíncrono con clientes reales."""
import json
import os

import boto3

from silencio.aws.investigation_adapters import make_dispatch, make_reports
from silencio.aws.investigation_api import make_handler
from silencio.aws.investigation_store import InvestigationStore
from silencio.aws.investigation_worker import make_worker
from silencio.investigator import investigate

import time

BUCKET, TABLE = os.environ["DATA_BUCKET"], os.environ["STATE_TABLE"]
s3 = boto3.client("s3")
store = InvestigationStore(boto3.resource("dynamodb").Table(TABLE))
save, _load = make_reports(s3, BUCKET)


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


def handler(event, context=None):
    return worker(event, context) if "investigation_id" in event and "owner" in event else api(event, context)
