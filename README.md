# Assistant intelligent de programmation

Agent Python (LangGraph + Gemini/Ollama) qui reçoit l'énoncé d'un problème, **écrit des tests pytest**,
**génère le code**, l'**exécute dans un bac à sable** et **se corrige seul**, en corrigeant son code ou ses propres tests s'ils contredisent l'énoncé, jusqu'à ce que les tests passent
(5 corrections au maximum).

## Architecture

```mermaid
graph TD
    START([début]) --> analyser
    analyser --> generer_tests
    generer_tests --> generer_code
    generer_code --> executer
    executer -- échec, essais restants --> diagnostiquer
    diagnostiquer -- VERDICT: CODE --> corriger
    diagnostiquer -- VERDICT: TESTS --> corriger_tests
    corriger --> executer
    corriger_tests --> executer
    executer -- réussi --> rapport
    executer -- max atteint --> rapport
    rapport --> FIN([fin])
```

- **Le graphe décide, pas le LLM** : l'ordre des étapes est fixé dans le code, le modèle ne produit que du texte.
- **État partagé** (`assistant/state.py`) : chaque nœud renvoie seulement ce qu'il modifie.
- **Exécution isolée** (`assistant/sandbox.py`) : processus séparé, délai maximal, environnement sans clé API.

| Partie | Fichier |
|---|---|
| Configuration, modèle, cache | `assistant/config.py`, `assistant/llm.py` |
| État partagé | `assistant/state.py` |
| Exécution isolée | `assistant/sandbox.py`, `assistant/utils.py`, `assistant/sandbox_docker.py` |
| Prompts | `assistant/prompts.py` |
| Nœuds et aiguillage | `assistant/nodes.py` |
| Assemblage du graphe | `assistant/graph.py` |
| Points d'entrée | `main.py`, `evaluate.py`, `app_streamlit.py` |

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # puis coller la clé Gemini dans .env
```

## Utilisation

```bash
# l'agent écrit lui-même ses tests
python main.py "Écris une fonction est_palindrome(s: str) -> bool qui ignore la casse, les espaces et la ponctuation."

# avec tes propres tests
python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz.py

# interface web (pip install streamlit)
streamlit run app_streamlit.py
```

Le code, les tests et le rapport sont enregistrés dans `sorties/`.

## Tests du projet (sans clé API)

```bash
python -m pytest        # 13 passed : utils, bac à sable, graphe complet avec un faux LLM
```

## Évaluation

`eval/problemes.json` contient 10 problèmes (palindrome, fusion d'intervalles, chiffres romains, compression,
parenthèses, sous-chaîne sans répétition, rendu de monnaie, rotation de matrice, mots fréquents, nombre d'îles)
avec des **tests de référence que l'agent ne voit jamais**.

```bash
python evaluate.py --limite 3     # essai rapide
python evaluate.py                # les 10 problèmes
python evaluate.py --max-iter 0   # sans aucune correction, pour comparer
```

| Modèle | Sans boucle (%) | Avec boucle (%) | Corrections moyennes | Appels LLM |
|---|---|---|---|---|
| Gemini Flash-Lite : la boucle ne corrige que le code | 100 | 100 | 0,5 | 36 |
| Gemini Flash-Lite : la boucle peut aussi corriger les tests | 100 | 100 | 0,4 | 38 |
| Ollama qwen2.5-coder:3b | | | | |

Mesuré le 15/12/2026 sur les 10 problèmes, en une seule exécution par ligne, avec un cache vide et `MAX_ITERATIONS=5`.
Il faut environ 30 s par problème. `evaluate.py` enregistre le détail de chaque exécution dans `resultats/` (dossier non publié).

**Observations :**

- **Le premier jet est déjà juste partout.** Sur des problèmes de ce niveau, Flash-Lite n'a pas besoin de la boucle
  pour réussir les tests de référence. Elle devrait davantage servir avec un petit modèle local.
- **Le vrai risque vient des tests écrits par l'agent.**
  - Sans correction des tests, sur P01, l'agent avait écrit `est_palindrome("Esa sta se saE") is True` alors que
    cette chaîne n'est pas un palindrome. Son code était juste, mais il a utilisé ses 5 corrections sans jamais réussir
    ses propres tests. Le diagnostic signalait pourtant que le test était faux.
  - Avec le nœud `corriger_tests`, la deuxième exécution a repéré et corrigé 3 tests faux :
    - P01 : une assertion absurde ;
    - P04 : un test qui attendait `"a2b2"` pour `"aabb"`, sans tenir compte du « strictement plus court » ;
    - P10 : un test qui attendait 3 îles au lieu de 4.

    Le code n'a été corrigé qu'une fois, sur P01, pour les accents. L'agent réussit désormais ses propres tests
    sur les 10 problèmes, contre 9 avant, sans aucun faux succès d'après les tests de référence.
  - Lors d'une exécution plus ancienne, un énoncé ambigu de P04 avait conduit l'agent à « corriger » un code juste
    pour qu'il passe un test faux. Il en était sorti un faux succès, détecté par `evaluate.py`. L'énoncé a été corrigé depuis.
- **Le modèle `gemini-flash-latest` a été écarté.** Sur l'offre gratuite, chaque appel prenait de 50 à 120 s,
  contre environ 1 s pour la version Lite.

## Limites

- Les tests écrits par l'agent peuvent être faux : `evaluate.py` le détecte (« faux succès »).
  Quand le diagnostic juge un test faux (`VERDICT: TESTS`), le nœud `corriger_tests` le corrige.
  Cela n'arrive qu'aux tests écrits par l'agent, jamais à ceux fournis avec `--tests`, et au plus 2 fois par problème,
  pour éviter qu'il affaiblisse ses tests au lieu de corriger son code.
- Le bac à sable de base ne bloque ni le réseau ni les fichiers : utiliser `assistant/sandbox_docker.py`
  pour un usage sérieux.
