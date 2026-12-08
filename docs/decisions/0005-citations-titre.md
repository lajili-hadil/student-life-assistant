# 0005 — Résolution du titre des citations

**Statut :** validé par M3 et M1 — en attente de M4

## Contexte

`Citation` exige `title`, mais `Chunk` ne porte pas ce champ :

```python
class Citation(BaseModel):
    doc_id: str
    title: str          # obligatoire
    page: int
    source_url: str     # obligatoire

class Chunk(BaseModel):
    chunk_id, doc_id, page, language, text
    version, family, source_url, file, verification_status, warning   # optionnels
```

Le `source_url` des chunks est lui aussi optionnel. Le générateur doit donc
pouvoir construire une citation valide même quand ces métadonnées manquent.

## Décision proposée

1. Le `manifest.json` livré par M4 contient `title` pour chaque `source_id`
   (voir `docs/handoff_membre3.md`). M1 le propage dans les métadonnées de
   `Chunk` dès que le champ existe.
2. En attendant, `src/generation/citations.py` applique une chaîne de repli :
   - titre = `chunk.title` si présent ;
   - sinon dernier segment de `chunk.file` ;
   - sinon `chunk.doc_id`.
3. URL = `chunk.source_url` si présent, sinon chaîne vide. M5 décide de
   l'affichage (lien cliquable ou simple libellé) côté interface.
4. `verification_status` et `warning` ne sont pas copiés dans `Citation` :
   ils restent dans le prompt pour que le LLM évite un document expiré, et
   sont journalisés dans les résultats de dev.

## Conséquences

- Aucune modification bloquante : le repli fonctionne immédiatement.
- Dès que M1 ajoute `title` aux métadonnées, le titre officiel est utilisé
  sans changement dans le module de génération.
- Une citation pointe toujours vers un `(doc_id, page)` présent dans les
  passages reçus : aucun identifiant n'est inventé par le LLM.

## Alternative écartée

Laisser le LLM écrire le titre et l'URL dans sa sortie JSON : cela introduirait
des références inventées, exactement ce que le cahier des charges interdit.

## Validation M1 (8 décembre 2026)

- Le point 1 est fait : depuis la PR #4, `Chunk` porte `title`, rempli avec le titre du `manifest.json` pour chaque source. Sur le corpus review, les 115 passages ont un titre, donc la chaîne de repli n'est pas utilisée.
- `source_url` est propagé quand le manifest le fournit : 25 passages sur 115 en ont un. Pour DOC004, DOC005, DOC006, DOC008, CAP001 et CAP002, il reste vide. L'URL dépend donc des données (M4), et son affichage reste un choix de M5 (point 3).
- `Passage` transmet aussi `locator_kind` et `locator`, utilisés par `Citation` pour les sources qui ne sont pas des pages PDF (Excel, captures, pages web).
