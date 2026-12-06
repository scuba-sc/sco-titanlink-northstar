#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
exec python "$(dirname "$0")/update_sdk_headers.py" --check
