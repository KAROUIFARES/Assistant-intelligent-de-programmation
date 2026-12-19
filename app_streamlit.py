"""Interface web de l'assistant : streamlit run app_streamlit.py

- choix d'un exemple ou saisie libre de l'énoncé ;
- tests fournis (optionnels) ;
- graphe de l'agent mis à jour en direct ;
- résultats : indicateurs, code, tests, historique, diagnostics, rapport, téléchargements.
"""
import time

import pandas as pd
import streamlit as st

from assistant import nodes
from assistant.config import charger_config
from assistant.graph import construire_graphe, etat_initial
from assistant.llm import ClientLLM, creer_llm

st.set_page_config(page_title="Assistant de programmation", page_icon="🧪", layout="wide")

# --------------------------------------------------------------------------- données
EXEMPLES = {
    "— Énoncé libre —": ("", ""),
    "Palindrome": (
        "Écris une fonction est_palindrome(s: str) -> bool qui ignore la casse, "
        "les espaces et la ponctuation.", ""),
    "Jour suivant (années bissextiles)": (
        "Écris une fonction jour_suivant(date: str) -> str qui reçoit une date au format "
        "\"JJ/MM/AAAA\" et renvoie la date du lendemain au même format. Gère les fins de mois, "
        "les fins d'année et les années bissextiles (divisibles par 4, sauf les siècles non "
        "divisibles par 400). N'utilise pas le module datetime.", ""),
    "Addition de chiffres romains": (
        "Écris une fonction somme_chiffres_romains(a: str, b: str) -> str qui additionne deux "
        "nombres écrits en chiffres romains (de I à MMMCMXCIX) et renvoie le résultat en chiffres "
        "romains, ou une chaîne vide si la somme dépasse 3999.", ""),
    "FizzBuzz avec un test volontairement faux": (
        "Écris une fonction fizzbuzz(n: int) -> list[str] qui renvoie la liste des nombres de 1 à n "
        "sous forme de chaînes, en remplaçant les multiples de 3 par \"Fizz\", les multiples de 5 "
        "par \"Buzz\" et les multiples de 15 par \"FizzBuzz\".",
        "from solution import fizzbuzz\n\n\n"
        "def test_debut():\n    assert fizzbuzz(5) == [\"1\", \"2\", \"Fizz\", \"4\", \"Buzz\"]\n\n\n"
        "def test_volontairement_faux():\n"
        "    # FAUX exprès : 15 doit donner \"FizzBuzz\"\n"
        "    assert fizzbuzz(15)[-1] == \"Fizz\"\n"),
}

ETAPES = {
    "analyser": ("🔎", "Analyse de l'énoncé"),
    "generer_tests": ("🧪", "Écriture des tests"),
    "generer_code": ("💻", "Génération du code"),
    "executer": ("▶️", "Exécution des tests (bac à sable)"),
    "diagnostiquer": ("🩺", "Diagnostic de l'échec"),
    "corriger": ("🔧", "Correction du code"),
    "corriger_tests": ("📝", "Correction des tests"),
    "rapport": ("📄", "Rapport final"),
}
LLM = {"analyser", "generer_tests", "generer_code", "diagnostiquer", "corriger", "corriger_tests"}
SUIVANT = {"analyser": "generer_tests", "generer_tests": "generer_code",
           "generer_code": "executer", "corriger": "executer", "corriger_tests": "executer"}


# --------------------------------------------------------------------------- graphe
def dot_graphe(faits: set[str], en_cours: str | None) -> str:
    """Graphe de l'agent au format DOT : vert = fait, orange = en cours, gris = à venir."""
    def style(n: str) -> str:
        if n == en_cours:
            return 'fillcolor="#f59e0b" fontcolor="#111111" penwidth=2'
        if n in faits:
            return 'fillcolor="#16a34a" fontcolor="white"'
        return 'fillcolor="#e5e7eb" fontcolor="#374151"'

    lignes = ['digraph G {', 'rankdir=LR; bgcolor="transparent"; nodesep=0.25; ranksep=0.35;',
              'node [shape=box style="rounded,filled" fontname="Helvetica" fontsize=13 '
              'color="#9ca3af" height=0.42];',
              'edge [color="#9ca3af" fontname="Helvetica" fontsize=11 fontcolor="#9ca3af"];']
    for n in ETAPES:
        lignes.append(f'{n} [label="{n}" {style(n)}];')
    lignes += [
        "analyser -> generer_tests -> generer_code -> executer;",
        'executer -> rapport [label=" réussi / max"];',
        'executer -> diagnostiquer [label=" échec"];',
        'diagnostiquer -> corriger [label=" CODE"];',
        'diagnostiquer -> corriger_tests [label=" TESTS"];',
        'diagnostiquer -> rapport [label=" test fourni faux" style=dashed];',
        'corriger -> executer [constraint=false];',
        'corriger_tests -> executer [constraint=false];',
        "}",
    ]
    return "\n".join(lignes)


