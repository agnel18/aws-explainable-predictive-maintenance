"""Publish healthy or degrading CNC telemetry to AWS IoT Core over HTTPS/SigV4."""
import argparse
import json
import os
import random
import time

DEFAULT_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
DEFAULT_TOPIC = "factory/cnc/line3"
DEFAULT_MACHINE = "CNC-Line3"

BASE_VIBE = 1.8
BASE_TEMP = 60.0
NOISE_V = 0.15
NOISE_T = 1.5
WARN_V = 4.5
ALARM_V = 7.1


def fault(index, count, profile):
    """P-F curve: baseline, accelerating degradation, then recovery."""
    knee = int(count * 0.4)
    peak = int(count * 0.8)
    if profile == "healthy" or index < knee:
        return 0.0
    if index <= peak:
        return 0.12 * (index - knee) ** 1.4
    peak_value = 0.12 * (peak - knee) ** 1.4
    span = max(1, count - 1 - peak)
    return max(0.0, peak_value * (1 - (index - peak) / span))


def series(profile, count, seed):
    random.seed(seed)
    for index in range(count):
        fault_value = fault(index, count, profile)
        vibration = max(0.0, BASE_VIBE + fault_value + random.gauss(0, NOISE_V))
        temperature = BASE_TEMP + 4.0 * fault_value + random.gauss(0, NOISE_T)
        yield round(vibration, 2), round(temperature, 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["healthy", "degrading"], default="degrading")
    parser.add_argument("--n", type=int, default=45)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--interval", type=float, default=3.0, help="seconds between readings")
    parser.add_argument("--region", default=DEFAULT_REGION)
    parser.add_argument("--topic", default=DEFAULT_TOPIC)
    parser.add_argument("--machine", default=DEFAULT_MACHINE)
    parser.add_argument("--profile-name", help="optional AWS CLI/boto3 profile")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.n < 4:
        parser.error("--n must be at least 4")
    if args.interval < 0:
        parser.error("--interval cannot be negative")

    client = None
    if not args.dry_run:
        import boto3

        session = boto3.Session(profile_name=args.profile_name) if args.profile_name else boto3.Session()
        client = session.client("iot-data", region_name=args.region)

    for vibration, temperature in series(args.profile, args.n, args.seed):
        payload = {
            "machine": args.machine,
            "temp": temperature,
            "vibe": vibration,
            "timestamp": int(time.time()),
        }
        state = "ALARM" if vibration >= ALARM_V else "WARN" if vibration >= WARN_V else "OK"
        if args.dry_run:
            print(f"{vibration:>5} mm/s  {temperature:>5} C  [{state}]")
        else:
            client.publish(
                topic=args.topic,
                qos=1,
                payload=json.dumps(payload).encode("utf-8"),
            )
            print("sent", payload, state)
            time.sleep(args.interval)
    print(f"done: {args.n} readings ({args.profile}) in {args.region}")


if __name__ == "__main__":
    main()
