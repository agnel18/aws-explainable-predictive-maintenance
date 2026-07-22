#!/usr/bin/env python3
"""Write the deployed CloudFormation ReadApiUrl into docs/config.js."""
import argparse
import json
from pathlib import Path

import boto3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stack", default="epm")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--profile")
    parser.add_argument("--poll-ms", type=int, default=15000)
    args = parser.parse_args()

    session = boto3.Session(profile_name=args.profile) if args.profile else boto3.Session()
    client = session.client("cloudformation", region_name=args.region)
    stacks = client.describe_stacks(StackName=args.stack)["Stacks"]
    outputs = {item["OutputKey"]: item["OutputValue"] for item in stacks[0].get("Outputs", [])}
    url = outputs.get("ReadApiUrl")
    if not url:
        raise SystemExit("ReadApiUrl was not found in the stack outputs")

    config_path = Path(__file__).resolve().parents[1] / "docs" / "config.js"
    config_path.write_text(
        "window.EPM_CONFIG = " + json.dumps({"functionUrl": url, "pollMs": args.poll_ms}, indent=2) + ";\n",
        encoding="utf-8",
    )
    print(f"updated {config_path} with {url}")


if __name__ == "__main__":
    main()
