from scripts.select_review_batch import select


def row(qid, lang, label, band, intent, score, cat="C"):
    return {"qid": qid, "language": lang, "submitted_answerability": label, "band": band,
            "intent": intent, "top_score": str(score), "category": cat}


ROWS = [
    row("N1", "fr", "Not_Documented", "haut", "i1", 0.70),
    row("N2", "en", "Not_Documented", "moyen", "i2", 0.55),  # pas en tranche haute
    row("A1", "fr", "Answerable", "haut", "i3", 0.80),
    row("A2", "ar", "Answerable", "haut", "i4", 0.61),
    row("A3", "ar", "Answerable", "haut", "i4", 0.65),  # même intention que A2
    row("R1", "ar", "Requires_Administration", "haut", "i5", 0.90),
]


def test_not_documented_high_first_then_balanced_complement():
    batch = select(ROWS, size=3)
    assert [r["qid"] for r in batch] == ["N1", "A3", "A1"]  # l'arabe manque, puis le score
    assert batch[0]["motif_selection"].startswith("Not_Documented")


def test_one_question_per_intent_and_no_other_labels():
    qids = {r["qid"] for r in select(ROWS, size=10)}
    assert qids == {"N1", "A1", "A3"}
