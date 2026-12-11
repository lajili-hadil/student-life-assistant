"""Hand-computed checks for multi-page metrics and data leakage/reporting gates."""

import math
import unittest

from src.evaluation.m4_eval import evaluate, p95, retrieval_metrics


class EvaluationTests(unittest.TestCase):
    def q(self, answerable=True):
        return {
            "qid": "Q",
            "question": "Question",
            "language": "fr",
            "answerable": answerable,
            "gold_pages": [{"doc_id": "D", "page": 1}] if answerable else [],
            "reference_answer": "Answer" if answerable else None,
            "corpus_id": "snapshot",
            "human_review_status": "approved",
        }

    def p(self):
        return {"qid": "Q", "corpus_id": "snapshot", "results": []}

    def test_multipage_partial_recall(self):
        m = retrieval_metrics(
            [{"doc_id": "D", "page": 1}],
            [{"doc_id": "D", "page": 1}, {"doc_id": "D", "page": 2}],
        )
        self.assertEqual(m["recall@5"], 0.5)
        self.assertEqual(m["hit@1"], 1.0)

    def test_alternative_page_at_third_chunk_rank(self):
        m = retrieval_metrics(
            [{"doc_id": "X", "page": 1}] * 2 + [{"doc_id": "D", "page": 2}],
            [{"doc_id": "D", "page": 1}, {"doc_id": "D", "page": 2}],
        )
        self.assertEqual(m["hit@1"], 0.0)
        self.assertEqual(m["hit@3"], 1.0)
        self.assertEqual(m["recall@3"], 0.5)
        self.assertEqual(m["mrr@10"], 1 / 3)

    def test_empty_ranking_has_no_hits(self):
        m = retrieval_metrics([], [{"doc_id": "D", "page": 1}])
        self.assertEqual(m["hit@5"], 0.0)
        self.assertEqual(m["mrr@10"], 0.0)

    def test_duplicate_pages_do_not_inflate(self):
        m = retrieval_metrics(
            [{"doc_id": "D", "page": 1}] * 3,
            [{"doc_id": "D", "page": 1}, {"doc_id": "D", "page": 2}],
        )
        self.assertEqual(m["recall@5"], 0.5)
        self.assertAlmostEqual(m["ndcg@5"], 1 / (1 + 1 / math.log2(3)))

    def test_rank_remains_chunk_rank(self):
        m = retrieval_metrics(
            [
                {"doc_id": "X", "page": 1},
                {"doc_id": "X", "page": 1},
                {"doc_id": "D", "page": 1},
            ],
            [{"doc_id": "D", "page": 1}],
        )
        self.assertEqual(m["mrr@10"], 1 / 3)

    def test_missing_output_is_error(self):
        with self.assertRaises(ValueError):
            evaluate([self.q()], [])

    def test_duplicate_prediction_is_error(self):
        with self.assertRaises(ValueError):
            evaluate([self.q()], [self.p(), self.p()])

    def test_corpus_mismatch_is_error(self):
        p = self.p()
        p["corpus_id"] = "other"
        with self.assertRaises(ValueError):
            evaluate([self.q()], [p])

    def test_unreviewed_is_blocked(self):
        q = self.q()
        q["human_review_status"] = "pending"
        with self.assertRaises(ValueError):
            evaluate([q], [self.p()])

    def test_empty_results_not_assumed_refusal(self):
        r = evaluate([self.q(False)], [self.p()])
        self.assertIsNone(r["metrics"]["all"]["refusal"])

    def test_refusal_positive_class_is_unanswerable(self):
        p = self.p()
        p["refused"] = True
        r = evaluate([self.q(False)], [p])
        self.assertEqual(r["metrics"]["all"]["refusal"]["recall"], 1)

    def test_undefined_precision_is_null(self):
        p = self.p()
        p["refused"] = False
        r = evaluate([self.q(False)], [p])
        self.assertIsNone(r["metrics"]["all"]["refusal"]["precision"])
        self.assertEqual(r["metrics"]["all"]["refusal"]["recall"], 0)

    def test_p95_nearest_rank(self):
        self.assertEqual(p95(list(range(1, 21))), 19)

    def test_false_string_is_not_bool(self):
        p = self.p()
        p["refused"] = "false"
        with self.assertRaises(ValueError):
            evaluate([self.q()], [p])

    def test_negative_has_no_positive_gold(self):
        q = self.q(False)
        q["gold_pages"] = [{"doc_id": "D", "page": 1}]
        with self.assertRaises(ValueError):
            evaluate([q], [self.p()])

    def test_mrr_is_truncated_at_ten(self):
        m = retrieval_metrics(
            [{"doc_id": "X", "page": i} for i in range(1, 11)]
            + [{"doc_id": "D", "page": 1}],
            [{"doc_id": "D", "page": 1}],
        )
        self.assertEqual(m["mrr@10"], 0)

    def test_mixed_snapshots_are_rejected(self):
        a = self.q()
        b = self.q()
        b["qid"] = "R"
        b["corpus_id"] = "other"
        p = self.p()
        r = self.p()
        r["qid"] = "R"
        r["corpus_id"] = "other"
        with self.assertRaises(ValueError):
            evaluate([a, b], [p, r])


if __name__ == "__main__":
    unittest.main()
