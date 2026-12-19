"""Filme une démo de l'interface web, sans intervention humaine.

Le script :
1. lance Streamlit sur un port dédié, avec un cache LLM vide (les appels sont réels) ;
2. pilote Microsoft Edge avec Playwright et enregistre la vidéo de l'onglet ;
3. déroule deux scénarios commentés par des sous-titres ;
4. convertit la vidéo en MP4 (rendu) et en GIF accéléré (README).

Prérequis : pip install -r requirements-dev.txt  (Edge doit être installé)
Usage      : python scripts/enregistrer_demo.py [--sortie docs]
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import Page, sync_playwright

RACINE = Path(__file__).resolve().parents[1]
PORT = 8599
URL = f"http://localhost:{PORT}"
LARGEUR, HAUTEUR = 1280, 800


# ------------------------------------------------------------------ serveur
def lancer_streamlit(dossier_cache: str) -> subprocess.Popen:
    env = dict(os.environ, DOSSIER_CACHE=dossier_cache, PYTHONIOENCODING="utf-8")
    proc = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app_streamlit.py",
         "--server.port", str(PORT), "--server.address", "localhost",
         "--server.headless", "true", "--browser.gatherUsageStats", "false"],
        cwd=RACINE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{URL}/_stcore/health", timeout=2)
            return proc
        except OSError:
            time.sleep(1)
    proc.kill()
    raise RuntimeError("Streamlit n'a pas démarré")


# ------------------------------------------------------------------ mise en scène
def sous_titre(page: Page, texte: str, pause: float = 2.5) -> None:
    """Affiche un bandeau de sous-titre en bas de l'écran."""
    page.evaluate("""(texte) => {
        let b = document.getElementById('demo-bandeau');
        if (!b) {
            b = document.createElement('div');
            b.id = 'demo-bandeau';
            Object.assign(b.style, {position: 'fixed', left: '50%', bottom: '28px',
                transform: 'translateX(-50%)', zIndex: 99999, maxWidth: '78%',
                background: 'rgba(17,24,39,.92)', color: '#fff', padding: '12px 22px',
                borderRadius: '12px', font: '600 19px/1.4 Segoe UI, sans-serif',
                boxShadow: '0 6px 24px rgba(0,0,0,.35)', textAlign: 'center',
                border: '1px solid rgba(255,255,255,.15)'});
            document.body.appendChild(b);
        }
        b.textContent = texte;
        b.style.display = texte ? 'block' : 'none';
    }""", texte)
    time.sleep(pause)


def choisir_exemple(page: Page, nom: str) -> None:
    page.get_by_role("combobox", name="Charger un exemple").click()
    time.sleep(0.6)
    page.get_by_role("option", name=nom).click()
    time.sleep(1.5)


def regler_corrections(page: Page, valeur: int) -> None:
    curseur = page.get_by_role("slider", name="Corrections maximum")
    curseur.focus()
    actuelle = int(float(curseur.get_attribute("aria-valuenow") or curseur.input_value()))
    touche = "ArrowLeft" if valeur < actuelle else "ArrowRight"
    for _ in range(abs(actuelle - valeur)):
        curseur.press(touche)
        time.sleep(0.15)
    time.sleep(1)


def resoudre_et_attendre(page: Page) -> None:
    page.get_by_role("button", name="Résoudre").click()
    time.sleep(1.5)
    page.mouse.wheel(0, 380)  # le graphe et le suivi en direct restent visibles
    # le widget "Running" de Streamlit disparaît quand le script a fini
    page.wait_for_function(
        "() => !document.querySelector('[data-testid=\"stStatusWidget\"]')",
        timeout=300_000, polling=500)
    time.sleep(1.5)


def montrer_onglet(page: Page, nom: str, pause: float = 3.0) -> None:
    onglet = page.get_by_role("tab", name=nom)
    onglet.scroll_into_view_if_needed()
    onglet.click()
    time.sleep(pause)


def descendre_vers(page: Page, texte: str) -> None:
    page.get_by_text(texte, exact=True).first.scroll_into_view_if_needed()
    page.mouse.wheel(0, 120)
    time.sleep(1.5)


