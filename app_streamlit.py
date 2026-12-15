"""Interface web (optionnelle) : streamlit run app_streamlit.py"""
import streamlit as st

from assistant.config import charger_config
from assistant.graph import construire_graphe, etat_initial
from assistant.llm import ClientLLM, creer_llm

st.set_page_config(page_title="Assistant de programmation", layout="wide")
st.title("Assistant intelligent de programmation")


@st.cache_resource  # le graphe n'est construit qu'une fois
def charger_app():
    cfg = charger_config()
    return construire_graphe(ClientLLM(creer_llm(cfg), cfg.dossier_cache),
                             timeout=cfg.timeout_execution), cfg


app, cfg = charger_app()
enonce = st.text_area("Énoncé du problème", height=150,
                      placeholder="Écris une fonction est_palindrome(s: str) -> bool qui ...")
max_iter = st.slider("Corrections maximum", 1, 8, cfg.max_iterations)

if st.button("Résoudre", type="primary") and enonce.strip():
    final = {}
    with st.status("L'agent travaille...", expanded=True) as statut:
        for evenement in app.stream(etat_initial(enonce, max_iter), {"recursion_limit": 60},
                                    stream_mode="updates"):
            for noeud, maj in evenement.items():
                final.update(maj)
                if noeud == "executer":
                    r = maj["resultat"]
                    st.write(f"Exécution : {r['nb_reussis']} OK / {r['nb_echoues']} KO")
                else:
                    st.write(f"Étape : {noeud}")
        ok = final["resultat"]["reussi"]
        statut.update(label="Réussi" if ok else "Échec", state="complete" if ok else "error")

    col1, col2 = st.columns(2)
    col1.subheader("Code")
    col1.code(final["code"], language="python")
    col2.subheader("Tests")
    col2.code(final["tests"], language="python")
    st.markdown(final["rapport"])
