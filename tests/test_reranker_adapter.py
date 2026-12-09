import pytest

from src.common.schemas import Chunk, Passage
from src.reranking.adapter import CrossEncoderReranker, detect_lang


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


def _reranker(vu):
    def trad(texte, lg):
        vu.append((texte, lg))
        return "PFE"

    return CrossEncoderReranker(model=FakeModel(), translate=True, translator=trad,
                                thresholds={"fr": 0.5, "en": 0.005}, translate_langs=("en",))


@pytest.mark.parametrize("question", ["Library opening hours?", "Registration deadline?", "Any robotics club?"])
def test_langue_envoyee_par_l_api_traduit_et_applique_le_seuil_en(question):
    assert detect_lang(question) == "fr"  # sans mot-outil anglais, la détection se trompe
    vu = []
    r = _reranker(vu)
    assert r.should_refuse(r.rerank(question, [_passage(1, "stage")])) and vu == []  # secours : seuil FR
    r.set_language("en")
    out = r.rerank(question, [_passage(1, "stage")])
    assert vu == [(question, "en")]  # traduite
    assert not r.should_refuse(out)  # score 0.01 : au-dessus du seuil EN (0.005), sous le seuil FR (0.5)


def test_langue_fr_envoyee_par_l_api_ni_traduction_ni_seuil_en():
    question = "Mon internship ?"
    assert detect_lang(question) == "en"  # mot anglais dans une question française
    vu = []
    r = _reranker(vu)
    r.set_language("fr")
    assert r.should_refuse(r.rerank(question, [_passage(1, "stage")]))  # seuil FR
    assert vu == []
    r.set_language(None)  # retour à la détection sur le texte
    r.rerank(question, [_passage(1, "stage")])
    assert vu == [(question, "en")]


class QueryModel:
    """Score élevé seulement si la question (traduite) contient « projet de fin d'études »."""

    def __init__(self):
        self.queries = []

    def predict(self, pairs):
        self.queries += [q for q, _ in pairs]
        return [0.9 if "projet de fin d'études" in q else 0.001 for q, _ in pairs]


def test_traduction_llm_pour_les_langues_choisies_seulement():
    llm, opus = [], []
    model = QueryModel()
    r = CrossEncoderReranker(model=model, translate=True, translate_langs=("en", "ar"),
                             translator=lambda t, lg: opus.append(lg) or "internship",
                             llm_translator=lambda t: llm.append(t) or "Quand déposer le projet de fin d'études ?",
                             llm_langs=("ar",), thresholds={"ar": 0.2933, "en": 0.0663})
    r.set_language("ar")
    out = r.rerank("متى أودع مشروع ختم الدراسة؟", [_passage(1, "PFE")])
    assert llm == ["متى أودع مشروع ختم الدراسة؟"] and opus == []
    assert not r.should_refuse(out)  # 0.9 ≥ seuil AR
    r.set_language("en")
    r.rerank("When?", [_passage(1, "PFE")])
    assert opus == ["en"]  # l'anglais reste traduit par opus-mt


def test_sans_traducteur_llm_les_langues_llm_sont_ignorees():
    r = CrossEncoderReranker(model=QueryModel(), llm_translator=None, llm_langs=("ar",))
    assert r.llm_langs == ()
