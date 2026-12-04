import re
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

MODEL = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"

def phrases(texte):
    return [p.strip() for p in re.split(r"(?<=[.!?؟])\s+", texte) if p.strip()]

class VerificateurFidelite:
    def __init__(self, model_name=MODEL):
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).eval()
        labels = {v.lower(): k for k, v in self.model.config.id2label.items()}
        self.i_ent = labels["entailment"]
        self.i_con = labels["contradiction"]

    @torch.no_grad()
    def verifier(self, reponse, passages):
        details = []
        for ph in phrases(reponse):
            meilleur = {"entailment": 0.0, "contradiction": 0.0}
            for p in passages:
                x = self.tok(p, ph, truncation="only_first", max_length=512, return_tensors="pt")
                probs = self.model(**x).logits.softmax(-1)[0]
                if probs[self.i_ent] > meilleur["entailment"]:
                    meilleur = {"entailment": float(probs[self.i_ent]), "contradiction": float(probs[self.i_con])}
            details.append({"phrase": ph, **meilleur})
        confiance = min((d["entailment"] for d in details), default=0.0)
        return {"confiance": confiance, "phrases": details}