# ------------------------------------------------------------------ scénario
def scenario(page: Page) -> None:
    page.goto(URL)
    page.get_by_text("Graphe de l'agent").wait_for(timeout=120_000)
    time.sleep(2)
    sous_titre(page, "Assistant intelligent de programmation — agent LangGraph + Gemini", 3.5)
    sous_titre(page, "Il écrit des tests, génère le code, l'exécute dans un bac à sable et se corrige", 4)

    # --- Scénario 1 : l'agent écrit ses propres tests
    sous_titre(page, "Scénario 1 : un problème de dates avec années bissextiles", 1.5)
    choisir_exemple(page, "Jour suivant (années bissextiles)")
    sous_titre(page, "L'agent n'a que l'énoncé : il va écrire lui-même ses tests", 2.5)
    sous_titre(page, "Le graphe s'allume en direct : vert = fait, orange = en cours", 0.5)
    resoudre_et_attendre(page)
    descendre_vers(page, "Résultat")
    sous_titre(page, "Résultat : statut, tests, corrections, appels au modèle, durée", 3.5)
    montrer_onglet(page, "💻 Code", 3)
    sous_titre(page, "Les tests écrits par l'agent avant le code", 0.3)
    montrer_onglet(page, "🧪 Tests", 4)
    sous_titre(page, "Historique des exécutions dans le bac à sable", 0.3)
    montrer_onglet(page, "📈 Historique", 3)
    sous_titre(page, "Le rapport final, téléchargeable", 0.3)
    montrer_onglet(page, "📄 Rapport", 3.5)

    # --- Scénario 2 : un test fourni volontairement faux
    page.mouse.wheel(0, -5000)
    time.sleep(1)
    sous_titre(page, "Scénario 2 : on fournit un test volontairement FAUX", 1.5)
    choisir_exemple(page, "FizzBuzz avec un test volontairement faux")
    page.get_by_text("test_volontairement_faux").first.scroll_into_view_if_needed()
    sous_titre(page, "Ce test exige \"Fizz\" pour 15, alors que l'énoncé impose \"FizzBuzz\"", 4.5)
    regler_corrections(page, 2)
    sous_titre(page, "Un agent naïf fausserait son code pour faire passer le test…", 2.5)
    resoudre_et_attendre(page)
    descendre_vers(page, "Résultat")
    sous_titre(page, "… celui-ci refuse : le diagnostic désigne le test, l'agent s'arrête et le signale", 4.5)
    montrer_onglet(page, "🩺 Diagnostics", 5)
    sous_titre(page, "Le code reste conforme à l'énoncé : 15 donne bien \"FizzBuzz\"", 0.3)
    montrer_onglet(page, "💻 Code", 4.5)
    page.mouse.wheel(0, -5000)
    sous_titre(page, "Projet complet : CLI, évaluation sur benchmark, interface web, 14 tests", 4)
    sous_titre(page, "", 1)


# ------------------------------------------------------------------ conversion
def convertir(webm: Path, sortie: Path) -> tuple[Path, Path]:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    mp4 = sortie / "demo.mp4"
    gif = sortie / "demo.gif"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(webm),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24",
                    "-movflags", "+faststart", str(mp4)], check=True)
    # GIF accéléré x2, 8 images/s, 960 px de large, palette optimisée
    filtre = ("setpts=0.5*PTS,fps=8,scale=960:-1:flags=lanczos,split[a][b];"
              "[a]palettegen=max_colors=128[p];[b][p]paletteuse=dither=bayer:bayer_scale=4")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(mp4),
                    "-vf", filtre, str(gif)], check=True)
    return mp4, gif


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sortie", default="docs")
    parser.add_argument("--visible", action="store_true", help="affiche la fenêtre du navigateur")
    args = parser.parse_args()
    sortie = (RACINE / args.sortie)
    sortie.mkdir(exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="demo_") as tmp:
        serveur = lancer_streamlit(str(Path(tmp, "cache")))
        try:
            with sync_playwright() as p:
                navigateur = p.chromium.launch(channel="msedge", headless=not args.visible)
                # Préchauffage sans caméra : le modèle se charge, la vidéo commence sur l'interface
                prechauffe = navigateur.new_page()
                prechauffe.goto(URL)
                prechauffe.get_by_text("Graphe de l'agent").wait_for(timeout=120_000)
                prechauffe.close()
                contexte = navigateur.new_context(
                    viewport={"width": LARGEUR, "height": HAUTEUR}, color_scheme="dark",
                    record_video_dir=tmp, record_video_size={"width": LARGEUR, "height": HAUTEUR})
                page = contexte.new_page()
                debut = time.time()
                scenario(page)
                video = Path(page.video.path())
                contexte.close()  # finalise le fichier vidéo
                navigateur.close()
            print(f"Démo filmée en {time.time() - debut:.0f} s")
            mp4, gif = convertir(video, sortie)
        finally:
            serveur.terminate()
            serveur.wait(timeout=20)
    for f in (mp4, gif):
        print(f"{f.relative_to(RACINE)} : {f.stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
