"""Exécution isolée du code généré et de ses tests."""
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class ResultatExecution:
    reussi: bool
    nb_reussis: int
    nb_echoues: int
    sortie: str              # sortie de pytest (tronquée)
    delai_depasse: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _compter(motif: str, texte: str) -> int:
    m = re.search(rf"(\d+) {motif}", texte)
    return int(m.group(1)) if m else 0


def executer_tests(code: str, tests: str, timeout: int = 10) -> ResultatExecution:
    """Écrit solution.py et test_solution.py dans un dossier temporaire et lance pytest.

    - processus séparé : une erreur ou un crash du code généré n'arrête pas l'agent ;
    - timeout : une boucle infinie est coupée ;
    - dossier temporaire supprimé à la fin ;
    - environnement minimal : le code généré ne voit pas tes variables (clé API...).
    """
    if "from solution import" not in tests and "import solution" not in tests:
        tests = "from solution import *\n\n" + tests

    with tempfile.TemporaryDirectory(prefix="agent_") as dossier:
        Path(dossier, "solution.py").write_text(code, encoding="utf-8")
        Path(dossier, "test_solution.py").write_text(tests, encoding="utf-8")

        env = {
            "PATH": os.environ.get("PATH", ""),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
            # pas de plugins pytest tiers (ex. langsmith) : démarrage 4x plus rapide
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
        if os.name == "nt":  # Windows a besoin de ces variables pour lancer Python
            for var in ("SYSTEMROOT", "TEMP", "TMP"):
                if var in os.environ:
                    env[var] = os.environ[var]

        commande = [sys.executable, "-m", "pytest", "-q", "--tb=short",
                    "-p", "no:cacheprovider", "test_solution.py"]
        try:
            proc = subprocess.run(commande, cwd=dossier, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace",
                                  timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return ResultatExecution(False, 0, 0,
                                     f"Délai dépassé ({timeout} s) : boucle infinie ou code trop lent.",
                                     delai_depasse=True)

    sortie = (proc.stdout + "\n" + proc.stderr).strip()
    nb_ok = _compter("passed", sortie)
    nb_ko = _compter("failed", sortie) + _compter("errors?", sortie)
    reussi = proc.returncode == 0 and nb_ok > 0
    return ResultatExecution(reussi, nb_ok, nb_ko, sortie[-4000:])
