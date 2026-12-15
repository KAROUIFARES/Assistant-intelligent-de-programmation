"""Interface en ligne de commande.

Exemples :
  python main.py "Écris une fonction est_palindrome(s) qui ..."
  python main.py --fichier exemples/enonce.txt --tests exemples/tests_fizzbuzz.py
"""
import argparse
import sys
from pathlib import Path

from assistant.config import charger_config
from assistant.graph import construire_graphe, etat_initial
from assistant.llm import ClientLLM, creer_llm

MESSAGES = {
    "analyser": "Analyse du problème",
    "generer_tests": "Tests écrits",
    "generer_code": "Code généré",
    "executer": "Tests exécutés",
    "diagnostiquer": "Diagnostic de l'erreur",
    "corriger": "Code corrigé",
    "corriger_tests": "Tests corrigés",
    "rapport": "Rapport prêt",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Assistant intelligent de programmation")
    parser.add_argument("enonce", nargs="?", help="énoncé du problème (entre guillemets)")
    parser.add_argument("--fichier", help="fichier texte contenant l'énoncé")
    parser.add_argument("--tests", help="fichier de tests pytest déjà écrits (optionnel)")
    parser.add_argument("--max-iter", type=int, help="nombre maximal de corrections")
    parser.add_argument("--sortie", default="sorties", help="dossier où enregistrer le résultat")
    args = parser.parse_args()

    if args.fichier:
        enonce = Path(args.fichier).read_text(encoding="utf-8")
    elif args.enonce:
        enonce = args.enonce
    else:
        parser.error("donne un énoncé ou --fichier")
    tests = Path(args.tests).read_text(encoding="utf-8") if args.tests else ""

    cfg = charger_config()
    client = ClientLLM(creer_llm(cfg), cfg.dossier_cache)
    app = construire_graphe(client, timeout=cfg.timeout_execution)
    max_iter = cfg.max_iterations if args.max_iter is None else args.max_iter
    etat = etat_initial(enonce, max_iter, tests)

    final = {}
    # stream_mode="updates" : on reçoit ce que chaque nœud vient de modifier
    for evenement in app.stream(etat, {"recursion_limit": 60}, stream_mode="updates"):
        for noeud, maj in evenement.items():
            detail = ""
            if noeud == "executer":
                r = maj["resultat"]
                detail = f" -> {r['nb_reussis']} OK / {r['nb_echoues']} KO"
            print(f"[{noeud}] {MESSAGES.get(noeud, '')}{detail}", flush=True)
            final.update(maj)

    print("\n" + final["rapport"])

    dossier = Path(args.sortie)
    dossier.mkdir(exist_ok=True)
    (dossier / "solution.py").write_text(final["code"], encoding="utf-8")
    (dossier / "test_solution.py").write_text(final["tests"], encoding="utf-8")
    (dossier / "rapport.md").write_text(final["rapport"], encoding="utf-8")
    print(f"\nFichiers enregistrés dans {dossier}/ - appels au LLM : {client.nb_appels}")
    sys.exit(0 if final["resultat"]["reussi"] else 1)


if __name__ == "__main__":
    # La console Windows n'affiche pas toujours les accents sans cette ligne
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
