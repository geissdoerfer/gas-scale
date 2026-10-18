#!/usr/bin/env python3
"""Verify a scanned QR payload against the recorded device secrets.

Usage:
    python verify_label.py "eagle00:AbCdEf1234567890"
    python verify_label.py "eagle00:AbCdEf1234567890" --secrets-out output/device_secrets.csv
"""

import argparse
import csv
import sys
from pathlib import Path


def load_secrets(path: Path) -> dict[str, str]:
    with path.open(newline="") as f:
        return {row["device_id"]: row["secret"] for row in csv.DictReader(f)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("payload", help='QR code payload, "<device_id>:<secret>"')
    parser.add_argument("--secrets-out", default="output/device_secrets.csv", help="CSV path for device_id,secret")
    args = parser.parse_args()

    if ":" not in args.payload:
        print(f"Malformed payload (expected '<device_id>:<secret>'): {args.payload!r}")
        sys.exit(2)
    device_id, secret = args.payload.split(":", 1)

    script_dir = Path(__file__).resolve().parent
    secrets_path = (script_dir / args.secrets_out).resolve()
    if not secrets_path.exists():
        print(f"Secrets file not found: {secrets_path}")
        sys.exit(2)
    secrets_by_id = load_secrets(secrets_path)

    if device_id not in secrets_by_id:
        print(f"UNKNOWN device: {device_id}")
        sys.exit(1)

    if secrets_by_id[device_id] == secret:
        print(f"OK: {device_id}")
        sys.exit(0)

    print(f"MISMATCH: {device_id} does not match recorded secret")
    sys.exit(1)


if __name__ == "__main__":
    main()
