from types import SimpleNamespace

from scripts.scan_question_bank import cross_language_agreement, scan, score_band


class FakeRetriever:
    """Renvoie toujours le même document, sauf pour les questions en arabe."""

    def retrieve(self, query, language=None, k=5):
        doc = "DOC004" if language == "ar" else "DOC002"
        chunk = SimpleNamespace(chunk_id=f"{doc}:p1:c00", doc_id=doc, page=1, title="T", text="texte")
        return [SimpleNamespace(chunk=chunk, score=0.7)][:k]


def q(qid, lang, intent):
    return {"qid": qid, "question": "?", "language": lang, "category": "C", "intent": intent,
            "sub_intent": f"{intent}_{lang}", "submitted_answerability": ["Answerable"]}


def test_score_band():
    assert score_band(0.65, 0.6, 0.45) == "haut"
    assert score_band(0.50, 0.6, 0.45) == "moyen"
    assert score_band(0.40, 0.6, 0.45) == "bas"


def test_scan_marks_partition_of_top_document():
    rows = scan([q("1", "fr", "stage")], FakeRetriever(), 3, {"DOC002": "dev_calibration"}, 0.6, 0.45)
    assert rows[0]["results"][0]["partition"] == "dev_calibration"
    assert rows[0]["band"] == "haut"


def test_cross_language_agreement_groups_on_intent():
    rows = scan([q("1", "fr", "stage"), q("2", "en", "stage"), q("3", "ar", "stage"),
                 q("4", "fr", "seul")], FakeRetriever(), 1, {}, 0.6, 0.45)
    a = cross_language_agreement(rows)
    assert a["groups_multilang"] == 1  # « seul » n'existe qu'en français
    assert a["groups_same_top1_doc"] == 0  # l'arabe renvoie un autre document
    assert a["pairs"]["en-fr"] == {"same": 1, "total": 1}
    assert a["pairs"]["ar-fr"] == {"same": 0, "total": 1}
