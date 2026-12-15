"""État partagé entre tous les nœuds du graphe."""
import operator
from typing import Annotated, TypedDict


class EtatAgent(TypedDict, total=False):
    # --- Entrées ---
    enonce: str              # le problème à résoudre
    tests_fournis: str       # optionnel : tests déjà écrits par l'utilisateur
    max_iterations: int      # nombre maximal de corrections

    # --- Produit par les nœuds ---
    analyse: dict            # nom de la fonction, entrées, sorties, cas limites...
    tests: str               # code pytest
    code: str                # code actuel de la solution
    resultat: dict           # dernier résultat d'exécution
    diagnostic: str          # explication de l'erreur
    cible_correction: str    # "code" ou "tests" : ce que le diagnostic juge faux
    iteration: int           # nombre de corrections déjà faites (code ou tests)
    corrections_tests: int   # dont corrections des tests
    rapport: str             # rapport final en Markdown

    # Annotated + operator.add : chaque nœud AJOUTE à la liste au lieu de la remplacer
    historique: Annotated[list[dict], operator.add]
