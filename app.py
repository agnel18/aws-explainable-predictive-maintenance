"""AWS IoT Rule -> Lambda compute function for explainable predictive maintenance."""
import json
import logging
import os
import time
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

cw = boto3.client("cloudwatch")
ddb = boto3.resource("dynamodb")

NAMESPACE = os.environ.get("METRIC_NAMESPACE", "Factory/CNC")
TABLE = os.environ["TABLE_NAME"]
WINDOW = int(os.environ.get("WINDOW", "8"))
MIN_POINTS = int(os.environ.get("MIN_POINTS", "4"))
WARN_VIBE = float(os.environ.get("WARN_VIBE", "4.5"))
ALARM_VIBE = float(os.environ.get("ALARM_VIBE", "7.1"))
TTL_SECONDS = int(os.environ.get("TTL_SECONDS", "3600"))
SLOPE_EPS = float(os.environ.get("SLOPE_EPS", "0.02"))

table = ddb.Table(TABLE)


def _num(value, field):
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"field '{field}' is missing or non-numeric: {value!r}") from exc


def _slope(ys):
    """Least-squares slope of values against reading index (rise per reading)."""
    n = len(ys)
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return 0.0
    return sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator


def analyze(vibe_window):
    """Return state, trend, RUL range, and a deterministic explanation."""
    latest = vibe_window[-1]
    count = len(vibe_window)
    state = "ALARM" if latest >= ALARM_VIBE else "WARN" if latest >= WARN_VIBE else "OK"
    result = {
        "state": state,
        "latest": round(latest, 2),
        "n": count,
        "slope": None,
        "rul_low": None,
        "rul_high": None,
        "explanation": "",
    }

    if count < MIN_POINTS:
        result["explanation"] = f"Collecting data ({count}/{MIN_POINTS} readings) before trend/RUL."
        return result

    slope = _slope(vibe_window)
    result["slope"] = round(slope, 3)

    if state == "ALARM":
        result["explanation"] = (
            f"Vibration {latest:.1f} mm/s at or above the {ALARM_VIBE:.1f} mm/s "
            "ALARM band. Inspect now."
        )
    elif slope > SLOPE_EPS:
        eta = (ALARM_VIBE - latest) / slope
        low = max(0, int(round(eta * 0.8)))
        high = max(low, int(round(eta * 1.25)))
        result["rul_low"], result["rul_high"] = low, high
        result["explanation"] = (
            f"Vibration {latest:.1f} mm/s and rising ~{slope:.2f} mm/s per reading over the last {count}. "
            f"At this rate the {ALARM_VIBE:.1f} mm/s ALARM is ~{low}-{high} readings away "
            "(current-rate estimate, +/-25%). Schedule inspection before then."
        )
    else:
        result["explanation"] = (
            f"Vibration {latest:.1f} mm/s, stable or declining "
            f"(trend {slope:+.2f} mm/s per reading). No ALARM projected at the current rate."
        )
    return result


def lambda_handler(event, context):
    logger.info("received: %s", json.dumps(event))
    try:
        machine = str(event.get("machine", "unknown")).strip()
        if not machine or len(machine) > 128:
            raise ValueError("field 'machine' must contain 1-128 characters")
        temp = _num(event.get("temp"), "temp")
        vibe = _num(event.get("vibe"), "vibe")
        timestamp = int(event.get("timestamp") or 0)
        if not (-50 <= temp <= 250):
            raise ValueError(f"field 'temp' is outside the demo validation range: {temp}")
        if not (0 <= vibe <= 100):
            raise ValueError(f"field 'vibe' is outside the demo validation range: {vibe}")
    except ValueError as err:
        logger.error("bad payload, skipping: %s", err)
        return {"status": "skipped", "reason": str(err)}

    if timestamp <= 0:
        timestamp = int(time.time())

    cw.put_metric_data(
        Namespace=NAMESPACE,
        MetricData=[
            {
                "MetricName": "TemperatureC",
                "Dimensions": [{"Name": "MachineId", "Value": machine}],
                "Value": temp,
                "Unit": "None",
            },
            {
                "MetricName": "VibrationVelocityMmS",
                "Dimensions": [{"Name": "MachineId", "Value": machine}],
                "Value": vibe,
                "Unit": "None",
            },
        ],
    )

    previous = table.query(
        KeyConditionExpression=Key("pk").eq(machine),
        ScanIndexForward=False,
        Limit=WINDOW - 1,
        ConsistentRead=True,
    )
    history = list(reversed(previous.get("Items", [])))
    vibe_window = [float(reading["vibe"]) for reading in history] + [vibe]
    analysis = analyze(vibe_window)

    item = {
        "pk": machine,
        "sk": timestamp,
        "temp": Decimal(str(round(temp, 2))),
        "vibe": Decimal(str(round(vibe, 2))),
        "state": analysis["state"],
        "explanation": analysis["explanation"],
        "ttl": timestamp + TTL_SECONDS,
    }
    if analysis["slope"] is not None:
        item["slope"] = Decimal(str(analysis["slope"]))
    if analysis["rul_low"] is not None:
        item["rul_low"] = analysis["rul_low"]
    if analysis["rul_high"] is not None:
        item["rul_high"] = analysis["rul_high"]
    table.put_item(Item=item)

    logger.info(
        "machine=%s temp=%.1fC vibe=%.2f state=%s rul=%s-%s",
        machine,
        temp,
        vibe,
        analysis["state"],
        analysis["rul_low"],
        analysis["rul_high"],
    )
    return {
        "status": "ok",
        "state": analysis["state"],
        "rul_low": analysis["rul_low"],
        "rul_high": analysis["rul_high"],
    }
