# SPDX-License-Identifier: MIT
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

UPDATER = Path(__file__).resolve().parents[1] / "tools" / "update_sdk_headers.py"
HEADERS = ("sc_ipc.h", "sc_titanlink.h")


class UpdateSdkHeadersTest(unittest.TestCase):
    def test_rejects_non_mit_license_expressions(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = Path(tmp)
            include = core / "include"
            include.mkdir()
            env = dict(os.environ, GIT_AUTHOR_NAME="fixture", GIT_COMMITTER_NAME="fixture",
                       GIT_AUTHOR_EMAIL="fixture@localhost", GIT_COMMITTER_EMAIL="fixture@localhost")

            def git(*args):
                subprocess.run(["git", "-C", tmp, *args], env=env, check=True, capture_output=True)

            git("init", "--quiet")
            for name in HEADERS:
                (include / name).write_bytes(b"/* SPDX-License-Identifier: MIT */\n")
            for name, expression in zip(HEADERS, ("MIT AND GPL-3.0-only", "MIT OR GPL-3.0-only")):
                with self.subTest(header=name, expression=expression):
                    header = include / name
                    header.write_bytes(f"/* SPDX-License-Identifier: {expression} */\n".encode("ascii"))
                    git("add", "include")
                    git("-c", "commit.gpgsign=false", "-c", "core.hooksPath=", "commit", "-qm", "fixture")
                    result = subprocess.run(
                        [sys.executable, str(UPDATER), "--core-dir", tmp, "--dry-run"],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn(f"include/{name}", result.stderr)
                    self.assertIn("must declare exactly MIT", result.stderr)
                    header.write_bytes(b"/* SPDX-License-Identifier: MIT */\n")
