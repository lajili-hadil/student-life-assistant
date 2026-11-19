# 0002 — Responsabilité du refus

**Statut :** proposé par M3 — à valider par M2 et M5

## Contexte

`src/pipeline.py` applique actuellement :

```python
if self.reranker.should_refuse(passages):
    return Answer(answer=REFUSAL[language], language=language, refused=True)
return self.generator.generate(...)
```

Le générateur n'est donc jamais appelé sur une question refusée. Or le cahier
des charges demande au membre 3 d'entraîner le LLM sur des **exemples de refus**
dans l'extension QLoRA. Deux sources de décision et deux textes différents
risquent d'apparaître dans l'API.

## Décision proposée

1. Le **reranker (M2) reste le garde-fou principal**. Le générateur n'a pas à
   rejouer la calibration du seuil.
2. Le texte de refus est défini **une seule fois**, dans le nouveau module
   `src/common/refusal.py` (`REFUSAL_MESSAGES`, `refusal_message(language)`).
   M5 remplace le dictionnaire local de `src/pipeline.py` par un import.
3. Le générateur peut renvoyer `Answer(refused=True)` dans deux cas seulement :
   aucun passage reçu, ou sortie du LLM explicite `"refused": true`. Il utilise
   alors `refusal_message(language)`. Il ne renvoie jamais de texte de refus
   inventé.
4. Dans tous les cas, `sources` est vide et `confidence` est basse sur un refus.
5. Les exemples de refus du QLoRA apprennent au modèle à **reconnaître l'absence
   de preuve**, pas à remplacer le seuil de M2.

## Conséquences

- Nouveau fichier dans `src/common/` : PR dédiée, annonce à toute l'équipe.
- Une seule modification d'une ligne dans `src/pipeline.py`, à la charge de M5.
- Les tests existants (`tests/test_pipeline.py::test_refusal_in_each_language`)
  restent valides.

## Alternative écartée

Laisser chaque module porter son propre texte de refus : cela produirait des
messages divergents selon que le refus vient du reranker ou du LLM.
