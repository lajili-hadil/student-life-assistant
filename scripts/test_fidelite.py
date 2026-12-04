from src.reranking.fidelite import VerificateurFidelite
v = VerificateurFidelite()
passage = "Les stages de perfectionnement (Ouvrier ou technicien) sont concernés par ce document."
print(v.verifier("Les stages concernés sont les stages ouvrier ou technicien.", [passage]))
print(v.verifier("Les stages concernés sont les stages PFE à l'étranger.", [passage]))
