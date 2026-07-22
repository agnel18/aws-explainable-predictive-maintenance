"""Read-only Lambda Function URL API for the diagnostic dashboard."""
import json
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

TABLE = os.environ["TABLE_NAME"]
MACHINE = os.environ.get("MACHINE", "CNC-Line3")
READ_WINDOW = int(os.environ.get("READ_WINDOW", "40"))
WARN_VIBE = float(os.environ.get("WARN_VIBE", "4.5"))
ALARM_VIBE = float(os.environ.get("ALARM_VIBE", "7.1"))

table = boto3.resource("dynamodb").Table(TABLE)


def _float_or_none(value):
    return float(value) if isinstance(value, Decimal) else value


def _response(status_code, body):
    # CORS is configured on the Lambda Function URL in template.yaml. Returning
    # Access-Control-* here too can produce duplicate headers in browsers.
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(body),
    }


def handler(event, context):
    method = ((event.get("requestContext", {}) or {}).get("http", {}) or {}).get("method", "GET")
    if method == "OPTIONS":
        return _response(204, {})
    if method != "GET":
        return _response(405, {"error": "method_not_allowed"})

    machine = ((event.get("queryStringParameters") or {}).get("machine") or MACHINE).strip()
    if not machine or len(machine) > 128:
        return _response(400, {"error": "invalid_machine"})

    result = table.query(
        KeyConditionExpression=Key("pk").eq(machine),
        ScanIndexForward=False,
        Limit=READ_WINDOW,
        ConsistentRead=True,
    )
    items = list(reversed(result.get("Items", [])))

    readings = [
        {
            "ts": int(item["sk"]),
            "temp": _float_or_none(item.get("temp")),
            "vibe": _float_or_none(item.get("vibe")),
            "state": item.get("state", "OK"),
        }
        for item in items
    ]
    latest = {}
    if items:
        last = items[-1]
        latest = {
            "state": last.get("state", "OK"),
            "latest": _float_or_none(last.get("vibe")),
            "slope": _float_or_none(last.get("slope")),
            "rul_low": _float_or_none(last.get("rul_low")),
            "rul_high": _float_or_none(last.get("rul_high")),
            "explanation": last.get("explanation", ""),
            "ts": int(last["sk"]),
        }

    return _response(
        200,
        {
            "machine": machine,
            "warn": WARN_VIBE,
            "alarm": ALARM_VIBE,
            "readings": readings,
            "latest": latest,
        },
    )