# --------------------------------------------------------------------------- moteur
@st.cache_resource(show_spinner="Chargement du modèle...")  # construit une seule fois
def charger_agent():
    cfg = charger_config()
    client = ClientLLM(creer_llm(cfg), cfg.dossier_cache)
    return cfg, client


def appliquer_exemple():
    enonce, tests = EXEMPLES[st.session_state.exemple]
    st.session_state.enonce = enonce
    st.session_state.tests_utilisateur = tests
    st.session_state.avec_tests = bool(tests)


try:
    cfg, client = charger_agent()
except Exception as e:  # clé absente, fournisseur inconnu...
    st.error(f"Impossible de créer le modèle : {e}")
    st.info("Vérifie le fichier `.env` (voir `.env.example`).")
    st.stop()

for cle, defaut in (("enonce", ""), ("tests_utilisateur", ""), ("avec_tests", False)):
    st.session_state.setdefault(cle, defaut)

# --------------------------------------------------------------------------- barre latérale
with st.sidebar:
    st.header("⚙️ Paramètres")
    modele = cfg.gemini_model if cfg.provider == "gemini" else cfg.ollama_model
    st.caption(f"Fournisseur : **{cfg.provider}**  \nModèle : `{modele}`")
    max_iter = st.slider("Corrections maximum", 0, 8, cfg.max_iterations,
                         help="Nombre maximal de tours diagnostiquer → corriger.")
    timeout = st.slider("Délai d'exécution des tests (s)", 2, 60, cfg.timeout_execution)
    st.divider()
    st.header("📚 Exemples")
    st.selectbox("Charger un exemple", list(EXEMPLES), key="exemple",
                 on_change=appliquer_exemple, label_visibility="collapsed")
    st.divider()
    st.caption("Le code généré s'exécute dans un processus séparé, avec un délai maximal "
               "et sans accès à ta clé API. Les réponses du modèle sont mises en cache "
               "dans `.cache_llm/`.")

# --------------------------------------------------------------------------- en-tête
st.title("🧪 Assistant intelligent de programmation")
st.markdown("Donne un énoncé : l'agent **écrit des tests**, **génère le code**, l'**exécute dans "
            "un bac à sable** et **se corrige** (code ou tests) jusqu'à ce que tout passe.")

with st.container():
    enonce = st.text_area("Énoncé du problème", key="enonce", height=170,
                          placeholder="Écris une fonction est_palindrome(s: str) -> bool qui ...")
    avec_tests = st.toggle("Fournir mes propres tests", key="avec_tests",
                           help="Tes tests font foi : l'agent ne pourra jamais les modifier.")
    tests_utilisateur = ""
    if avec_tests:
        tests_utilisateur = st.text_area("Tests pytest", key="tests_utilisateur", height=200,
                                         placeholder="from solution import ma_fonction\n\n"
                                                     "def test_exemple():\n    assert ...")
    lancer = st.button("🚀 Résoudre", type="primary", disabled=not enonce.strip(),
                       width="stretch")
st.markdown("**Graphe de l'agent** — vert : étape faite · orange : en cours · gris : à venir")
zone_graphe = st.empty()
zone_graphe.graphviz_chart(dot_graphe(set(), None), width="stretch")

