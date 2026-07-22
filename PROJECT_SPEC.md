# Explainable Predictive Maintenance — IoT Monitoring + Early Warning

**Self-contained project spec. This merges B1 and I2 and supersedes both.** It's the **predictive-maintenance anchor of the MECE-6** (hero service: **AWS IoT Core**). B1 gave a solid real-time monitoring + no-spam alerting spine; I2 gave transparent, explainable early warning (trend, RUL, "why"). Fused, they're a clear level-up and the reason to keep only one: the trend/RUL layer **warns you before the alarm threshold is crossed**, which B1 alone can't do, while B1's CloudWatch spine keeps the alerting disciplined, which I2 lacked. B2 (a std-dev subset) and A2 (a redundant SageMaker anomaly build) are cut; where managed ML would go is marked explicitly (§15).

**Pillar:** Predictive Maintenance, Real-Time Monitoring & Explainable Early Warning.

**Positioning:** A maintenance lead watches a machine's vibration climb; the dashboard counts down — *"ALARM ~6 readings away… ~3… ~1"* — with a plain-language reason, **before** the escalation e-mail ever fires. Healthy machines don't cry wolf. Every alert points at the exact number, threshold, and trend that caused it. No hardware, runs on free tier.

---

## 1. What this is — and what it is not

A serverless demo that ingests simulated CNC sensor data over IoT Core, charts it live, **projects a remaining-useful-life (RUL) range from the trend**, explains every state in plain language, and sends a **single** e-mail on a bad-state transition (and one on recovery).

- **It is:** a credible, deployable-as-IaC starter that shows both monitoring *and* explainable early warning.
- **It is not:** a production condition-monitoring platform or a validated ML failure model — and it never claims to be. The RUL is a transparent current-rate projection with an uncertainty band, not a probabilistic failure prediction. The path to managed ML is in §15.

**Services (core — 5):** AWS IoT Core, AWS Lambda, Amazon CloudWatch, Amazon DynamoDB, Amazon SNS. **Optional 6th (§11):** Amazon Bedrock, to paraphrase the deterministic explanation into friendlier prose — clearly fenced off; the core claims no "AI."

**What this proves — and what it does NOT** (put this in the README):

