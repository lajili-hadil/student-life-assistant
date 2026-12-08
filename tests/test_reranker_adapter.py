from src.common.schemas import Chunk, Passage
from src.reranking.adapter import CrossEncoderReranker


class FakeModel:
    def predict(self, pairs):
        return [0.9 if "PFE" in texte else 0.01 for _, texte in pairs]


def _passage(i, texte):
    chunk = Chunk(chunk_id=str(i), doc_id="DOC", page=1, language="fr", text=texte)
    return Passage(chunk=chunk, score=0.5, stage="dense")


def test_rerank_trie_et_garde_k():
    r = CrossEncoderReranker(model=FakeModel(), threshold=0.062)
    out = r.rerank("q", [_passage(1, "stage"), _passage(2, "PFE")], k=1)
    assert [p.chunk.chunk_id for p in out] == ["2"]
    assert out[0].stage == "rerank"
    assert out[0].dense_score == 0.5
    assert not r.should_refuse(out)


def test_refus_si_score_bas():
    r = CrossEncoderReranker(model=FakeModel(), threshold=0.062)
    assert r.should_refuse(r.rerank("q", [_passage(1, "stage")]))
    assert r.should_refuse([])
