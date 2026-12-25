#!/usr/bin/env python3
"""Entrypoint that mirrors PREDICTED.json into /output for the harness."""

import shutil
import sys
from pathlib import Path


def main():
    source = Path(__file__).resolve().parent / "PREDICTED.json"
    output_dir = Path("/output")
    destination = output_dir / "PREDICTED.json"

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print(f"ERROR: cannot create {output_dir}: {exc}", file=sys.stderr)
        return 0

    if not source.is_file():
        print(f"PREDICTED.json not found in {source.parent}; nothing to copy.")
        return 0

    try:
        shutil.copyfile(source, destination)
    except OSError as exc:
        print(f"ERROR: failed to copy PREDICTED.json: {exc}", file=sys.stderr)
        return 0

    print(f"Copied {source} -> {destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
