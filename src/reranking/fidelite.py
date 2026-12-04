import re
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

MODEL = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"

def phrases(texte):
    return [p.strip() for p in re.split(r"(?<=[.!?؟])\s+", texte) if p.strip()]

def fenetres(texte, taille=80, pas=40):
    mots = texte.split()
    if len(mots) <= taille:
        return [texte]
    return [" ".join(mots[i:i + taille]) for i in range(0, len(mots) - pas, pas)]

class VerificateurFidelite:
    def __init__(self, model_name=MODEL):
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).eval()
        labels = {v.lower(): k for k, v in self.model.config.id2label.items()}
        self.i_ent = labels["entailment"]
        self.i_con = labels["contradiction"]

    @torch.no_grad()
    def verifier(self, reponse, passages):
        premisses = [f for p in passages for f in fenetres(p)]
        details = []
        for ph in phrases(reponse):
            x = self.tok(premisses, [ph] * len(premisses), truncation="only_first",
                         max_length=512, padding=True, return_tensors="pt")
            probs = self.model(**x).logits.softmax(-1)
            i = int(probs[:, self.i_ent].argmax())
            details.append({"phrase": ph, "entailment": float(probs[i, self.i_ent]),
                            "contradiction": float(probs[i, self.i_con]), "preuve": premisses[i]})
        confiance = min((d["entailment"] for d in details), default=0.0)
        return {"confiance": confiance, "phrases": details}
