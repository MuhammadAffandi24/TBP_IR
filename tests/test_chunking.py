"""Test ablation A1: teks induk untuk chunking hierarchical."""

import json
import tempfile
import unittest
from pathlib import Path

from pipeline.b3.chunking import ParentText


class ListRetriever:
    pool = 5

    def __init__(self, found):
        self.found = found
        self.asked = None

    def search(self, query, as_of, k):
        self.asked = k
        return self.found[:k]

    def describe(self):
        return {"backend": "list"}


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


class ParentTextTest(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.children, self.parents = folder / "c.jsonl", folder / "p.jsonl"
        write(self.children, [{"passage_id": "A#h0c0", "parent_id": "A#h0p0"},
                              {"passage_id": "A#h0c1", "parent_id": "A#h0p0"},
                              {"passage_id": "A#h1c0", "parent_id": "A#h1p0"}])
        write(self.parents, [{"passage_id": "A#h0p0", "text": "induk nol"},
                             {"passage_id": "A#h1p0", "text": "induk satu"}])

    def test_children_become_unique_parents_and_other_sources_pass(self):
        found = [{"passage_id": "A#h0c0", "text": "anak"}, {"passage_id": "A#h0c1", "text": "anak 2"},
                 {"passage_id": "A#infobox", "text": "infobox"}, {"passage_id": "A#h1c0", "text": "anak 3"}]
        inner = ListRetriever(found)
        result = ParentText(inner, self.children, self.parents).search("q", "2025-01-01", 3)
        self.assertEqual(inner.asked, 5)
        self.assertEqual([p["passage_id"] for p in result], ["A#h0c0", "A#infobox", "A#h1c0"])
        self.assertEqual([p["text"] for p in result], ["induk nol", "infobox", "induk satu"])
        self.assertEqual(result[0]["parent_id"], "A#h0p0")


if __name__ == "__main__":
    unittest.main()
