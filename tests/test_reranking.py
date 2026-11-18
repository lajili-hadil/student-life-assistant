"""Tests du reranking (membre 2), sans téléchargement de modèle."""

import pytest

from src.common.interfaces import Reranker
from src.common.schemas import Chunk, Passage
from src.reranking.cross_encoder import CrossEncoderReranker, LexicalTestReranker
from src.reranking.evaluation import (
    auc,
    best_threshold,
    page_rank,
    ranking_metrics,
    score_separation,
    threshold_sweep,
)


class FakeReranker(CrossEncoderReranker):
    """Score imposé par le texte du passage : aucun modèle chargé."""

    def __init__(self, scores: dict[str, float], threshold: float = 0.5):
        super().__init__(model="fake", threshold=threshold)
        self.scores = scores

    def _score_pairs(self, query, texts):
        return [self.scores[t] for t in texts]


def passage(text: str, doc: str = "DOC002", page: int = 1, score: float = 0.5, c: int = 1) -> Passage:
    chunk = Chunk(chunk_id=f"{doc}:p{page}:c{c:02d}", doc_id=doc, page=page, language="fr", text=text)
    return Passage(chunk=chunk, score=score, stage="dense")


SCORES = {"a": 0.2, "b": 0.9, "c": 0.6, "d": 0.1}
DENSE = [passage(t, page=i + 1, score=0.8 - 0.1 * i) for i, t in enumerate("abcd")]


def test_implements_reranker_protocol():
    r: Reranker = FakeReranker(SCORES)
    assert hasattr(r, "rerank") and hasattr(r, "should_refuse")


def test_rerank_sorts_by_cross_encoder_score_descending():
    out = FakeReranker(SCORES).rerank("q", DENSE, k=4)
    assert [p.chunk.text for p in out] == ["b", "c", "a", "d"]
    assert [p.score for p in out] == sorted((p.score for p in out), reverse=True)
    assert out[0].score == 0.9  # score du cross-encoder, pas le score dense


def test_rerank_truncates_to_k_and_sets_stage():
    out = FakeReranker(SCORES).rerank("q", DENSE, k=2)
    assert len(out) == 2
    assert all(p.stage == "rerank" for p in out)
    assert FakeReranker(SCORES).rerank("q", [], k=5) == []


def test_rerank_timed_returns_latency():
    out, ms = FakeReranker(SCORES).rerank_timed("q", DENSE, k=3)
    assert len(out) == 3 and ms >= 0


@pytest.mark.parametrize("top, expected", [(0.9, False), (0.5, False), (0.49, True)])
def test_should_refuse_against_threshold(top, expected):
    r = FakeReranker({}, threshold=0.5)
    ps = [Passage(chunk=DENSE[0].chunk, score=top, stage="rerank"),
          Passage(chunk=DENSE[1].chunk, score=0.1, stage="rerank")]
    assert r.should_refuse(ps) is expected


def test_should_refuse_empty_list():
    assert FakeReranker({}).should_refuse([]) is True


def test_lexical_test_reranker_runs_without_model():
    out = LexicalTestReranker().rerank("remettre un rapport", [passage("rien"), passage("remettre un rapport")], k=1)
    assert out[0].chunk.text == "remettre un rapport" and out[0].score == 1.0


def test_page_rank_is_page_level():
    ps = [passage("x", page=1), passage("y", page=3, c=2), passage("z", page=3, c=1)]
    assert page_rank(ps, ("DOC002", 3)) == 2  # n'importe quel chunk de la page compte
    assert page_rank(ps, ("DOC002", 2)) is None
    assert page_rank(ps, ("DOC003", 1)) is None  # même page, autre document


def test_ranking_metrics_before_and_after():
    records = [
        {"qid": "1", "language": "fr", "answerable": True, "gold": ("DOC002", 2),
         "dense": DENSE, "rerank": FakeReranker(SCORES).rerank("q", DENSE, k=4)},
        {"qid": "2", "language": "ar", "answerable": False, "gold": None, "dense": DENSE, "rerank": DENSE},
    ]
    before, after = ranking_metrics(records, "dense"), ranking_metrics(records, "rerank")
    assert before["all"] == {"hit@1": 0.0, "hit@3": 1.0, "mrr": 0.5, "n": 1}
    assert after["all"]["hit@1"] == 1.0 and after["fr"]["mrr"] == 1.0
    assert "ar" not in before  # les questions sans réponse ne comptent pas dans le classement


def test_auc_and_overlap():
    assert auc([0.9, 0.8, 0.2, 0.1], [True, True, False, False]) == 1.0
    assert auc([0.5, 0.5], [True, False]) == 0.5
    sep = score_separation([0.9, 0.4, 0.5, 0.1], [True, True, False, False])
    assert sep["overlap"] is True and sep["n_in_overlap_zone"] == 2 and sep["auc"] == 0.75
    assert score_separation([0.9, 0.8, 0.2], [True, True, False])["overlap"] is False


def test_threshold_sweep_finds_clean_separation():
    scores, ans = [0.9, 0.8, 0.2, 0.1], [True, True, False, False]
    sweep = threshold_sweep(scores, ans)
    best = best_threshold(sweep)
    assert best["f1"] == 1.0 and 0.2 < best["threshold"] < 0.8
    assert sweep[0]["n_refused"] == 0 and sweep[-1]["n_refused"] == 4


def test_dense_from_contract_reads_member1_output(tmp_path):
    import json

    from scripts.run_dev_reranking import dense_from_contract

    run_dir = tmp_path / "hybrid-bge-m3__cs120_ov30"
    run_dir.mkdir()
    rec = {"question_id": "DEV001", "latency_ms": 3.0, "results": [
        {"chunk_id": "DOC002:p3:c01", "source_id": "DOC002", "page": 3, "language": "fr",
         "file": None, "source_url": None, "text": "stages de perfectionnement", "score": 0.61}]}
    (run_dir / "resultats_dev.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    (run_dir / "config.json").write_text(json.dumps(
        {"model": "hybride RRF : BAAI/bge-m3", "chunk_size": 120, "overlap": 30}), encoding="utf-8")

    dense, lat, info = dense_from_contract(run_dir / "resultats_dev.jsonl", [{"id": "DEV001"}])
    p = dense["DEV001"][0]
    assert (p.chunk.doc_id, p.chunk.page, p.score, p.stage) == ("DOC002", 3, 0.61, "hybrid")
    assert lat == [3.0] and info["chunk_size"] == 120 and info["contract_depth"] == 1
    with pytest.raises(SystemExit):
        dense_from_contract(run_dir / "resultats_dev.jsonl", [{"id": "DEV002"}])
