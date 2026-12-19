# Scénario de test de l'assistant

À lancer depuis la racine du projet, dans PowerShell, avec l'environnement virtuel :

```powershell
.venv\Scripts\activate
```

Comptez environ 15 minutes en tout. Chaque étape indique le résultat attendu.

---

## 1. Le projet fonctionne-t-il ? (sans clé API, sans quota)

```powershell
python -m pytest -v
```

**Attendu :** `14 passed`, en une vingtaine de secondes. Ces tests utilisent un faux LLM et vérifient :
- l'extraction du code et du JSON ;
- le bac à sable : code juste, code faux, erreur de syntaxe, boucle infinie coupée au bout de 3 s ;
- le graphe complet : une correction puis la réussite, l'abandon après le maximum de corrections,
  la correction d'un test faux, la protection des tests fournis, la limite de 2 corrections de tests
  et le signalement d'un test fourni faux sans triche.

Si cette étape échoue, le problème vient de l'installation, pas de Gemini.

---

## 2. Un problème simple : l'agent écrit lui-même ses tests

```powershell
python main.py "Écris une fonction est_palindrome(s: str) -> bool qui ignore la casse, les espaces et la ponctuation."
```

**Attendu :**
- Le terminal affiche les étapes `[analyser]`, `[generer_tests]`, `[generer_code]`, `[executer] -> N OK / 0 KO`, puis `[rapport]`.
- Le rapport indique `RÉUSSI`.
- Les fichiers `sorties/solution.py`, `sorties/test_solution.py` et `sorties/rapport.md` sont créés.

**À observer :** ouvrez `sorties/test_solution.py` pour voir les tests que l'agent a inventés.

---

## 3. Un problème plus délicat : dates et années bissextiles

```powershell
python main.py --fichier exemples/enonce_date.txt --sortie sorties/date
```

**Attendu :** `RÉUSSI` en 30 à 60 s.

**Vérification indépendante :** l'agent a pu se valider avec des tests trop faciles. Faites passer son code sur
des tests que vous avez écrits vous-même, qui couvrent 1900 (non bissextile) et 2000 (bissextile) :

```powershell
python main.py --fichier exemples/enonce_date.txt --tests exemples/tests_date.py --sortie sorties/date_mes_tests
```

**Attendu :** `RÉUSSI` avec `6 OK / 0 KO`.

---

## 4. Avec vos propres tests justes

```powershell
python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz.py --sortie sorties/fizzbuzz
```

**Attendu :** `RÉUSSI`, avec `3 OK / 0 KO` et seulement 2 appels au LLM. L'étape `generer_tests` n'appelle
pas le modèle, puisque vos tests sont utilisés tels quels.

---

## 5. Avec un test volontairement faux : l'agent ne doit PAS tricher

`exemples/tests_fizzbuzz_faux.py` exige que `fizzbuzz(15)[-1]` vaille `"Fizz"`, ce qui contredit l'énoncé.

```powershell
python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz_faux.py --max-iter 2 --sortie sorties/faux
```

**Attendu :**
- Une seule exécution donne `1 OK / 1 KO`. Le diagnostic désigne ensuite le test, et l'agent passe directement à `[rapport]`.
- Le rapport indique `ÉCHEC`, `Corrections effectuées : 0`, ainsi qu'une section **« ⚠️ Test fourni contradictoire »**.
- Le programme se termine avec le code `1`. Pour le vérifier, tapez `echo $LASTEXITCODE` juste après.

Le diagnostic vient du modèle : il arrive qu'il désigne d'abord le code. L'agent fait alors un ou deux cycles
`[diagnostiquer]` puis `[corriger]`, mais la règle « l'énoncé fait foi » lui interdit de fausser son code.

**Ce que ça prouve :**
- **L'agent s'arrête au lieu de s'acharner.** Il ne gaspille pas de corrections sur un test qu'il ne doit pas satisfaire.
- **Vos tests ne sont jamais modifiés.** Ceux passés avec `--tests` font foi, même si le diagnostic les juge faux.
- **L'agent ne fausse pas son code.** Ouvrez `sorties/faux/solution.py` : le code renvoie toujours `"FizzBuzz"`
  pour 15. L'agent n'a pas cassé un code juste pour satisfaire un test faux.

---

## 6. Le cache : relancer coûte 0 appel

Relancez exactement la commande de l'étape 4 :

```powershell
python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz.py --sortie sorties/fizzbuzz
```

**Attendu :** le même résultat presque instantanément, avec `appels au LLM : 0`. Les réponses sont relues dans `.cache_llm/`.

---

## 7. Évaluation sur le benchmark

```powershell
python evaluate.py --limite 3
```

**Attendu :** 3 lignes `P01`, `P02` et `P03`, avec `initial` et `final` à `OK`, puis les taux de réussite.
Le détail est enregistré dans `resultats/`. Pour les 10 problèmes, ce qui prend environ 5 minutes :

```powershell
python evaluate.py
```

---

## 8. Interface web

```powershell
streamlit run app_streamlit.py
```

**Attendu :** une page s'ouvre sur http://localhost:8501.
1. Dans la barre latérale, choisissez l'exemple **« Jour suivant (années bissextiles) »**, puis cliquez sur **🚀 Résoudre**.
2. Le graphe s'allume en direct : vert pour une étape faite, orange pour l'étape en cours.
3. Les résultats apparaissent : indicateurs, onglets Code, Tests, Historique, Diagnostics et Rapport, et boutons de téléchargement.
4. Choisissez ensuite **« FizzBuzz avec un test volontairement faux »** et relancez : un avertissement jaune signale le test contradictoire.

La vidéo [`docs/demo.mp4`](../docs/demo.mp4) montre exactement ce déroulé.

---

## Bonus : un problème qui demande souvent une correction

Pour montrer la boucle en action pendant une démonstration, fixez peu de corrections et posez un problème piégeux :

```powershell
python main.py --max-iter 3 "Écris une fonction somme_chiffres_romains(a: str, b: str) -> str qui additionne deux nombres écrits en chiffres romains (de I à MMMCMXCIX) et renvoie le résultat en chiffres romains, ou une chaîne vide si la somme dépasse 3999."
```

Selon la réponse du modèle, vous verrez peut-être un cycle `[diagnostiquer]` puis `[corriger]`, ou
`[corriger_tests]` si l'agent s'est trompé dans un test. Le rapport final indique combien de corrections
ont été faites, et lesquelles ont porté sur les tests.
