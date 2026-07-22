#!/usr/bin/env python3
"""Render the topic-scoped publisher IAM policy with account and region values."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--account-id", required=True)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--output", default="publisher-policy.resolved.json")
    args = parser.parse_args()
    policy = {
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "PublishSingleTopicOnly",
            "Effect": "Allow",
            "Action": "iot:Publish",
            "Resource": f"arn:aws:iot:{args.region}:{args.account_id}:topic/factory/cnc/line3",
        }],
    }
    Path(args.output).write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
