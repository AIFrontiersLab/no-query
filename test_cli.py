import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from desk import ROOT


class DeskIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name)

    def invoke(self, *args, code=0):
        result = subprocess.run([sys.executable, "-B", ROOT / "desk.py", *args],
                                cwd=self.cwd, text=True, capture_output=True)
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            self.assertTrue(result.stderr)
            return result.stderr
        self.assertEqual(result.stderr, "")
        return result.stdout

    def test_shift_and_provenance(self):
        blocked, matched, empty = json.loads(self.invoke(ROOT / "tickets/shift.json", "--json"))
        self.assertNotIn("hits", blocked)
        self.assertEqual(matched["total"], 4)
        self.assertEqual(len(matched["hits"]), 3)
        hit = matched["hits"][0]
        self.assertEqual((hit["source"], hit["score"]), ("mail.md", 3))
        raw = (ROOT / "runbooks" / hit["source"]).read_bytes()
        self.assertEqual(hit["digest"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(hit["quote"], raw.decode().splitlines()[hit["line"] - 1])
        self.assertEqual(empty["hits"], [])
        self.assertEqual(empty["decision"], "allow")

    def test_blocked_batch_without_books(self):
        self.assertEqual(self.invoke(ROOT / "tickets/missing.json", "--books", "absent"),
                         "".join(f"#{i} block | request missing input\n" for i in range(1, 5)))

    def test_stable_cutoff(self):
        output = self.invoke(ROOT / "tickets/backlog.json", "--limit", "2")
        self.assertIn("showing 2 of 3", output)
        self.assertLess(output.index("alerts.md"), output.index("exports.md"))
        self.assertNotIn("mail.md", output)

    def test_collection_errors(self):
        batch = ROOT / "tickets/shift.json"
        self.invoke(batch, "--books", "absent", code=2)
        self.assertIn("no runbooks", self.invoke(batch, "--books", ".", code=2))
        (self.cwd / "broken.md").write_text("# Incomplete")
        self.assertIn("broken.md", self.invoke(batch, "--books", ".", code=2))
        self.invoke(batch, "--limit", "0", code=2)

    def test_invalid_batches_have_no_partial_output(self):
        for value in [b"{", b"{}", b"[]", b'[{"input":"mail"},2]', b"[NaN]", b"\xff"]:
            with self.subTest(value=value):
                (self.cwd / "request.json").write_bytes(value)
                self.invoke("request.json", code=2)
