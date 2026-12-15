"""Évaluation de l'agent sur un jeu de problèmes.

Pour chaque problème, l'agent travaille avec SES PROPRES tests.
Ensuite, on vérifie son code avec des tests de RÉFÉRENCE qu'il n'a jamais vus :
  - code initial (avant toute correction)  -> taux de réussite "sans boucle"
  - code final (après la boucle)           -> taux de réussite "avec boucle"

Usage : python evaluate.py [--limite 5] [--max-iter 3]
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

from assistant.config import charger_config
from assistant.graph import construire_graphe, etat_initial
from assistant.llm import ClientLLM, creer_llm
from assistant.sandbox import executer_tests


def evaluer(app, probleme: dict, max_iter: int, timeout: int) -> dict:
    debut = time.time()
    final = app.invoke(etat_initial(probleme["enonce"], max_iter), {"recursion_limit": 60})
    code_initial = final["historique"][0]["code"]
    ref = probleme["tests_reference"]
    return {
        "id": probleme["id"],
        "initial_ok": executer_tests(code_initial, ref, timeout).reussi,
        "final_ok": executer_tests(final["code"], ref, timeout).reussi,
        "tests_agent_ok": final["resultat"]["reussi"],
        "corrections": final.get("iteration", 0),
        "duree_s": round(time.time() - debut, 1),
        "erreur": "",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--problemes", default="eval/problemes.json")
    parser.add_argument("--limite", type=int, help="ne traiter que les N premiers problèmes")
    parser.add_argument("--max-iter", type=int)
    args = parser.parse_args()

    cfg = charger_config()
    max_iter = cfg.max_iterations if args.max_iter is None else args.max_iter
    client = ClientLLM(creer_llm(cfg), cfg.dossier_cache)
    app = construire_graphe(client, timeout=cfg.timeout_execution)

    problemes = json.loads(Path(args.problemes).read_text(encoding="utf-8"))[: args.limite]
    resultats = []
    for p in problemes:
        try:
            r = evaluer(app, p, max_iter, cfg.timeout_execution)
        except Exception as e:  # quota épuisé, réseau... : on note l'erreur et on continue
            r = {"id": p["id"], "initial_ok": False, "final_ok": False, "tests_agent_ok": False,
                 "corrections": 0, "duree_s": 0, "erreur": f"{type(e).__name__}: {e}"[:200]}
        resultats.append(r)
        print(f"{r['id']}  initial={'OK' if r['initial_ok'] else '--'}  "
              f"final={'OK' if r['final_ok'] else '--'}  corrections={r['corrections']}  "
              f"{r['duree_s']} s  {r['erreur']}", flush=True)

    if not resultats:
        print("Aucun problème à évaluer.")
        return

    n = len(resultats)
    taux_initial = sum(r["initial_ok"] for r in resultats) / n * 100
    taux_final = sum(r["final_ok"] for r in resultats) / n * 100
    moy_corr = sum(r["corrections"] for r in resultats) / n
    faux_succes = sum(r["tests_agent_ok"] and not r["final_ok"] for r in resultats)
    print(f"\nRéussite sans boucle de correction : {taux_initial:.0f} %")
    print(f"Réussite avec boucle de correction : {taux_final:.0f} %")
    print(f"Corrections moyennes : {moy_corr:.1f}")
    print(f"Faux succès (tests de l'agent OK, référence KO) : {faux_succes}")
    print(f"Appels au LLM : {client.nb_appels}")

    dossier = Path("resultats")
    dossier.mkdir(exist_ok=True)
    nom = f"{cfg.provider}_{time.strftime('%Y%m%d_%H%M')}.csv"
    with open(dossier / nom, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resultats[0].keys()))
        w.writeheader()
        w.writerows(resultats)
    print(f"Détails enregistrés dans {dossier / nom}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
