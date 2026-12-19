"""Assemblage du graphe LangGraph."""
from functools import partial

from langgraph.graph import END, START, StateGraph

from . import nodes
from .llm import ClientLLM
from .state import EtatAgent


def construire_graphe(client: ClientLLM, timeout: int = 10):
    g = StateGraph(EtatAgent)

    # partial(...) "attache" le client LLM à chaque nœud qui en a besoin
    g.add_node("analyser", partial(nodes.analyser, client=client))
    g.add_node("generer_tests", partial(nodes.generer_tests, client=client))
    g.add_node("generer_code", partial(nodes.generer_code, client=client))
    g.add_node("executer", partial(nodes.executer, timeout=timeout))
    g.add_node("diagnostiquer", partial(nodes.diagnostiquer, client=client))
    g.add_node("corriger", partial(nodes.corriger, client=client))
    g.add_node("corriger_tests", partial(nodes.corriger_tests, client=client))
    g.add_node("rapport", nodes.rapport)

    # Chemin principal
    g.add_edge(START, "analyser")
    g.add_edge("analyser", "generer_tests")
    g.add_edge("generer_tests", "generer_code")
    g.add_edge("generer_code", "executer")

    # Après l'exécution : 3 directions possibles selon router()
    g.add_conditional_edges("executer", nodes.router, {
        "reussi": "rapport",
        "corriger": "diagnostiquer",
        "abandon": "rapport",
    })

    # Boucle de correction : le diagnostic désigne le code ou les tests
    g.add_conditional_edges("diagnostiquer", nodes.choisir_correction, {
        "corriger": "corriger",
        "corriger_tests": "corriger_tests",
        "signaler": "rapport",        # test fourni contradictoire : arrêt et avertissement
    })
    g.add_edge("corriger", "executer")
    g.add_edge("corriger_tests", "executer")
    g.add_edge("rapport", END)

    return g.compile()


def etat_initial(enonce: str, max_iterations: int = 5, tests_fournis: str = "") -> dict:
    etat = {"enonce": enonce, "max_iterations": max_iterations, "historique": []}
    if tests_fournis:
        etat["tests_fournis"] = tests_fournis
    return etat
