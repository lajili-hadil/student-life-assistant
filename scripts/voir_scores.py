import json
with open("docs/results/reranking/bge-reranker-v2-m3__cs300/resultats_rerank.jsonl", encoding="utf-8") as f:
    for l in f:
        d = json.loads(l)
        print(d["question_id"], "avec_reponse" if d["answerable"] else "SANS_reponse", round(d["top_score_rerank"], 3))
