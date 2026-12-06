#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Vendor the two MIT wire headers from a Git commit in sco-core."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

CORE_URL = "https://github.com/scuba-sc/sco-core.git"
VENDOR = Path(__file__).resolve().parents[1] / "third_party" / "sco-sdk"
PIN = VENDOR / "SCO_SDK_PIN"
HEADERS = ("sc_ipc.h", "sc_titanlink.h")
SPDX_LINE = re.compile(
    rb"(?m)^[ \t]*(?://|/\*|\*)[ \t]*SPDX-License-Identifier:[ \t]*([^\r\n]*)"
)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def committed_headers(repo, rev):
    commit = git(repo, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
    headers = {name: git(repo, "show", f"{commit}:include/{name}") for name in HEADERS}
    for name, data in headers.items():
        expressions = [line.strip().removesuffix(b"*/").rstrip() for line in SPDX_LINE.findall(data)]
        if expressions != [b"MIT"]:
            raise ValueError(f"include/{name} at {commit} must declare exactly MIT")
    return commit, headers


def read_pin():
    lines = [line.strip() for line in PIN.read_text(encoding="ascii").splitlines()]
    pins = [line for line in lines if line and not line.startswith("#")]
    if len(pins) != 1 or not re.fullmatch(r"[0-9a-f]{40}", pins[0]):
        raise ValueError("SCO_SDK_PIN must contain exactly one full sco-core commit SHA")
    return pins[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rev", help="Core commit or branch (remote main or local HEAD by default)")
    parser.add_argument("--core-dir", type=Path, default=os.environ.get("SCO_CORE_DIR"),
                        help="existing Core checkout (defaults to SCO_CORE_DIR if set)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report changes without writing")
    mode.add_argument("--check", action="store_true", help="compare the vendored bytes at the pin")
    args = parser.parse_args()
    if args.check and args.rev is not None:
        parser.error("--check reads the revision from SCO_SDK_PIN")

    try:
        rev = read_pin() if args.check else args.rev
        if args.core_dir is not None:
            commit, headers = committed_headers(args.core_dir, rev or "HEAD")
        else:
            with tempfile.TemporaryDirectory(prefix="titanlink-core-") as repo:
                git(repo, "init", "--quiet")
                git(repo, "fetch", "--quiet", "--depth=1", "--", CORE_URL, rev or "refs/heads/main")
                commit, headers = committed_headers(repo, "FETCH_HEAD")

        if args.check:
            if commit != rev:
                raise ValueError(f"expected sco-core commit {rev}, got {commit}")
            differences = []
            for name, data in headers.items():
                path = VENDOR / name
                if not path.is_file() or path.read_bytes() != data:
                    differences.append(name)
            if differences:
                raise ValueError(f"vendored headers differ from sco-core {commit}: {', '.join(differences)}")
            print(f"Both MIT wire headers match sco-core {commit}")
            return 0

        files = {VENDOR / name: data for name, data in headers.items()}
        files[PIN] = ("# sco-core source commit for the two vendored MIT wire headers.\n" + commit + "\n").encode("ascii")
        print(f"sco-core source commit: {commit}")
        for path, data in files.items():
            if path.is_file() and path.read_bytes() == data:
                print(f"unchanged: {path.name}")
            elif args.dry_run:
                print(f"would update: {path.name}")
            else:
                path.write_bytes(data)
                print(f"updated: {path.name}")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