# --------------------------------------------------------------------------- exécution
if lancer:
    st.session_state.resultat = None          # efface le résultat précédent
    app = construire_graphe(client, timeout=timeout)
    etat = etat_initial(enonce, max_iter, tests_utilisateur if avec_tests else "")
    final, faits, diagnostics, journal = dict(etat), set(), [], []
    appels_avant, debut, t_etape = client.nb_appels, time.time(), time.time()
    zone_graphe.graphviz_chart(dot_graphe(faits, "analyser"), width="stretch")

    with st.status("L'agent travaille...", expanded=True) as statut:
        for evenement in app.stream(etat, {"recursion_limit": 80}, stream_mode="updates"):
            for noeud, maj in evenement.items():
                final.update(maj)
                faits.add(noeud)
                duree = time.time() - t_etape
                t_etape = time.time()
                icone, libelle = ETAPES.get(noeud, ("•", noeud))
                detail = ""
                if noeud == "executer":
                    r = maj["resultat"]
                    ok = "✅" if r["reussi"] else "❌"
                    detail = f" — {ok} {r['nb_reussis']} OK / {r['nb_echoues']} KO"
                    if r.get("delai_depasse"):
                        detail += " (délai dépassé)"
                elif noeud == "diagnostiquer":
                    cible = maj.get("cible_correction", "code")
                    diagnostics.append({"iteration": final.get("iteration", 0) + 1,
                                        "cible": cible, "texte": maj["diagnostic"]})
                    detail = f" — verdict : **{cible.upper()}**"
                elif noeud == "generer_tests" and avec_tests:
                    detail = " — tests fournis utilisés tels quels"
                badge = " · LLM" if noeud in LLM and not (noeud == "generer_tests" and avec_tests) else ""
                st.markdown(f"{icone} **{libelle}**{detail}  \n"
                            f"<small>{duree:.1f} s{badge}</small>", unsafe_allow_html=True)
                journal.append(noeud)

                # nœud suivant, pour l'afficher en orange pendant qu'il travaille
                if noeud == "executer":
                    branche = nodes.router(final)
                    suivant = "rapport" if branche in ("reussi", "abandon") else "diagnostiquer"
                elif noeud == "diagnostiquer":
                    suivant = nodes.choisir_correction(final)
                    suivant = "rapport" if suivant == "signaler" else suivant
                else:
                    suivant = SUIVANT.get(noeud)
                zone_graphe.graphviz_chart(dot_graphe(faits, suivant), width="stretch")

        reussi = final["resultat"]["reussi"]
        statut.update(label="Réussi ✅" if reussi else "Échec ❌",
                      state="complete" if reussi else "error", expanded=False)

    st.session_state.resultat = {
        "final": final, "diagnostics": diagnostics,
        "appels": client.nb_appels - appels_avant, "duree": time.time() - debut,
    }

# --------------------------------------------------------------------------- résultats
res = st.session_state.get("resultat")
if res:
    final = res["final"]
    r = final["resultat"]
    st.divider()
    st.subheader("Résultat")
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Statut", "Réussi" if r["reussi"] else "Échec")
    m2.metric("Tests", f"{r['nb_reussis']} / {r['nb_reussis'] + r['nb_echoues']}")
    m3.metric("Corrections", final.get("iteration", 0),
              help=f"dont {final.get('corrections_tests', 0)} sur les tests")
    m4.metric("Appels au LLM", res["appels"], help="0 si les réponses venaient du cache")
    m5.metric("Durée", f"{res['duree']:.0f} s")

    if not r["reussi"] and final.get("tests_fournis") and final.get("cible_correction") == "tests":
        st.warning("**Un de tes tests semble contredire l'énoncé.** L'agent ne modifie pas tes "
                   "tests et refuse de fausser son code pour les satisfaire. Voir l'onglet Diagnostics.")

    onglets = st.tabs(["💻 Code", "🧪 Tests", "📈 Historique", "🩺 Diagnostics", "📄 Rapport"])
    with onglets[0]:
        st.code(final["code"], language="python", line_numbers=True)
        st.download_button("Télécharger solution.py", final["code"], "solution.py")
    with onglets[1]:
        st.code(final["tests"], language="python", line_numbers=True)
        st.download_button("Télécharger test_solution.py", final["tests"], "test_solution.py")
    with onglets[2]:
        histo = pd.DataFrame([{"Itération": h["iteration"],
                               "Résultat": "✅ OK" if h["reussi"] else "❌ échec",
                               "Tests OK": h["nb_reussis"], "Tests KO": h["nb_echoues"]}
                              for h in final.get("historique", [])])
        st.dataframe(histo, hide_index=True, width="stretch")
        if not r["reussi"]:
            st.markdown("**Dernière sortie de pytest**")
            st.code(r["sortie"][-2000:], language="text")
    with onglets[3]:
        if not res["diagnostics"]:
            st.info("Aucun diagnostic : les tests sont passés du premier coup.")
        for d in res["diagnostics"]:
            st.markdown(f"**Correction {d['iteration']} → cible : `{d['cible']}`**")
            st.write(d["texte"])
    with onglets[4]:
        st.markdown(final["rapport"])
        st.download_button("Télécharger rapport.md", final["rapport"], "rapport.md")
