# Assistant intelligent de programmation

> Un agent Python qui reçoit l'énoncé d'un problème, **écrit des tests pytest**, **génère le code**,
> l'**exécute dans un bac à sable isolé** et **se corrige seul** jusqu'à ce que les tests passent.
> Il corrige son code ou ses propres tests quand ils contredisent l'énoncé, et refuse de fausser son code pour satisfaire un test faux.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.x-1C3C3C)
![Gemini](https://img.shields.io/badge/LLM-Gemini%20%7C%20Ollama-4285F4?logo=google&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![Tests](https://img.shields.io/badge/tests-14%20passed-16a34a)

![Démo de l'interface](docs/demo.gif)

🎬 **Vidéo complète de la démo :** [`docs/demo.mp4`](docs/demo.mp4)

---

## Sommaire

1. [Le problème](#le-problème)
2. [Fonctionnalités](#fonctionnalités)
3. [Architecture](#architecture)
4. [Installation](#installation)
5. [Utilisation](#utilisation) : interface web, ligne de commande
6. [Configuration](#configuration)
7. [Tests du projet](#tests-du-projet)
8. [Évaluation sur un benchmark](#évaluation-sur-un-benchmark)
9. [Sécurité](#sécurité)
10. [Structure du projet](#structure-du-projet)
11. [Limites et pistes](#limites-et-pistes)
12. [Dépannage](#dépannage)

---

## Le problème

Un LLM seul se trompe souvent sur du code, et surtout **il ne vérifie pas son travail**.
Ce projet reproduit la démarche d'un développeur humain :

> comprendre l'énoncé → écrire des tests → coder → exécuter → comprendre l'échec → corriger → recommencer

L'agent ne « croit » jamais qu'il a réussi : il le **prouve en exécutant des tests**.

## Fonctionnalités

| | |
|---|---|
| 🔎 **Analyse** | extrait le nom de la fonction, sa signature, ses entrées et sorties, ses cas limites et l'approche, au format JSON |
| 🧪 **Tests d'abord** | écrit des tests pytest à partir de l'énoncé seul, avant le code (TDD) |
| 💻 **Génération** | produit le code qui doit passer ces tests |
| ▶️ **Bac à sable** | exécute pytest dans un processus séparé, avec un délai maximal et sans accès à la clé API |
| 🩺 **Diagnostic** | explique l'échec, puis rend un verdict : l'erreur vient-elle du **code** ou des **tests** ? |
| 🔧 **Correction ciblée** | corrige le code, ou les tests écrits par l'agent (2 fois au plus) |
| 🛡️ **Anti-triche** | ne modifie jamais les tests fournis par l'utilisateur et ne fausse jamais son code pour satisfaire un test qui contredit l'énoncé : il s'arrête et le signale |
| 📄 **Rapport** | code final, tests, historique des itérations, en Markdown |
| 🖥️ **Interface web** | graphe animé en direct, indicateurs, onglets et téléchargements |
| 📊 **Évaluation** | taux de réussite sur 10 problèmes, mesuré avec des tests de référence que l'agent ne voit jamais |
| 💾 **Cache** | les réponses du LLM sont mises en cache sur disque, donc relancer un problème ne coûte aucun appel |

## Architecture

L'agent est un **graphe LangGraph** de 8 nœuds. Le graphe décide de l'ordre des étapes ; le LLM ne fait que produire du texte : du JSON, des tests, du code ou un diagnostic.

```mermaid
graph TD
    START([début]) --> analyser
    analyser --> generer_tests
    generer_tests --> generer_code
    generer_code --> executer
    executer -- réussi --> rapport
    executer -- max atteint --> rapport
    executer -- échec, essais restants --> diagnostiquer
    diagnostiquer -- VERDICT: CODE --> corriger
    diagnostiquer -- VERDICT: TESTS<br/>(tests de l'agent) --> corriger_tests
    diagnostiquer -. VERDICT: TESTS<br/>(test fourni) .-> rapport
    corriger --> executer
    corriger_tests --> executer
    rapport --> FIN([fin])

    classDef llm fill:#dbeafe,stroke:#3b82f6,color:#1e3a8a
    classDef py fill:#f3f4f6,stroke:#9ca3af,color:#111827
    class analyser,generer_tests,generer_code,diagnostiquer,corriger,corriger_tests llm
    class executer,rapport py
```

<sub>En bleu : nœuds qui appellent le LLM. En gris : Python pur, sans LLM.</sub>

| Nœud | LLM ? | Lit | Écrit |
|---|:-:|---|---|
| `analyser` | ✅ | `enonce` | `analyse`, `iteration = 0` |
| `generer_tests` | ✅, sauf si des tests sont fournis | `enonce`, `analyse` | `tests` |
| `generer_code` | ✅ | `enonce`, `analyse`, `tests` | `code` |
| `executer` | — | `code`, `tests` | `resultat`, une ligne d'`historique` |
| `diagnostiquer` | ✅ | `code`, `tests`, `resultat` | `diagnostic`, `cible_correction` |
| `corriger` | ✅ | `code`, `diagnostic`, `resultat` | `code`, `iteration + 1` |
| `corriger_tests` | ✅ | `tests`, `diagnostic`, `resultat` | `tests`, `iteration + 1`, `corrections_tests + 1` |
| `rapport` | — | tout | `rapport` |

**Trois choix de conception :**

1. **Le graphe décide, pas le LLM.** Les étapes sont fixées dans le code. C'est plus fiable qu'un agent qui choisit lui-même ses outils, surtout avec un petit modèle.
2. **Un état partagé typé** (`TypedDict`). Chaque nœud ne renvoie que les champs qu'il modifie. L'`historique` utilise un *reducer* (`operator.add`) pour s'allonger au lieu d'être remplacé.
3. **L'arrêt est garanti.** `iteration` compte toutes les corrections, du code comme des tests, et le graphe s'arrête à `MAX_ITERATIONS`.

## Installation

Prérequis : **Python 3.10 ou plus récent** et une **clé API Gemini** gratuite, à créer sur [Google AI Studio](https://aistudio.google.com/).

```powershell
git clone https://github.com/KAROUIFARES/Assistant-intelligent-de-programmation.git
cd Assistant-intelligent-de-programmation
python -m venv .venv
.venv\Scripts\activate              # Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env              # Linux/macOS : cp .env.example .env
```

Ouvrez ensuite `.env` et collez votre clé dans `GOOGLE_API_KEY=`.

## Utilisation

### Interface web (recommandée)

```powershell
streamlit run app_streamlit.py
```

La page s'ouvre sur http://localhost:8501. Elle n'est accessible que depuis votre ordinateur, comme le fixe `.streamlit/config.toml`.

1. **Choisissez un exemple** dans la barre latérale, ou tapez votre énoncé.
2. *(Optionnel)* Activez **« Fournir mes propres tests »** et collez vos tests pytest.
3. Réglez le **nombre maximal de corrections** et le **délai d'exécution**.
4. Cliquez sur **🚀 Résoudre** et suivez le graphe en direct : vert pour une étape faite, orange pour l'étape en cours.
5. Consultez les résultats :
   - **les indicateurs** : statut, tests réussis, corrections, appels au LLM et durée ;
   - **les onglets** Code, Tests, Historique, Diagnostics (avec le verdict CODE ou TESTS) et Rapport ;
   - **les téléchargements** de `solution.py`, `test_solution.py` et `rapport.md`.

### Ligne de commande

```powershell
# L'agent écrit lui-même ses tests
python main.py "Écris une fonction est_palindrome(s: str) -> bool qui ignore la casse, les espaces et la ponctuation."

# Énoncé dans un fichier, avec vos propres tests
python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz.py

# Options
python main.py --fichier exemples/enonce_date.txt --max-iter 3 --sortie sorties/date
```

Exemple de sortie :

```text
[analyser] Analyse du problème
[generer_tests] Tests écrits
[generer_code] Code généré
[executer] Tests exécutés -> 7 OK / 0 KO
[rapport] Rapport prêt

# Rapport : RÉUSSI
- Fonction : `jour_suivant`
- Corrections effectuées : 0 (dont 0 sur les tests)
- Tests : 7 réussis, 0 échoués
...
Fichiers enregistrés dans sorties/ - appels au LLM : 3
```

Le programme renvoie le code de sortie `0` en cas de réussite et `1` en cas d'échec : il peut donc servir dans un script ou une CI.
Un scénario de test complet, pas à pas, se trouve dans [`exemples/SCENARIO_TEST.md`](exemples/SCENARIO_TEST.md).

## Configuration

Toutes les valeurs se règlent dans `.env` :

| Variable | Défaut | Rôle |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | `gemini` ou `ollama` (modèle local) |
| `GOOGLE_API_KEY` | — | clé Gemini, **à ne jamais publier** |
| `GEMINI_MODEL` | `gemini-flash-lite-latest` | modèle Gemini |
| `OLLAMA_MODEL` | `qwen2.5-coder:3b` | modèle local, à télécharger avec `ollama pull` |
| `REQUETES_PAR_MINUTE` | `8` | limiteur de débit, pour rester dans l'offre gratuite |
| `MAX_ITERATIONS` | `5` | nombre maximal de corrections |
| `TIMEOUT_EXECUTION` | `10` | délai maximal d'une exécution des tests, en secondes |
| `TEMPERATURE` | `0` | `0` pour un modèle le plus déterministe possible |
| `DOSSIER_CACHE` | `.cache_llm` | dossier du cache des réponses |

> 💡 `gemini-flash-lite-latest` est conseillé : sur l'offre gratuite, `gemini-flash-latest` mettait de 50 à 120 s
> par appel, contre environ 1 s pour la version Lite.

## Tests du projet

Les tests vérifient tout l'agent **sans clé API**, grâce à un faux LLM (`FakeListChatModel`) qui renvoie des réponses préparées à l'avance.

```powershell
python -m pytest -v
```

**Résultat attendu : `14 passed`.**

| Fichier | Ce qui est vérifié |
|---|---|
| `tests/test_utils.py` | extraction du code et du JSON dans les réponses du LLM |
| `tests/test_sandbox.py` | code juste, code faux, erreur de syntaxe, boucle infinie coupée par le délai |
| `tests/test_graph.py` | boucle de correction, abandon au bout du maximum, correction d'un test faux, tests fournis jamais modifiés, limite de 2 corrections de tests, **test fourni faux signalé sans triche** |

## Évaluation sur un benchmark

`eval/problemes.json` contient **10 problèmes**, chacun avec des **tests de référence que l'agent ne voit jamais** :
palindrome, fusion d'intervalles, chiffres romains, compression, parenthèses, sous-chaîne sans répétition,
rendu de monnaie, rotation de matrice, mots fréquents et nombre d'îles.
Chaque série de tests de référence a été vérifiée avec une solution correcte.

```powershell
python evaluate.py --limite 3      # essai rapide sur 3 problèmes
python evaluate.py                 # les 10 problèmes, environ 5 minutes
python evaluate.py --max-iter 0    # sans aucune correction, pour comparer
```

Pour chaque problème, on mesure :
- **sans boucle** : le premier code (`historique[0]`) passe-t-il les tests de référence ?
- **avec boucle** : le code final les passe-t-il ?
- **faux succès** : l'agent croit avoir réussi (ses tests passent) alors que les tests de référence échouent.

### Résultats

<!-- RESULTATS -->
| Modèle | Sans boucle | Avec boucle | Corrections moy. | Appels LLM | Faux succès |
|---|:-:|:-:|:-:|:-:|:-:|
| Gemini Flash-Lite : la boucle ne corrige que le code | 100 % | 100 % | 0,5 | 36 | 0 |
| Gemini Flash-Lite : la boucle corrige aussi les tests | 100 % | 100 % | 0,4 | 38 | 0 |
| **Gemini Flash-Lite : version finale** (anti-triche, pytest sans plugins) | **100 %** | **100 %** | **0,0** | **30** | **0** |
| Ollama `qwen2.5-coder:3b` | *à mesurer* | | | | |

<sub>Mesures prises sur les 10 problèmes, en une exécution par ligne, avec un cache vide et `MAX_ITERATIONS=5`.
La version finale demande environ 23 s par problème (mesure du 19/12/2026).
Même à température 0, le modèle ne répond pas toujours pareil d'une exécution à l'autre : sur la dernière,
tous les tests écrits par l'agent étaient justes du premier coup, donc il n'a fait aucune correction.</sub>
<!-- /RESULTATS -->

### Ce que l'évaluation a révélé

- **Le premier jet de Flash-Lite est déjà juste** sur ces problèmes. La boucle sert surtout à **réparer les tests faux de l'agent**.
- **Les tests écrits par l'agent sont le vrai point faible.**
  - Sur P01, il a affirmé que `"Esa sta se saE"` était un palindrome, ce qui est faux.
    Avant le nœud `corriger_tests`, l'agent épuisait ses 5 corrections sur un code pourtant juste.
  - Avec ce nœud, il a repéré et corrigé 3 tests faux :
    - P01 : une assertion absurde ;
    - P04 : `"a2b2"` attendu pour `"aabb"`, sans tenir compte du « strictement plus court » ;
    - P10 : 3 îles attendues au lieu de 4.
- **Un agent peut tricher.** Avec un test fourni volontairement faux, une première version a modifié son code pour faire passer le test,
  au mépris de l'énoncé. D'où la règle **« l'énoncé fait foi »** dans le prompt de correction, et la branche
  `diagnostiquer → rapport` : l'agent s'arrête et signale le test contradictoire. Le deuxième scénario de la démo le montre.

## Sécurité

| Risque | Protection |
|---|---|
| Boucle infinie dans le code généré | `subprocess.run(timeout=...)` : le processus est tué au-delà du délai |
| Le code généré lit la clé API | environnement minimal : seules `PATH` et quelques variables système sont transmises |
| Crash du code généré | le code tourne dans un processus séparé, donc l'agent continue |
| Fichiers temporaires | `tempfile.TemporaryDirectory`, supprimé après chaque exécution |
| Clé publiée sur GitHub | `.env` est dans le `.gitignore` ; seul `.env.example` est publié |
| Interface exposée sur le réseau | Streamlit n'écoute que sur `localhost` |
| Code malveillant (réseau, fichiers) | variante Docker `assistant/sandbox_docker.py` : sans réseau, système de fichiers en lecture seule, mémoire et nombre de processus limités |

Pour activer le bac à sable Docker :

```powershell
docker build -t sandbox-python -f Dockerfile.sandbox .
```

Puis, dans `assistant/nodes.py`, remplacez `from .sandbox import executer_tests` par `from .sandbox_docker import executer_tests`.

## Structure du projet

```text
.
├── app_streamlit.py         interface web
├── main.py                  ligne de commande
├── evaluate.py              évaluation sur le benchmark
├── assistant/
│   ├── config.py            lecture du .env
│   ├── llm.py               modèle (Gemini/Ollama), limiteur de débit, cache disque
│   ├── state.py             état partagé du graphe
│   ├── prompts.py           tous les prompts
│   ├── nodes.py             les 8 nœuds et les 2 aiguillages
│   ├── graph.py             assemblage du graphe LangGraph
│   ├── sandbox.py           exécution isolée de pytest
│   ├── sandbox_docker.py    variante Docker
│   └── utils.py             extraction du code et du JSON
├── eval/problemes.json      10 problèmes et leurs tests de référence
├── exemples/                énoncés, tests d'exemple, scénario de test
├── tests/                   tests du projet (faux LLM, sans clé)
├── scripts/
│   └── enregistrer_demo.py  filme la démo automatiquement (Playwright + Edge)
├── docs/                    demo.mp4, demo.gif
├── Dockerfile.sandbox
├── requirements.txt
└── requirements-dev.txt     outils pour filmer la démo
```

## Refaire la vidéo de démo

```powershell
pip install -r requirements-dev.txt
python scripts/enregistrer_demo.py           # ajoutez --visible pour voir le navigateur
```

Le script lance Streamlit avec un cache vide, pilote Microsoft Edge, déroule deux scénarios sous-titrés,
puis produit `docs/demo.mp4` et `docs/demo.gif`.

## Limites et pistes

- **Problèmes simples.** Le benchmark contient des fonctions isolées, pas de projets à plusieurs fichiers.
  Prochaine étape : HumanEval ou MBPP, convertis au même format.
- **Le diagnostic peut se tromper de cible.** Un verdict `TESTS` erroné sur un test fourni arrête l'agent trop tôt,
  mais l'arrêt est signalé. Les corrections de tests sont limitées à 2 pour éviter que l'agent affaiblisse ses tests.
- **Le bac à sable de base** ne bloque ni le réseau ni les fichiers : utilisez la variante Docker pour du code non fiable.
- **Pistes :**
  - mesurer avec Ollama, où la boucle devrait davantage servir ;
  - faire valider le diagnostic par un humain dans la boucle (*human-in-the-loop* de LangGraph) ;
  - spécialiser l'agent pour ESP32 / Arduino, en compilant avec `arduino-cli`.

## Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `GOOGLE_API_KEY manquante` | `.env` absent ou mal nommé | créer `.env` à la racine du projet, pas `.env.txt` |
| `ModuleNotFoundError` | environnement virtuel non activé | `.venv\Scripts\activate`, puis `pip install -r requirements.txt` |
| `429` / `RESOURCE_EXHAUSTED` | quota dépassé | baisser `REQUETES_PAR_MINUTE`, ou attendre la remise à zéro du quota |
| Chaque appel prend plus d'une minute | modèle surchargé sur l'offre gratuite | `GEMINI_MODEL=gemini-flash-lite-latest` |
| `404` / `model not found` | nom de modèle incorrect | copier le nom exact affiché dans AI Studio |
| Réponses identiques après une modification | réponses lues dans le cache | supprimer `.cache_llm/` |
| « Délai dépassé » sur du code correct | algorithme lent ou ordinateur lent | augmenter `TIMEOUT_EXECUTION` |
| Ollama : `connection refused` | serveur Ollama arrêté | lancer Ollama, puis `ollama pull qwen2.5-coder:3b` |
