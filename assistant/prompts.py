"""Tous les prompts envoyés au LLM, regroupés au même endroit."""

SYSTEME = (
    "Tu es un développeur Python expert et rigoureux. "
    "Tu réponds exactement dans le format demandé, sans texte superflu."
)

ANALYSE = """Analyse ce problème de programmation.

Problème :
{enonce}

Réponds UNIQUEMENT avec un objet JSON de cette forme :
{{
  "nom_fonction": "nom_en_snake_case",
  "signature": "def nom(param: type) -> type",
  "entrees": "description des paramètres",
  "sorties": "description du résultat",
  "cas_limites": ["cas 1", "cas 2"],
  "approche": "idée de l'algorithme en 2 phrases"
}}
Si l'énoncé impose un nom de fonction, utilise exactement ce nom."""

TESTS = """Écris des tests pytest pour la fonction décrite ci-dessous.
NE PAS écrire la fonction elle-même : seulement les tests.

Problème :
{enonce}

Analyse :
{analyse}

Règles :
- commence par : from solution import {nom_fonction}
- 5 à 8 fonctions de test courtes, nommées test_...
- couvre les cas normaux ET les cas limites listés
- n'utilise que des résultats que tu es CERTAIN de calculer correctement
- réponds avec un seul bloc ```python```"""

CODE = """Écris la fonction Python qui résout ce problème.

Problème :
{enonce}

Analyse :
{analyse}

Elle doit passer ces tests :
```python
{tests}
```

Règles :
- signature exacte : {signature}
- uniquement la bibliothèque standard, pas de input() ni de print()
- réponds avec un seul bloc ```python``` contenant le code complet"""

DIAGNOSTIC = """Le code ci-dessous échoue à ses tests.

Problème :
{enonce}

Code :
```python
{code}
```

Tests :
```python
{tests}
```

Sortie de pytest :
```
{sortie}
```

Explique en 3 phrases maximum la cause de l'échec et comment la corriger.
Si un test te semble lui-même faux par rapport à l'énoncé, dis-le clairement.

Termine par une dernière ligne qui indique ce qu'il faut corriger :
VERDICT: CODE    (le code ne respecte pas l'énoncé)
VERDICT: TESTS   (un test attend un résultat qui contredit l'énoncé)
En cas de doute, réponds VERDICT: CODE."""

CORRECTION_TESTS = """Ces tests pytest contiennent au moins un test faux par rapport à l'énoncé.

Problème :
{enonce}

Tests actuels :
```python
{tests}
```

Code testé :
```python
{code}
```

Diagnostic :
{diagnostic}

Sortie de pytest :
```
{sortie}
```

Règles :
- corrige ou supprime UNIQUEMENT les tests qui contredisent l'énoncé
- ne modifie pas un test juste pour faire passer le code : l'énoncé fait foi, pas le code
- garde la ligne : from solution import {nom_fonction}
- réponds avec un seul bloc ```python``` contenant tous les tests"""

CORRECTION = """Corrige ce code Python.

Problème :
{enonce}

Code actuel :
```python
{code}
```

Diagnostic :
{diagnostic}

Sortie de pytest :
```
{sortie}
```

Règles :
- garde la signature : {signature}
- l'énoncé fait foi : ne fais jamais contredire l'énoncé au code pour satisfaire un test
- réponds avec un seul bloc ```python``` contenant le code complet corrigé"""