| Proves | Does NOT prove |
|---|---|
| A clean, event-driven IoT → analysis → alert pipeline that runs end-to-end | A specific dollar saving (ROI is computed live from the prospect's numbers, §13) |
| **Discrimination:** a healthy machine does *not* alert; a degrading one does (kills the "you rigged it" objection) | A validated RUL — it's a transparent current-rate projection with a range, not an ML model |
| **Early warning:** the RUL range counts down *before* the alarm threshold is crossed | Production accuracy on your equipment (needs your data + your thresholds) |
| **Explainability:** every alert cites the exact value, threshold, and trend | That thresholds transfer between machines (they're ISO-illustrative parameters, §4) |
| No-spam alerting (one e-mail on ALARM, one on recovery) + cost understood to the cent | Anything a real failure-labelled dataset would (that's where SiteWise/SageMaker plug in, §15) |

---

## 2. The combined value (why B1 + I2 is more than either)

- **B1 alone is reactive:** CloudWatch alarms fire *when* vibration crosses the ALARM band. Useful, but it tells you the machine is already in a bad state.
- **I2's contribution makes it predictive:** the same Lambda computes the vibration **trend** and projects **how many readings until ALARM at the current rate** — so the dashboard shows the countdown while the machine is still in the WARN band, before the alarm. In the demo, at ~4.0 mm/s it reads *"ALARM ~5–7 readings away"*; at ~6.8 mm/s, *"~0–1 readings away."*
- **B1's contribution keeps I2 disciplined:** notification rides on CloudWatch **alarm state transitions**, so the inbox gets one e-mail on ALARM and one on recovery — not a message per reading. I2's standalone design published from the Lambda; folding it onto CloudWatch alarms is the cleaner, no-spam pattern.

Net: **monitor in real time, see the failure coming with an explained countdown, and escalate once — cleanly.**

---

## 3. Units and thresholds (say these out loud to a maintenance audience)

Unitless numbers are the fastest way to look like you've never walked a plant floor. Real units, ISO-referenced, parameterised in one place:

| Signal | Unit | Example WARN | Example ALARM | Basis |
|---|---|---|---|---|
| Bearing/spindle temperature | °C | 70 | 85 | Illustrative bearing-housing values; configurable to OEM spec |
| Vibration velocity (RMS) | mm/s | 4.5 | 7.1 | ISO 10816-3 / 20816 zone boundaries, medium machine, rigid mount |

**Say this in the room:** *"Thresholds are examples for a mid-size, rigidly-mounted machine per ISO 10816-3. Your real limits come from the machine class and OEM data sheet — this is a parameter, not a hard-coded guess."* Thresholds live in the CloudWatch alarms and the Lambda env vars (SAM parameters), not scattered through code.

---

## 4. Landscape & currency (why rules-based + explainable is a deliberate choice)

Use this in the pitch and README — it signals you know the current AWS landscape:

- **Amazon Lookout for Equipment** — the managed ML service the classic predictive-maintenance case studies used — has been **closed to new customers** and AWS will **discontinue support on 7 October 2026**. Building your headline on it would look dated (exactly the mistake to avoid).
- The AWS-recommended managed path is now **AWS IoT SiteWise**, which added **native anomaly detection** in 2025, or a custom **SageMaker** model.
- So the transparent, rules-based, explainable build here is a *deliberate* choice, not naïveté: it's fully auditable, has zero training cost, and cleanly marks where a managed ML "decide" box would drop in (§15). Positioning against the *current* landscape looks sharp; leaning on a sunsetting service doesn't.

*(Verify these on the AWS Lookout for Equipment page and the SiteWise anomaly-detection docs before quoting dates.)*

---

## 5. Architecture

```
simulate.py  (P-F degradation: temp °C + vibration mm/s RMS; healthy OR degrading)
    │  iot-data Publish  →  topic: factory/cnc/line3
    ▼
AWS IoT Core  →  IoT Rule (SELECT * FROM 'factory/cnc/line3')
    ▼
Compute Lambda (app.py) — one function, two jobs:
    ├─ MONITORING: parse+validate → PutMetricData(TemperatureC, VibrationVelocityMmS)
    │                                     │
    │                                     ▼
    │                        CloudWatch metrics ──► Dashboard (live)
    │                                     └────────► Alarms (state transition) ──► SNS ──► e-mail
    │                                                (one on OK→ALARM, one on ALARM→OK)
    └─ EARLY WARNING: append to rolling window in DynamoDB → slope (trend)
                      → RUL range to ALARM at current rate → deterministic explanation
                      → write reading + analysis to DynamoDB (TTL self-clean)
                                          │ read
                                          ▼
                            Read-API Lambda (Function URL, CORS)
                                          │ fetch
                                          ▼
                            Static dashboard (dashboard.html)
                              • vibration + temp trend, WARN/ALARM lines, fault zone
                              • RUL shown as a RANGE (band), never a fake single gauge
                              • state banner + "why did this fire?" panel
                              • [optional] Bedrock "explain in plain English"
```

**Three design points a technical buyer will respect:**
1. **Notification is on CloudWatch alarm state transitions, not the Lambda** — one e-mail on ALARM, one on recovery, no matter how many readings arrive. (No inbox flood.)
2. **The intelligence (trend/RUL/explanation) is computed once per reading and stored in DynamoDB**, so the diagnostic dashboard and any downstream consumer read a single source of truth.
3. **The transport is labelled correctly:** `iot-data publish` reaches IoT Core over the **HTTPS data endpoint** using IAM (SigV4) — not an MQTT-over-cert session. Genuine MQTT + X.509 is Appendix A.

---

## 6. Honest timing (don't overclaim)

- **Dashboard / metrics:** update within a few seconds of each publish — the fast visual, and where the RUL countdown is visible.
- **Alarm e-mail:** a standard-resolution (60 s) alarm evaluating 1 datapoint lands the e-mail within roughly **1–2 minutes**. Correct, free, no-spam.
- The **early warning beats the alarm**: because the RUL is computed on every reading, the dashboard shows the countdown *minutes before* the alarm e-mail — that's the point of the trend layer.
- Want a faster live alert? High-resolution (10 s) alarms fire in ~10–30 s but cost ~$0.30/alarm/month and are **not** free. Note it as a tunable trade-off; don't imply sub-minute alerting is free.

---

## 7. Cost & Free Tier — accurate for both account types (July 2026)

This is one of the genuinely **near-$0** projects (unlike the Bedrock- or SageMaker-based ones). Adding DynamoDB and a Function URL to B1's stack keeps it inside always-free limits.

- **Legacy accounts (pre-July 2025):** IoT Core 12-month free tier (hundreds of thousands of messages), always-free Lambda (1M req + 400k GB-s), always-free DynamoDB (25 GB), always-free SNS (1M publishes), CloudWatch basic + 10 free alarms. This demo's ~45 messages, handful of invocations, and few KB of DynamoDB sit far inside all of these. **Function URL** adds no per-request charge beyond the Lambda.
- **New accounts (post-July 2025 credit plan):** promotional credits rather than the 12-month IoT tier; the whole demo costs a few cents of credit at most (and on the Free plan, cannot bill you — it pauses at zero).

**Do this, in order:** create a **$1 budget alert**; deploy; run the capped simulator; **tear down** (§17); verify with `aws freetier get-free-tier-usage --region us-east-1`. Belt-and-suspenders: **TTL** on DynamoDB items self-cleans storage; tag everything `project=explainable-pdm`.

---

## 8. Build — the complete artifacts

**Path A — one-shot IaC (recommended):** deploy the SAM template (§8.6), confirm the SNS e-mail, run the simulator, open the dashboard. **Path B — console:** build each resource by hand from the same artifacts.

> **Region rule (the silent killer):** pick ONE region and use it everywhere — the simulator's `REGION`, the console, every resource. Publishing to one region while the rule lives in another fails *silently*. Default `us-east-1`; change in exactly one place per file.

### 8.1 `simulate.py` — P-F degradation, temp + vibration, healthy/degrading

```python
"""
simulate.py - publish a P-F degradation profile (temp deg C + vibration mm/s RMS) to AWS IoT Core.
Two profiles: healthy (stays in band -> no alarm) and degrading (rises past WARN then ALARM, then recovers).
Transport: iot-data publish over the HTTPS data endpoint (IAM/SigV4). --dry-run prints without publishing.
"""
import argparse
import json
import random
import time

REGION = "us-east-1"          # must match the region of your IoT Rule / stack
TOPIC = "factory/cnc/line3"
MACHINE = "CNC-Line3"

BASE_VIBE = 1.8               # healthy vibration velocity (mm/s RMS)
BASE_TEMP = 60.0             # healthy bearing temperature (deg C)
NOISE_V = 0.15               # Gaussian measurement noise (vibration)
NOISE_T = 1.5                # Gaussian measurement noise (temperature)
WARN_V = 4.5                 # ISO 10816 "unsatisfactory" (illustrative)
ALARM_V = 7.1                # ISO 10816 "unacceptable"   (illustrative)


def fault(i, n, profile):
    """P-F curve: flat baseline, then a knee, then non-linear accelerating growth, then recovery."""
    knee = int(n * 0.4)
    peak = int(n * 0.8)
    if profile == "healthy" or i < knee:
        return 0.0
    if i <= peak:
        return 0.12 * (i - knee) ** 1.4                 # accelerating fault growth
    peak_val = 0.12 * (peak - knee) ** 1.4
    span = max(1, n - 1 - peak)
    return max(0.0, peak_val * (1 - (i - peak) / span))  # linear recovery back to baseline


def series(profile, n, seed):
    random.seed(seed)
    for i in range(n):
        f = fault(i, n, profile)
        vibe = max(0.0, BASE_VIBE + f + random.gauss(0, NOISE_V))
        temp = BASE_TEMP + 4.0 * f + random.gauss(0, NOISE_T)   # temperature tracks the same fault
        yield round(vibe, 2), round(temp, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=["healthy", "degrading"], default="degrading")
    ap.add_argument("--n", type=int, default=45)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true", help="print the series without publishing")
    args = ap.parse_args()

    client = None
    if not args.dry_run:
        import boto3
        client = boto3.client("iot-data", region_name=REGION)
    for vibe, temp in series(args.profile, args.n, args.seed):
        payload = {"machine": MACHINE, "temp": temp, "vibe": vibe, "timestamp": int(time.time())}
        flag = "ALARM" if vibe >= ALARM_V else "WARN" if vibe >= WARN_V else "ok"
        if args.dry_run:
            print(f"{vibe:>5} mm/s  {temp:>5} C  [{flag}]")
        else:
            client.publish(topic=TOPIC, qos=1, payload=json.dumps(payload))
            print("sent", payload, flag)
            time.sleep(3)
    print(f"done: {args.n} readings ({args.profile})")


if __name__ == "__main__":
    main()
```

Run `python simulate.py --dry-run --profile degrading` first (no AWS calls) to see the series climb ok → WARN → ALARM → recover. Then run without `--dry-run` to publish.

### 8.2 `app.py` — compute Lambda (monitoring + early warning)

```python
"""
app.py - IoT Rule -> compute Lambda for explainable predictive maintenance.

Merges two capabilities in one function:
  MONITORING (CloudWatch spine): parse + validate one reading, write TemperatureC and
    VibrationVelocityMmS custom metrics. CloudWatch ALARMS (not this Lambda) send the e-mail,
    so the inbox is not spammed.
  EARLY WARNING (intelligence): maintain a rolling window in DynamoDB, compute the vibration
    TREND (slope), project a Remaining-Useful-Life RANGE to the ALARM band at the current rate,
    and build a deterministic plain-language EXPLANATION. These are written onto the reading item
    for the diagnostic dashboard to read - and give warning BEFORE the alarm threshold is crossed.

Notification stays on CloudWatch alarm state transitions (one e-mail on ALARM, one on recovery).
"""
import os
import json
import time
import logging
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

cw = boto3.client("cloudwatch")
ddb = boto3.resource("dynamodb")

NAMESPACE = os.environ.get("METRIC_NAMESPACE", "Factory/CNC")
TABLE = os.environ["TABLE_NAME"]
WINDOW = int(os.environ.get("WINDOW", "8"))          # readings used for the trend
MIN_POINTS = int(os.environ.get("MIN_POINTS", "4"))  # need this many before projecting
WARN_VIBE = float(os.environ.get("WARN_VIBE", "4.5"))
ALARM_VIBE = float(os.environ.get("ALARM_VIBE", "7.1"))
TTL_SECONDS = int(os.environ.get("TTL_SECONDS", "3600"))
SLOPE_EPS = 0.02                                     # ignore trends below this (noise)

table = ddb.Table(TABLE)


def _num(value, field):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"field '{field}' is missing or non-numeric: {value!r}")


def _slope(ys):
    """Least-squares slope of ys against its index (rise per reading). Pure Python (no numpy)."""
    n = len(ys)
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


def analyze(vibe_window):
    """Trend + RUL range + deterministic explanation for the vibration window."""
    latest = vibe_window[-1]
    n = len(vibe_window)
    state = "ALARM" if latest >= ALARM_VIBE else "WARN" if latest >= WARN_VIBE else "OK"
    out = {"state": state, "latest": round(latest, 2), "n": n,
           "slope": None, "rul_low": None, "rul_high": None, "explanation": ""}

    if n < MIN_POINTS:
        out["explanation"] = f"Collecting data ({n}/{MIN_POINTS} readings) before trend/RUL."
        return out

    slope = _slope(vibe_window)
    out["slope"] = round(slope, 3)

    if state == "ALARM":
        out["explanation"] = (f"Vibration {latest:.1f} mm/s at or above the {ALARM_VIBE:.1f} mm/s "
                              f"ALARM band. Inspect now.")
    elif slope > SLOPE_EPS:
        eta = (ALARM_VIBE - latest) / slope            # readings to ALARM at the current rate
        low = max(0, int(round(eta * 0.8)))
        high = int(round(eta * 1.25))
        out["rul_low"], out["rul_high"] = low, high
        out["explanation"] = (
            f"Vibration {latest:.1f} mm/s and rising ~{slope:.2f} mm/s per reading over the last {n}. "
            f"At this rate the {ALARM_VIBE:.1f} mm/s ALARM is ~{low}-{high} readings away "
            f"(current-rate estimate, +/-25%). Schedule inspection before then.")
    else:
        out["explanation"] = (f"Vibration {latest:.1f} mm/s, stable or declining "
                              f"(trend {slope:+.2f} mm/s per reading). No ALARM projected at the current rate.")
    return out


def lambda_handler(event, context):
    logger.info("received: %s", json.dumps(event))
    try:
        machine = str(event.get("machine", "unknown"))
        temp = _num(event.get("temp"), "temp")
        vibe = _num(event.get("vibe"), "vibe")
        ts = int(event.get("timestamp") or 0)
    except ValueError as err:
        logger.error("bad payload, skipping: %s", err)
        return {"status": "skipped", "reason": str(err)}
    if ts <= 0:
        ts = int(time.time())

    # 1) MONITORING: custom metrics drive the CloudWatch alarms + dashboard (alarms send the e-mail).
    cw.put_metric_data(
        Namespace=NAMESPACE,
        MetricData=[
            {"MetricName": "TemperatureC", "Dimensions": [{"Name": "MachineId", "Value": machine}],
             "Value": temp, "Unit": "None"},
            {"MetricName": "VibrationVelocityMmS", "Dimensions": [{"Name": "MachineId", "Value": machine}],
             "Value": vibe, "Unit": "None"},
        ],
    )

    # 2) EARLY WARNING: rolling window = previous (WINDOW-1) readings + this one.
    prev = table.query(KeyConditionExpression=Key("pk").eq(machine),
                       ScanIndexForward=False, Limit=WINDOW - 1)
    hist = list(reversed(prev.get("Items", [])))
    vibe_window = [float(r["vibe"]) for r in hist] + [vibe]
    a = analyze(vibe_window)

    # 3) Persist this reading WITH its analysis (the dashboard reads these fields).
    item = {"pk": machine, "sk": ts,
            "temp": Decimal(str(round(temp, 2))), "vibe": Decimal(str(round(vibe, 2))),
            "state": a["state"], "explanation": a["explanation"], "ttl": ts + TTL_SECONDS}
    if a["slope"] is not None:
        item["slope"] = Decimal(str(a["slope"]))
    if a["rul_low"] is not None:
        item["rul_low"] = a["rul_low"]
    if a["rul_high"] is not None:
        item["rul_high"] = a["rul_high"]
    table.put_item(Item=item)

    logger.info("machine=%s temp=%.1fC vibe=%.2f state=%s rul=%s-%s",
                machine, temp, vibe, a["state"], a["rul_low"], a["rul_high"])
    return {"status": "ok", "state": a["state"], "rul_low": a["rul_low"], "rul_high": a["rul_high"]}
```

### 8.3 `read_api.py` — Function URL read API for the dashboard

```python
"""
read_api.py - Lambda Function URL read API for the diagnostic dashboard.
Returns the recent reading window (for the trend chart) plus the latest analysis
(state, slope, RUL range, deterministic explanation) for the machine.
"""
import os
import json
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

ddb = boto3.resource("dynamodb")
TABLE = os.environ["TABLE_NAME"]
MACHINE = os.environ.get("MACHINE", "CNC-Line3")
READ_WINDOW = int(os.environ.get("READ_WINDOW", "40"))
WARN_VIBE = float(os.environ.get("WARN_VIBE", "4.5"))
ALARM_VIBE = float(os.environ.get("ALARM_VIBE", "7.1"))

table = ddb.Table(TABLE)

CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
}


def _f(x):
    return float(x) if isinstance(x, Decimal) else x


def handler(event, context):
    method = ((event.get("requestContext", {}) or {}).get("http", {}) or {}).get("method", "GET")
    if method == "OPTIONS":
        return {"statusCode": 200, "headers": CORS, "body": "{}"}

    machine = (event.get("queryStringParameters") or {}).get("machine", MACHINE)
    r = table.query(KeyConditionExpression=Key("pk").eq(machine),
                    ScanIndexForward=False, Limit=READ_WINDOW)
    items = list(reversed(r.get("Items", [])))

    readings = [{"ts": int(i["sk"]), "temp": _f(i.get("temp")), "vibe": _f(i.get("vibe")),
                 "state": i.get("state", "OK")} for i in items]
    latest = {}
    if items:
        last = items[-1]
        latest = {"state": last.get("state", "OK"), "latest": _f(last.get("vibe")),
                  "slope": _f(last.get("slope")), "rul_low": _f(last.get("rul_low")),
                  "rul_high": _f(last.get("rul_high")), "explanation": last.get("explanation", "")}

    body = {"machine": machine, "warn": WARN_VIBE, "alarm": ALARM_VIBE,
            "readings": readings, "latest": latest}
    return {"statusCode": 200,
            "headers": {"Content-Type": "application/json", **CORS},
            "body": json.dumps(body)}
```

### 8.4 `dashboard.html` — trend + RUL band + "why" panel

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Explainable Predictive Maintenance — CNC-Line3</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  :root{color-scheme:dark}
  body{font-family:system-ui,Arial,sans-serif;margin:0;background:#0f1720;color:#e8eef5}
  header{padding:16px 24px;background:#16202b;border-bottom:1px solid #24303d;display:flex;gap:12px;align-items:center}
  .tag{font-size:12px;color:#8aa0b4;border:1px solid #33475b;border-radius:4px;padding:2px 8px}
  main{max-width:960px;margin:0 auto;padding:24px}
  .banner{padding:12px 16px;border-radius:8px;font-weight:600;border:1px solid #24303d;margin-bottom:16px}
  .cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px}
  .card{background:#16202b;border:1px solid #24303d;border-radius:10px;padding:12px;text-align:center}
  .k{font-size:12px;color:#8aa0b4}
  .v{font-size:22px;font-weight:700;margin-top:4px}
  .why{background:#16202b;border:1px solid #24303d;border-left:4px solid #5aa9e6;border-radius:8px;padding:12px 16px;margin-bottom:16px;line-height:1.5}
  .note{font-size:12px;color:#8aa0b4;margin-top:12px}
</style>
</head>
<body>
<header><strong>Explainable Predictive Maintenance</strong>
  <span class="tag">live trend • RUL countdown • plain-language why</span></header>
<main>
  <div id="banner" class="banner">connecting…</div>
  <div class="cards">
    <div class="card"><div class="k">State</div><div id="state" class="v">—</div></div>
    <div class="card"><div class="k">Latest vibration</div><div id="vibe" class="v">—</div></div>
    <div class="card"><div class="k">Trend</div><div id="slope" class="v">—</div></div>
    <div class="card"><div class="k">RUL to ALARM</div><div id="rul" class="v">—</div></div>
  </div>
  <div id="why" class="why">—</div>
  <canvas id="chart" height="120"></canvas>
  <p class="note">Set <code>FUNCTION_URL</code> below. RUL is a current-rate projection with a ±25% band — a warning, not a guaranteed countdown.</p>
</main>
<script>
const FUNCTION_URL = "https://<your-fn-url>.lambda-url.<region>.on.aws/";  // <-- change
const POLL_MS = 4000;
let chart;
const col = s => s === "ALARM" ? "#d24b53" : s === "WARN" ? "#e0b341" : "#7fe0a8";

async function tick(){
  let d; try{ d = await fetch(FUNCTION_URL).then(r => r.json()); }catch(e){ return; }
  const R = d.readings || [], L = d.latest || {}, st = L.state || "OK";
  const b = document.getElementById("banner");
  b.textContent = st === "ALARM" ? "ALARM — vibration in the unacceptable band. Inspect now."
    : st === "WARN" ? "WARNING — vibration rising toward the ALARM band."
    : "OK — within the normal band.";
  b.style.background = st === "ALARM" ? "#7a1f24" : st === "WARN" ? "#5a4a18" : "#12341f";
  b.style.borderColor = col(st);
  const set = (id, v, c) => { const e = document.getElementById(id); e.textContent = v; if(c) e.style.color = c; };
  set("state", st, col(st));
  set("vibe", L.latest != null ? L.latest.toFixed(2) + " mm/s" : "—");
  set("slope", L.slope != null ? (L.slope >= 0 ? "+" : "") + L.slope.toFixed(2) + " /rd" : "—");
  set("rul", L.rul_low != null ? `~${L.rul_low}\u2013${L.rul_high} readings` : "—");
  document.getElementById("why").textContent = L.explanation || "—";

  const labels = R.map((_, i) => i + 1);
  const data = { labels, datasets: [
    { label: "Vibration mm/s", data: R.map(r => r.vibe), borderColor: "#5aa9e6", yAxisID: "y", tension: .25, pointRadius: 2 },
    { label: "Temp °C", data: R.map(r => r.temp), borderColor: "#c98bdb", yAxisID: "y1", tension: .25, pointRadius: 0, borderDash: [4, 3] },
    { label: `WARN ${d.warn}`, data: labels.map(() => d.warn), borderColor: "#e0b341", borderDash: [6, 4], pointRadius: 0, yAxisID: "y" },
    { label: `ALARM ${d.alarm}`, data: labels.map(() => d.alarm), borderColor: "#d24b53", borderDash: [6, 4], pointRadius: 0, yAxisID: "y" },
  ]};
  const options = { animation: false, scales: {
    y: { position: "left", suggestedMin: 0, suggestedMax: 10, title: { display: true, text: "mm/s RMS", color: "#9fb2c4" }, ticks: { color: "#9fb2c4" }, grid: { color: "#24303d" } },
    y1: { position: "right", suggestedMin: 50, suggestedMax: 95, title: { display: true, text: "°C", color: "#9fb2c4" }, ticks: { color: "#9fb2c4" }, grid: { drawOnChartArea: false } },
    x: { ticks: { color: "#9fb2c4" }, grid: { color: "#24303d" } } },
    plugins: { legend: { labels: { color: "#e8eef5" } } } };
  if(chart){ chart.data = data; chart.options = options; chart.update(); }
  else { chart = new Chart(document.getElementById("chart"), { type: "line", data, options }); }
}
tick(); setInterval(tick, POLL_MS);
</script>
</body>
</html>
```

### 8.5 IAM — least privilege for the publisher (HTTPS/SigV4 path)

Attach to the identity running `simulate.py` (SAM creates the Lambda roles; this is for the publisher). Replace `REGION`, `ACCOUNT_ID`:
```json
{ "Version": "2012-10-17",
  "Statement": [{ "Sid": "PublishSingleTopicOnly", "Effect": "Allow",
    "Action": "iot:Publish",
    "Resource": "arn:aws:iot:REGION:ACCOUNT_ID:topic/factory/cnc/line3" }] }
```

### 8.6 `template.yaml` — SAM (one-shot deploy)

```yaml
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31
Description: Explainable Predictive Maintenance - IoT Core + Lambda + DynamoDB + CloudWatch + SNS

Parameters:
  AlertEmail: { Type: String, Description: E-mail for alarm notifications (confirm after deploy). }
  TempCritical: { Type: Number, Default: 85 }
  VibeWarn: { Type: Number, Default: 4.5 }
  VibeCritical: { Type: Number, Default: 7.1 }

Globals:
  Function:
    Runtime: python3.12
    MemorySize: 128
    Timeout: 15

Resources:

  ReadingsTable:
    Type: AWS::DynamoDB::Table
    Properties:
      TableName: epm-readings
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - { AttributeName: pk, AttributeType: S }
        - { AttributeName: sk, AttributeType: N }
      KeySchema:
        - { AttributeName: pk, KeyType: HASH }
        - { AttributeName: sk, KeyType: RANGE }
      TimeToLiveSpecification: { AttributeName: ttl, Enabled: true }
      Tags: [ { Key: project, Value: explainable-pdm } ]

  AlertTopic:
    Type: AWS::SNS::Topic
    Properties: { DisplayName: FactoryMonitorAlerts }

  AlertSubscription:
    Type: AWS::SNS::Subscription
    Properties: { Protocol: email, Endpoint: !Ref AlertEmail, TopicArn: !Ref AlertTopic }

  ComputeFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: epm-compute
      Handler: app.lambda_handler
      CodeUri: .
      Environment:
        Variables:
          METRIC_NAMESPACE: Factory/CNC
          TABLE_NAME: !Ref ReadingsTable
          WINDOW: "8"
          MIN_POINTS: "4"
          WARN_VIBE: !Ref VibeWarn
          ALARM_VIBE: !Ref VibeCritical
      Policies:
        - DynamoDBCrudPolicy: { TableName: !Ref ReadingsTable }
        - Statement:
            - Effect: Allow
              Action: cloudwatch:PutMetricData
              Resource: "*"
              Condition: { StringEquals: { cloudwatch:namespace: Factory/CNC } }
      Events:
        FromIoT:
          Type: IoTRule
          Properties: { Sql: "SELECT * FROM 'factory/cnc/line3'" }

  ReadApiFunction:
    Type: AWS::Serverless::Function
    Properties:
      FunctionName: epm-read-api
      Handler: read_api.handler
      CodeUri: .
      Environment:
        Variables:
          TABLE_NAME: !Ref ReadingsTable
          MACHINE: CNC-Line3
          READ_WINDOW: "40"
          WARN_VIBE: !Ref VibeWarn
          ALARM_VIBE: !Ref VibeCritical
      Policies:
        - DynamoDBReadPolicy: { TableName: !Ref ReadingsTable }
      FunctionUrlConfig:
        AuthType: NONE
        Cors: { AllowOrigins: ["*"], AllowMethods: ["GET"] }

  TempAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      AlarmName: epm-temp-critical
      Namespace: Factory/CNC
      MetricName: TemperatureC
      Dimensions: [ { Name: MachineId, Value: CNC-Line3 } ]
      Statistic: Maximum
      Period: 60
      EvaluationPeriods: 1
      DatapointsToAlarm: 1
      Threshold: !Ref TempCritical
      ComparisonOperator: GreaterThanOrEqualToThreshold
      TreatMissingData: notBreaching
      AlarmActions: [ !Ref AlertTopic ]
      OKActions: [ !Ref AlertTopic ]

  VibeAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      AlarmName: epm-vibration-critical
      Namespace: Factory/CNC
      MetricName: VibrationVelocityMmS
      Dimensions: [ { Name: MachineId, Value: CNC-Line3 } ]
      Statistic: Maximum
      Period: 60
      EvaluationPeriods: 1
      DatapointsToAlarm: 1
      Threshold: !Ref VibeCritical
      ComparisonOperator: GreaterThanOrEqualToThreshold
      TreatMissingData: notBreaching
      AlarmActions: [ !Ref AlertTopic ]
      OKActions: [ !Ref AlertTopic ]

  Dashboard:
    Type: AWS::CloudWatch::Dashboard
    Properties:
      DashboardName: EPM-Factory-Monitor
      DashboardBody: !Sub |
        { "widgets": [
          { "type":"metric","x":0,"y":0,"width":12,"height":6,"properties":{
              "title":"Temperature (deg C)","region":"${AWS::Region}",
              "metrics":[["Factory/CNC","TemperatureC","MachineId","CNC-Line3"]],
              "yAxis":{"left":{"min":50,"max":100}},
              "annotations":{"horizontal":[{"label":"warn 70","value":70},{"label":"critical 85","value":85,"color":"#d13212"}]},
              "period":10,"stat":"Maximum"}},
          { "type":"metric","x":12,"y":0,"width":12,"height":6,"properties":{
              "title":"Vibration velocity (mm/s RMS)","region":"${AWS::Region}",
              "metrics":[["Factory/CNC","VibrationVelocityMmS","MachineId","CNC-Line3"]],
              "yAxis":{"left":{"min":0,"max":10}},
              "annotations":{"horizontal":[{"label":"warn 4.5","value":4.5},{"label":"critical 7.1","value":7.1,"color":"#d13212"}]},
              "period":10,"stat":"Maximum"}}
        ] }

Outputs:
  ReadApiUrl:
    Description: Put this into dashboard.html FUNCTION_URL
    Value: !GetAtt ReadApiFunctionUrl.FunctionUrl
  DashboardName: { Value: !Ref Dashboard }
  TopicArn: { Value: !Ref AlertTopic }
```

**Deploy (Path A):**
```bash
# app.py, read_api.py, template.yaml in the same folder
sam build
sam deploy --guided --stack-name epm \
  --parameter-overrides AlertEmail=you@example.com \
  --capabilities CAPABILITY_IAM
# THEN: confirm the SNS subscription e-mail. Copy the ReadApiUrl output into dashboard.html.
python simulate.py --profile degrading           # publish the degrading run
```

---

## 9. How the RUL and explanation work (no false precision)

- **Trend:** a least-squares slope of vibration over the last `WINDOW` readings — rise per reading. Robust to the Gaussian noise on each sample.
- **RUL:** project the readings-to-ALARM at the current slope: `(ALARM − latest) / slope`, reported as a **range** (`±25%` band) with the assumption printed. Displayed as a band, **never a single number on a gauge** — a gauge implies an instantaneously-true bounded quantity; RUL is a projection with uncertainty. The band is both more honest and more impressive.
- **Explanation:** a deterministic template filled with the actual numbers, e.g. *"Vibration 5.2 mm/s and rising ~0.35 mm/s per reading over the last 8. At this rate the 7.1 mm/s ALARM is ~5–7 readings away."* Transparent, auditable, free.

*(Verified offline: rising windows produce a shrinking RUL range as they approach ALARM; flat/healthy windows produce no RUL and a "stable, no ALARM projected" message; at/above ALARM produces "inspect now.")*

---

## 10. Optional 6th service — Bedrock plain-English enrichment

The core claims **no AI**. To put a friendly one-liner in the alert, add a tiny Lambda subscribed to `AlertTopic` that reads the latest deterministic explanation from DynamoDB and paraphrases it with a real `Converse`/`InvokeModel` call — don't hard-code a sentence and call it Bedrock. This makes Bedrock the 6th service; update the talk track and only then say "AI." (Bedrock is pay-per-token — a fraction of a cent per alert; verify on the Bedrock pricing page.)

---

## 11. Demo script (7 min, honest)

1. **Frame (30s).** *"Real-time monitoring plus explainable early warning: it sees the failure coming, tells you why in plain language, and escalates once — not fifty times."*
2. **Healthy (90s).** `python simulate.py --profile healthy`. Dashboard trend stays flat in the green band; state OK; **no alert**. *"It doesn't cry wolf — that's the part most demos skip."*
3. **Degrading — the countdown (2m).** `python simulate.py --profile degrading`. Watch vibration climb; the **RUL card counts down** — *"~6 readings to ALARM… ~3… ~1"* — and the "why" panel explains the trend, **before** the alarm e-mail. *"This is the value: we knew it was coming while it was still in the warning band."*
4. **Alarm + recovery (60s).** Vibration crosses 7.1 → CloudWatch alarm → the single escalation e-mail (~1 min). The recovery tail flips it back to OK with one recovery e-mail. Show the temperature line tracking the same fault.
5. **The "why" (30s).** Point at the explanation: exact value, threshold, rate, RUL range — every alert is auditable.
6. **ROI (60s).** Ask their downtime cost/hour and typical late-catch hours; multiply on screen (§13).
7. **Close (30s).** *"This is the SAM template — one command to deploy in your sandbox, one to tear down. And it's shaped so a managed ML model drops into the 'decide' box when you have failure history. Want me to run it?"*

**Objection reactions:** *"Show me the AI"* → only if you deployed §10; otherwise the RUL/explanation are deterministic and you say so. *"Is this least privilege?"* → the publisher policy is topic-scoped; the Lambdas use SAM's table-scoped policies. *"Is the RUL real?"* → it's a transparent current-rate projection with a stated band, not an ML prediction — and that honesty is the point.

---

## 12. ROI you can defend — compute it live

```
Avoided cost per caught incident = hours of downtime avoided × line cost per hour
```
Ask: *"What does an hour of unplanned line downtime cost you, and how many hours does a late catch typically add?"* Multiply on screen. Two real inputs beat any number you bring in the door. If pushed for a benchmark, cite the **~20–40% unplanned-downtime reduction** commonly reported across condition-monitoring deployments as an **industry-reported range, not a promise** for their site.

---

## 13. Nuances (calibration) vs edge cases (failure modes)

**Nuances:** the trend `WINDOW` trades responsiveness vs. noise-robustness (shorter reacts faster, longer is steadier); the RUL band width (`±25%`) is a stated assumption to tune; thresholds are ISO-illustrative parameters, not universal; the RUL is a *current-rate* projection — it widens or should be withheld before the P-F knee.

**Edge cases:** noisy sensors (handled by windowing the slope); healthy-but-noisy machines (no false alert — verified); the knee not yet reached (slope ≈ 0 → no RUL, "stable" message); region mismatch (silent failure — §18); alarm stuck INSUFFICIENT_DATA (no datapoints yet or wrong dimension); a multi-machine fleet (partition key already supports it — add per-machine dashboard rows).

---

## 14. Extensions / path to production

- **Swap the "decide" box for managed ML.** Feed real failure history into **AWS IoT SiteWise** native anomaly detection or a **SageMaker** model; the IoT ingestion, DynamoDB store, alerting, dashboard, and explanation scaffolding stay — you replace only the analysis. Say this; it shows you designed for evolution.
- **Real MQTT + X.509** (Appendix A) or **AWS IoT Greengrass** for true edge compute; **device shadows** for offline persistence.
- **Fleet scale** via IoT rules and per-machine partition keys; **historian** by routing readings to Timestream/S3 for long-horizon trend (flag the cost).
- **IaC everywhere** — the SAM template is the seed; add tests and a CI deploy for the "advanced" story.

---

## 15. Security

- **IAM least privilege.** Publisher scoped to `iot:Publish` on the one topic. The compute Lambda gets DynamoDB CRUD on the one table + namespace-scoped `PutMetricData`; the read Lambda gets DynamoDB **read-only** on the one table. (SAM policy templates enforce the table scoping.)
- **No credentials in code.** Lambdas use their execution roles; config is environment variables.
- **Encryption + hygiene.** DynamoDB and S3 encrypted at rest by default; **TTL** on DynamoDB items; no PII in the demo data. Function URL is `AuthType NONE` for a short demo — use `AWS_IAM`/WAF for anything real.
- **Tag** everything `project=explainable-pdm` for cost tracking and clean teardown.

---

## 16. Teardown (where surprise bills come from)

```bash
sam delete --stack-name epm
aws freetier get-free-tier-usage --region us-east-1   # confirm negligible spend
```
Path B (manual): delete IoT Rule → both Lambdas + roles → DynamoDB table → both alarms → dashboard → SNS subscription + topic → the Budget.

---

## 17. Acceptance checklist — "done" is defined, not vibes

- [ ] `simulate.py --dry-run --profile degrading` prints a series that climbs ok → WARN → ALARM → recovers.
- [ ] IoT Core **MQTT test client** (subscribe `factory/cnc/line3`) shows the messages.
- [ ] Compute Lambda logs show `state=… rul=…`; custom metrics appear under `Factory/CNC`.
- [ ] DynamoDB has reading items with `state`, `slope`, `explanation` (and `rul_low/high` on rising readings).
- [ ] Dashboard shows the vibration + temp trend, WARN/ALARM lines, the **RUL countdown**, and the "why" panel.
- [ ] **Healthy** run → dashboard stays OK, **no alarm e-mail** (discrimination).
- [ ] **Degrading** run → RUL counts down *before* the alarm; both alarms go INSUFFICIENT_DATA → ALARM in the critical band; **one** ALARM e-mail each for temp and vibration.
- [ ] Recovery tail returns alarms to OK with one recovery e-mail.
- [ ] `sam delete` removes everything; `aws freetier get-free-tier-usage` shows negligible spend.

---

## 18. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Simulator succeeds, nothing downstream | Region mismatch (publish ≠ rule region) | Make `REGION` in `simulate.py` equal the stack region |
| `AccessDenied` on publish | Publisher IAM lacks `iot:Publish` | Attach the topic-scoped publisher policy (§8.5) |
| Lambda runs but no metrics | Role missing `PutMetricData` | SAM grants it; if manual, add the namespace-scoped statement |
| Dashboard empty / CORS error | `FUNCTION_URL` unset or CORS not configured | Paste the `ReadApiUrl` output; SAM sets CORS |
| No RUL ever shows | Fewer than `MIN_POINTS`, or vibration flat | Send more readings; RUL only appears on a rising trend |
| No e-mail ever | SNS subscription not confirmed | Click the confirmation link SNS e-mailed you |
| Alarm stuck INSUFFICIENT_DATA | No datapoints yet or wrong dimension | Confirm `MachineId=CNC-Line3` matches the simulator |
| CLI error at the podium | `aws billing list-free-tier` doesn't exist | Use `aws freetier get-free-tier-usage` |

---

## Appendix A — genuine MQTT + X.509 (stronger technical answer)

For a real MQTT session instead of HTTPS/SigV4, use the AWS IoT Device SDK (`awsiotsdk`) with a device certificate governed by an **AWS IoT policy** (not IAM):
```json
{ "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "iot:Connect",
      "Resource": "arn:aws:iot:REGION:ACCOUNT_ID:client/CNC-Line3" },
    { "Effect": "Allow", "Action": "iot:Publish",
      "Resource": "arn:aws:iot:REGION:ACCOUNT_ID:topic/factory/cnc/line3" } ] }
```
Create a Thing, generate + attach a certificate, attach this policy to the cert, download the cert/key + Amazon root CA, and connect with `awsiotsdk`'s MQTT5 client to your account's IoT **ATS data endpoint**. Keep it as the "how would you do it for real" answer.

---

## 19. Presentation + GitHub-ready

**README:** the "proves vs doesn't" table (§1), the architecture diagram (§5), the landscape note (§4), and the honest cost note (§7). Screenshots that sell it: the **RUL countdown mid-climb** (the differentiator), the **healthy run with no alert** (discrimination), the "why" panel, and the single alarm e-mail. Lead with the outcome — *"sees the failure coming and explains why, then escalates once"* — not the service list.

**The honesty is the differentiator.** Discrimination, the RUL-as-a-range (not a fake gauge), the deterministic explanation, no-spam alerting, and the explicit "where managed ML plugs in" all signal engineering judgment — and separate this from a toy that just draws a line and beeps.

---

*Supersedes B1 and B2 (monitoring) and I2 (explainable early warning). Estimated build: ~4 hrs (SAM path is minutes to deploy; the time is wiring the dashboard and testing both profiles). Demo: 7 min. Cost: near-$0 (always-free services + a few cents of credits on a new account) — one of the genuinely free projects in the set. Tear down with one command.*