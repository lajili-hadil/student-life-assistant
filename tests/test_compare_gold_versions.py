from scripts.compare_gold_versions import alternative_metrics, score


def q(qid, gold, answerable=True):
    return {"qid": qid, "question": "?", "language": "fr", "answerable": answerable,
            "gold_pages": [{"doc_id": d, "page": p} for d, p in gold],
            "reference_answer": "r" if answerable else None, "corpus_id": "C",
            "human_review_status": "pending"}


PREDS = [
    {"qid": "Q1", "corpus_id": "C", "results": [{"doc_id": "A", "page": 2}, {"doc_id": "A", "page": 3}]},
    {"qid": "Q2", "corpus_id": "C", "results": []},
]


def test_alternative_page_counts_as_hit_at_rank_1():
    m = alternative_metrics([q("Q1", [("A", 3), ("A", 2)])], PREDS[:1])
    assert m["hit@1"] == 1.0 and m["mrr@10"] == 1.0


def test_m4_recall_keeps_all_pages_needed_definition():
    r = score([q("Q1", [("A", 3), ("A", 2)]), q("Q2", [], answerable=False)], PREDS)
    assert r["n_questions"] == 2 and r["n_answerable"] == 1 and r["n_with_alternative_pages"] == 1
    assert r["hit@1"] == 1.0
    assert r["recall@1_m4"] == 0.5  # deux pages gold, une seule au rang 1
