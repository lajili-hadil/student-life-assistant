from sentence_transformers import CrossEncoder


class Reranker:
    def __init__(self, model_name="BAAI/bge-reranker-v2-m3"):
        self.model = CrossEncoder(model_name, max_length=256)

    def rerank(self, question, passages):
        pairs = []
        for p in passages:
            titre = p.get("titre") or p.get("title") or ""
            pairs.append((question, f"{titre}\n{p['text']}"))
        scores = self.model.predict(pairs)
        for p, s in zip(passages, scores):
            p["score_rerank"] = float(s)
        return sorted(passages, key=lambda p: p["score_rerank"], reverse=True)
