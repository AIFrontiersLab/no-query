import hashlib
from pathlib import Path
import tempfile
import unittest

from evidence import Index


class IndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.book = self.folder / "service.md"
        self.book.write_bytes(b"# Mail\r\n## Retry\r\nCheck queue.\r\n## Lag\r\nCheck age.\r\n")

    def test_snapshot_survives_edit(self):
        raw = self.book.read_bytes()
        index = Index(self.folder)
        self.book.write_text("# Mail\n## Age\nUpdated.\n")
        hit, = index.search("lag", 1)["hits"]
        self.assertEqual(hit["digest"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(hit["line"], 5)
        self.assertEqual(hit["quote"], "Check age.")
        self.assertEqual(Index(self.folder).search("lag", 1)["total"], 0)

    def test_distinct_terms_and_line_order(self):
        index = Index(self.folder)
        result = index.search(" MAIL, mail check age", 2)
        self.assertEqual([(h["score"], h["line"]) for h in result["hits"]], [(3, 5), (2, 3)])
        self.assertEqual(index.search("mail", 1)["hits"][0]["line"], 3)

    def test_bad_sections(self):
        for body in ["", "# Title", "# Title\n## Missing", "# Title\nText\nMore",
                     "# Title\n## One\n## Two"]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.book.write_text(body)
                Index(self.folder)
