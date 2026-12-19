"""Teste tout le graphe avec un faux LLM : aucune clé API nécessaire."""
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from assistant.graph import construire_graphe, etat_initial
from assistant.llm import ClientLLM

ANALYSE = '{"nom_fonction": "carre", "signature": "def carre(x: int) -> int"}'
TESTS = "```python\nfrom solution import carre\n\ndef test_carre():\n    assert carre(3) == 9\n```"
CODE_FAUX = "```python\ndef carre(x):\n    return x + x\n```"
DIAG = "Le code additionne au lieu de multiplier."
CODE_BON = "```python\ndef carre(x):\n    return x * x\n```"


def test_boucle_de_correction():
    # Le faux LLM renvoie ces réponses dans l'ordre, une par appel
    faux = FakeListChatModel(responses=[ANALYSE, TESTS, CODE_FAUX, DIAG, CODE_BON])
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x)."), {"recursion_limit": 60})

    assert final["resultat"]["reussi"]
    assert final["iteration"] == 1                       # une correction
    assert [h["reussi"] for h in final["historique"]] == [False, True]
    assert "RÉUSSI" in final["rapport"]


def test_abandon_apres_max_iterations():
    faux = FakeListChatModel(responses=[ANALYSE, TESTS, CODE_FAUX] + [DIAG, CODE_FAUX] * 2)
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x).", max_iterations=2),
                       {"recursion_limit": 60})

    assert not final["resultat"]["reussi"]
    assert final["iteration"] == 2
    assert len(final["historique"]) == 3
    assert "ÉCHEC" in final["rapport"]


TESTS_FAUX = "```python\nfrom solution import carre\n\ndef test_carre():\n    assert carre(3) == 10\n```"
DIAG_TESTS = "Le test attend 10 pour carre(3), or 3 * 3 = 9 : le test est faux.\nVERDICT: TESTS"


def test_correction_des_tests():
    # Code juste dès le départ, mais test faux : l'agent doit corriger le TEST
    faux = FakeListChatModel(responses=[ANALYSE, TESTS_FAUX, CODE_BON, DIAG_TESTS, TESTS])
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x)."), {"recursion_limit": 60})

    assert final["resultat"]["reussi"]
    assert final["corrections_tests"] == 1 and final["iteration"] == 1
    assert "== 9" in final["tests"]
    assert "x * x" in final["code"]                      # le code n'a pas été touché
    assert "VERDICT" not in final["diagnostic"]
    assert "dont 1 sur les tests" in final["rapport"]


def test_tests_fournis_corrects_code_corrige():
    # Tests fournis justes, code faux : correction classique du code
    tests_utilisateur = "from solution import carre\n\ndef test_carre():\n    assert carre(3) == 9\n"
    faux = FakeListChatModel(responses=[ANALYSE, CODE_FAUX, DIAG, CODE_BON])
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x).", tests_fournis=tests_utilisateur),
                       {"recursion_limit": 60})

    assert final["resultat"]["reussi"]
    assert final["tests"] == tests_utilisateur
    assert final["iteration"] == 1


def test_test_fourni_faux_signale_sans_tricher():
    # Le diagnostic accuse un test FOURNI : l'agent ne le modifie pas, ne touche pas
    # au code (pas de triche), s'arrête et le signale dans le rapport.
    tests_faux = "from solution import carre\n\ndef test_carre():\n    assert carre(3) == 10\n"
    faux = FakeListChatModel(responses=[ANALYSE, CODE_BON, DIAG_TESTS])
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x).", tests_fournis=tests_faux),
                       {"recursion_limit": 60})

    assert not final["resultat"]["reussi"]
    assert final["tests"] == tests_faux
    assert "x * x" in final["code"] and final["iteration"] == 0
    assert "Test fourni contradictoire" in final["rapport"]


def test_corrections_des_tests_limitees():
    # Le diagnostic accuse toujours les tests : au plus 2 corrections de tests, puis le code
    faux = FakeListChatModel(responses=[ANALYSE, TESTS_FAUX, CODE_BON,
                                        DIAG_TESTS, TESTS_FAUX, DIAG_TESTS, TESTS_FAUX,
                                        DIAG_TESTS, CODE_BON])
    app = construire_graphe(ClientLLM(faux))
    final = app.invoke(etat_initial("Écris carre(x).", max_iterations=3), {"recursion_limit": 60})

    assert not final["resultat"]["reussi"]
    assert final["corrections_tests"] == 2
    assert final["iteration"] == 3
