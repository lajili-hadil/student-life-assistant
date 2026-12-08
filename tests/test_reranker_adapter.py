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


def test_detection_langue():
    from src.reranking.adapter import detect_lang

    assert detect_lang("Quand dois-je rendre la fiche ?") == "fr"
    assert detect_lang("When must I return the internship form?") == "en"
    assert detect_lang("متى يجب تسليم الوثيقة؟") == "ar"


def test_traduction_avant_rerank():
    vu = []

    def trad(texte, lg):
        vu.append(lg)
        return "PFE"

    r = CrossEncoderReranker(model=FakeModel(), translate=True, translator=trad)
    out = r.rerank("What about the internship?", [_passage(1, "PFE")])
    assert vu == ["en"]
    assert not r.should_refuse(out)


def test_seuil_par_langue():
    r = CrossEncoderReranker(model=FakeModel(), thresholds={"fr": 0.5, "en": 0.005})
    out = r.rerank("What is the deadline?", [_passage(1, "stage")])
    assert not r.should_refuse(out)
    out = r.rerank("Quel est le délai ?", [_passage(1, "stage")])
    assert r.should_refuse(out)
