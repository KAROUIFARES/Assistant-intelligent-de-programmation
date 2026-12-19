"""Les nœuds du graphe : chacun reçoit l'état et renvoie les champs qu'il modifie."""
import json
import re

from . import prompts
from .llm import ClientLLM
from .sandbox import executer_tests
from .state import EtatAgent
from .utils import extraire_code, extraire_json

# Au plus 2 corrections de tests par problème : au-delà, on soupçonne le code
MAX_CORRECTIONS_TESTS = 2
_VERDICT = re.compile(r"VERDICT\s*:\s*(CODE|TESTS)", re.IGNORECASE)


def _analyse_texte(etat: EtatAgent) -> str:
    return json.dumps(etat.get("analyse", {}), ensure_ascii=False, indent=2)


def _signature(etat: EtatAgent) -> str:
    return etat.get("analyse", {}).get("signature", "(voir l'énoncé)")


# 1. Analyse ---------------------------------------------------------------
def analyser(etat: EtatAgent, client: ClientLLM) -> dict:
    reponse = client.demander(prompts.SYSTEME, prompts.ANALYSE.format(enonce=etat["enonce"]))
    analyse = extraire_json(reponse)
    if not analyse.get("nom_fonction"):
        # Le modèle n'a pas respecté le format : on garde quand même sa réponse
        analyse = {"nom_fonction": "solution", "signature": "(voir l'énoncé)",
                   "approche": reponse[:500]}
    return {"analyse": analyse, "iteration": 0, "corrections_tests": 0}


# 2. Tests -----------------------------------------------------------------
def generer_tests(etat: EtatAgent, client: ClientLLM) -> dict:
    if etat.get("tests_fournis"):          # l'utilisateur a donné ses propres tests
        return {"tests": etat["tests_fournis"]}
    prompt = prompts.TESTS.format(enonce=etat["enonce"], analyse=_analyse_texte(etat),
                                  nom_fonction=etat["analyse"].get("nom_fonction", "solution"))
    return {"tests": extraire_code(client.demander(prompts.SYSTEME, prompt))}


# 3. Code ------------------------------------------------------------------
def generer_code(etat: EtatAgent, client: ClientLLM) -> dict:
    prompt = prompts.CODE.format(enonce=etat["enonce"], analyse=_analyse_texte(etat),
                                 tests=etat["tests"], signature=_signature(etat))
    return {"code": extraire_code(client.demander(prompts.SYSTEME, prompt))}


# 4. Exécution (aucun LLM ici : c'est du Python classique) ----------------
def executer(etat: EtatAgent, timeout: int = 10) -> dict:
    res = executer_tests(etat["code"], etat["tests"], timeout=timeout)
    entree = {"iteration": etat.get("iteration", 0), "code": etat["code"],
              "reussi": res.reussi, "nb_reussis": res.nb_reussis, "nb_echoues": res.nb_echoues}
    return {"resultat": res.to_dict(), "historique": [entree]}


# Aiguillage après l'exécution ---------------------------------------------
def router(etat: EtatAgent) -> str:
    if etat["resultat"]["reussi"]:
        return "reussi"
    if etat.get("iteration", 0) >= etat.get("max_iterations", 5):
        return "abandon"
    return "corriger"


# 5. Diagnostic ------------------------------------------------------------
def diagnostiquer(etat: EtatAgent, client: ClientLLM) -> dict:
    prompt = prompts.DIAGNOSTIC.format(enonce=etat["enonce"], code=etat["code"],
                                       tests=etat["tests"], sortie=etat["resultat"]["sortie"])
    texte = client.demander(prompts.SYSTEME, prompt).strip()
    verdicts = _VERDICT.findall(texte)
    cible = "tests" if verdicts and verdicts[-1].upper() == "TESTS" else "code"
    diagnostic = _VERDICT.sub("", texte).strip()
    return {"diagnostic": diagnostic, "cible_correction": cible}


# Aiguillage après le diagnostic : corriger le code ou les tests ? ---------
def choisir_correction(etat: EtatAgent) -> str:
    if etat.get("cible_correction") == "tests":
        if etat.get("tests_fournis"):
            # Un test fourni contredit l'énoncé : on ne le modifie pas, et on ne
            # fausse pas le code pour le satisfaire -> on s'arrête et on le signale.
            return "signaler"
        if etat.get("corrections_tests", 0) < MAX_CORRECTIONS_TESTS:
            return "corriger_tests"
    return "corriger"


# 6. Correction ------------------------------------------------------------
def corriger(etat: EtatAgent, client: ClientLLM) -> dict:
    prompt = prompts.CORRECTION.format(enonce=etat["enonce"], code=etat["code"],
                                       diagnostic=etat["diagnostic"],
                                       sortie=etat["resultat"]["sortie"],
                                       signature=_signature(etat))
    return {"code": extraire_code(client.demander(prompts.SYSTEME, prompt)),
            "iteration": etat.get("iteration", 0) + 1}


# 6 bis. Correction des tests (quand le diagnostic juge un test faux) ------
def corriger_tests(etat: EtatAgent, client: ClientLLM) -> dict:
    prompt = prompts.CORRECTION_TESTS.format(
        enonce=etat["enonce"], tests=etat["tests"], code=etat["code"],
        diagnostic=etat["diagnostic"], sortie=etat["resultat"]["sortie"],
        nom_fonction=etat["analyse"].get("nom_fonction", "solution"))
    return {"tests": extraire_code(client.demander(prompts.SYSTEME, prompt)),
            "iteration": etat.get("iteration", 0) + 1,
            "corrections_tests": etat.get("corrections_tests", 0) + 1}


# 7. Rapport final (sans LLM) ----------------------------------------------
def rapport(etat: EtatAgent) -> dict:
    res = etat["resultat"]
    statut = "RÉUSSI" if res["reussi"] else "ÉCHEC"
    lignes = [
        f"# Rapport : {statut}",
        f"- Fonction : `{etat['analyse'].get('nom_fonction', '?')}`",
        f"- Corrections effectuées : {etat.get('iteration', 0)} "
        f"(dont {etat.get('corrections_tests', 0)} sur les tests)",
        f"- Tests : {res['nb_reussis']} réussis, {res['nb_echoues']} échoués",
        "",
        "## Historique",
    ]
    for h in etat.get("historique", []):
        lignes.append(f"- itération {h['iteration']} : {'OK' if h['reussi'] else 'échec'} "
                      f"({h['nb_reussis']} OK / {h['nb_echoues']} KO)")
    lignes += ["", "## Code final", "```python", etat["code"].rstrip(), "```",
               "", "## Tests", "```python", etat["tests"].rstrip(), "```"]
    if not res["reussi"] and etat.get("tests_fournis") and etat.get("cible_correction") == "tests":
        lignes += ["", "## ⚠️ Test fourni contradictoire",
                   "Le diagnostic juge qu'un des tests fournis contredit l'énoncé. "
                   "L'agent ne modifie pas tes tests et ne fausse pas son code pour les satisfaire : "
                   "vérifie ce test.", "", etat.get("diagnostic", "")]
    if not res["reussi"]:
        lignes += ["", "## Dernière sortie de pytest", "```", res["sortie"][-1500:], "```"]
    return {"rapport": "\n".join(lignes)}
