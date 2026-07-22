#!/usr/bin/env python3
"""Basic HTTP smoke test for the deployed read API."""
import argparse
import json
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    args = parser.parse_args()
    with urlopen(args.url, timeout=10) as response:
        body = json.load(response)
    required = {"machine", "warn", "alarm", "readings", "latest"}
    missing = required - body.keys()
    if missing:
        raise SystemExit(f"missing keys: {sorted(missing)}")
    print(f"OK: machine={body['machine']} readings={len(body['readings'])} latest={body['latest'].get('state', 'empty')}")


if __name__ == "__main__":
    main()
