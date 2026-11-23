# Contrat des données et validation humaine

## Exemple positif

```json
{
  "qid": "EXEMPLE-SEULEMENT",
  "question": "Question rédigée par le relecteur",
  "language": "fr",
  "answerable": true,
  "gold_pages": [{"doc_id": "DOC002", "page": 3}],
  "reference_answer": "Réponse vérifiée sur le document",
  "corpus_id": "empreinte-du-snapshot",
  "human_review_status": "approved"
}
```

Ce n’est pas une question de test. Pour un refus, utiliser `answerable=false`, `gold_pages=[]` et `reference_answer=null`. Les pages proches mais insuffisantes restent dans un champ d’audit `related_pages`, jamais dans la vérité terrain positive.

Une page est stable pour un fichier et sa version ; elle peut changer si le PDF est remplacé. Les empreintes du corpus sont donc aussi importantes que les identifiants. Pour Excel/images/web, le type du localisateur doit rester explicite.

## Remplir les CSV

Les listes et objets sont du JSON dans les cellules : par exemple `[{"doc_id":"DOC004","page":1}]` pour `gold_pages` et `[{"doc_id":"DOC004","page":1,"quote":"extrait exact"}]` pour les preuves. Utiliser de vrais booléens textuels `true` ou `false` dans `answerable`. Le champ `target_answerable` du modèle de test est un objectif de répartition, jamais une annotation.

Compléter les 90 questions directement par des personnes, avec auteur et relecteur distincts. Mettre `origin=human` seulement si c’est vrai, et `human_review_status=approved` seulement après lecture de la preuve et vérification du corpus entier pour un refus. Une traduction doit être relue dans sa langue et partager le groupe d’intention de sa question d’origine, tout en restant dans le split test.

Les 10 besoins du questionnaire sont un relevé initial normalisé, pas 90 questions indépendantes déjà validées. Leur compteur n’a pas été actualisé depuis le formulaire. Le besoin ambigu concernant les « factures/facteurs » doit être clarifié par l’auteur ; il ne faut pas inventer sa signification.

## Confirmer les sources

Compléter `data/provenance/validation_sources_A_COMPLETER.csv` en indiquant la personne, la date, le périmètre, la version et le droit d’utilisation connu. Une source peut être authentique mais périmée, ou concerner ESPRIT sans être applicable à ESPRIM. La collecte et la vérification du hash ne constituent pas une validation métier.

Après validation, créer une nouvelle configuration d’index et un nouveau snapshot. Ne pas modifier l’identité de V1 ni réécrire une ancienne conclusion de calibration. Le script actuel maintient volontairement DOC002/DOC003 seuls dans le profil core ; passer au corpus étendu est une décision d’intégration documentée, pas un effet de bord de la collecte.

## Contrat partagé à intégrer

La proposition Pydantic suivante doit passer par la PR de contrat de l’équipe si elle n’existe pas déjà sur develop :

```python
class GoldPage(BaseModel):
    doc_id: str
    page: int = Field(ge=1)

class EvalQuestion(BaseModel):
    qid: str
    question: str
    language: Lang
    answerable: bool
    gold_pages: list[GoldPage] = Field(default_factory=list)
    reference_answer: str | None = None
```

Ajouter la validation de cohérence entre `answerable`, les preuves et la réponse, ainsi que le lien au snapshot dans les données d’expérience. Les scripts M4 vérifient déjà ces contraintes localement. Il faut migrer les consommateurs avant de supprimer un ancien champ ; aucune migration de la branche distante n’a été supposée.
