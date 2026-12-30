import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chunks import split  # noqa: E402
from search import Index, load, words  # noqa: E402

DOC = "# Title\n\nintro text\n\n## Setup\n\n```bash\n# not a heading\nmake data\n```\n\n## Rules\n\n" + "word " * 100 + "\n\n" + "more " * 100


class TestChunks(unittest.TestCase):
    def test_split(self):
        out = split("a.md", DOC)
        self.assertEqual([c["id"] for c in out], ["a.md#Title", "a.md#Setup", "a.md#Rules", "a.md#Rules (2)"])
        self.assertIn("# not a heading", out[1]["text"])


class TestSearch(unittest.TestCase):
    def setUp(self):
        texts = ["office sales in soho", "hotel floors and rooms", "download needs a token"]
        self.ix = Index([{"id": str(i), "title": "", "heading": "", "text": t} for i, t in enumerate(texts)], dims=3)

    def test_words(self):
        self.assertEqual(words("The sales, 1,000 properties"), ["sal", "1000", "property"])
        self.assertEqual(words("sale"), words("sales"))

    def test_finds_the_passage(self):
        for method in ("bm25", "latent", "fused"):
            r = self.ix.search("which token do I need to download", method=method)
            self.assertEqual(r["passages"][0]["id"], "2", method)

    def test_abstains(self):
        for q in ("subway noise", "", "???"):
            self.assertEqual(self.ix.search(q)["found"], False, q)

    def test_real_docs(self):
        r = load().search("Why are sales under $100 per square foot thrown out?")
        self.assertTrue(any("Sales validation" in p["id"] for p in r["passages"]))


if __name__ == "__main__":
    unittest.main()
