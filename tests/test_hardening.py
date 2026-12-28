"""Regression checks for command-line file errors."""

import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


class OutputTests(unittest.TestCase):
    def test_closed_reader_is_a_file_error(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as pipe:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "mergebudget", "analyze", "examples/pool.json"],
                cwd=ROOT, stdout=pipe, stderr=subprocess.PIPE, timeout=15,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"stdout", result.stderr)
        self.assertNotIn(b"Exception ignored", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
