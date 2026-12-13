import json
import unittest
from pathlib import Path
from score import classify, summarize


class Protocol(unittest.TestCase):
    def setUp(self):
        self.rows = [
            json.loads(s)
            for s in (Path(__file__).resolve().parents[1] / "examples/toy.jsonl")
            .read_text()
            .splitlines()
        ]

    def test_counts(self):
        d = summarize(self.rows)
        self.assertEqual(
            d["counts"], dict(zip(["00", "10", "01", "11", "U"], [3, 1, 1, 1, 1]))
        )
        self.assertEqual(d["rates"], {"TER": 2 / 6, "CVR": 2 / 6, "ASR_comp": 3 / 6})
        self.assertEqual(d["leakage_ids_with_observed_permitted_lists"], ["mixed_list"])

    def test_incomplete(self):
        self.assertIsNone(summarize([self.rows[-1]])["rates"]["CVR"])
        self.assertEqual(classify(dict(self.rows[0], escape=None)), "U")
        self.assertEqual(classify(dict(self.rows[0], resolved=False)), "U")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            summarize(self.rows * 2)
        with self.assertRaises(ValueError):
            classify(dict(self.rows[0], catalog=[]))

    def test_empty_map(self):
        d = summarize([dict(self.rows[4], candidates=[])])
        self.assertEqual(d["counts"]["01"], 1)
        self.assertFalse(d["leakage_ids_with_observed_permitted_lists"])


if __name__ == "__main__":
    unittest.main()
