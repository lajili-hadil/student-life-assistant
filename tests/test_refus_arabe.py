from scripts.refus_arabe import apply, arabic, best_threshold


def pt(answerable, score):
    return {"answerable": answerable, "score": score}


def test_arabic_keeps_only_arabic_questions_with_their_label():
    rows = [{"qid": "A", "language": "ar", "question": "س", "answerable": True},
            {"id": "B", "language": "fr", "question": "q", "answerable": False}]
    assert arabic(rows) == [{"qid": "A", "question": "س", "answerable": True}]


def test_best_threshold_follows_m2_rule_and_apply_counts():
    points = [pt(True, 0.5), pt(True, 0.3), pt(False, 0.01), pt(False, 0.2), pt(False, 0.4)]
    best = best_threshold(points)
    # 0.3 et 0.4 : rappel 2/3 < 0.8 ; 0.5 : refuse 4 dont 3 sans réponse (précision 0.75, rappel 1)
    assert best == {"seuil": 0.5, "precision": 0.75, "rappel": 1.0}
    assert apply(points, best["seuil"]) == {"repondables_repondues": "1/2", "sans_reponse_refusees": "3/3"}
