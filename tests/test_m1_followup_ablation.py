from types import SimpleNamespace

from scripts.m1_followup_ablation import query_for, run


def case(qid, use_hist, question, ref, gold=("D", 2), answerable=True):
    return {"qid": qid, "language": "fr", "case_kind": "followup" if use_hist else "independent_control",
            "should_use_history": use_hist, "answerable": answerable, "question": question,
            "reference_standalone_query": ref, "corpus_id": "core",
            "history": [{"role": "user", "content": "Question sur le stage d'été ?"}],
            "gold_pages": [{"doc_id": gold[0], "page": gold[1]}] if answerable else [],
            "reference_answer": "r" if answerable else None, "human_review_status": "pending"}


class KeywordRetriever:
    """Renvoie D p2 en tête seulement si la requête contient « stage »."""

    def retrieve(self, query, language=None, k=20):
        order = [("D", 2), ("D", 1)] if "stage" in query else [("D", 1), ("D", 2)]
        return [SimpleNamespace(chunk=SimpleNamespace(chunk_id=f"{d}:p{p}:c00", doc_id=d, page=p), score=1.0 - i / 10)
                for i, (d, p) in enumerate(order)][:k]


def test_query_modes():
    q = case("Q1", True, "Et qui remplit ?", "Qui remplit la fiche de stage ?")
    assert query_for(q, "brute") == "Et qui remplit ?"
    assert "contexte" in query_for(q, "reformulee") and "stage" in query_for(q, "reformulee")
    assert query_for(q, "reference") == "Qui remplit la fiche de stage ?"


def test_run_reports_ranks_per_mode_and_keeps_refusals_out_of_metrics():
    qs = [case("Q1", True, "Et qui remplit ?", "Qui remplit la fiche de stage ?"),
          case("Q2", False, "Qui remplit la fiche ?", "Qui remplit la fiche ?"),
          case("Q3", True, "Et si je la perds ?", "Remplacement ?", answerable=False)]
    out = run(qs, KeywordRetriever(), "review")
    row = {r["qid"]: r for r in out["par_question"]}
    assert (row["Q1"]["rang_brute"], row["Q1"]["rang_reformulee"], row["Q1"]["rang_reference"]) == (2, 1, 1)
    assert row["Q3"]["rang_brute"] is None
    assert out["metriques"]["reformulee"]["suivis"]["all"]["n_avec_reponse"] == 1
    assert out["metriques"]["brute"]["controles_independants"]["all"]["hit@1"] == 0.0
