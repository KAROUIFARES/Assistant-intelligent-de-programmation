"""Variante du bac à sable avec Docker (optionnelle, plus sûre).

Prérequis : Docker Desktop, puis une seule fois :
    docker build -t sandbox-python -f Dockerfile.sandbox .
Pour l'activer, dans nodes.py remplacer
    from .sandbox import executer_tests
par
    from .sandbox_docker import executer_tests
"""
import subprocess
import tempfile
from pathlib import Path

from .sandbox import ResultatExecution, _compter

IMAGE = "sandbox-python"


def executer_tests(code: str, tests: str, timeout: int = 10) -> ResultatExecution:
    if "from solution import" not in tests and "import solution" not in tests:
        tests = "from solution import *\n\n" + tests

    with tempfile.TemporaryDirectory(prefix="agent_") as dossier:
        Path(dossier, "solution.py").write_text(code, encoding="utf-8")
        Path(dossier, "test_solution.py").write_text(tests, encoding="utf-8")
        commande = [
            "docker", "run", "--rm",
            "--network", "none",            # pas d'accès Internet
            "--memory", "256m",             # mémoire limitée
            "--cpus", "1",
            "--pids-limit", "64",           # pas de "fork bomb"
            "--read-only", "--tmpfs", "/tmp",
            "-v", f"{dossier}:/work:ro",    # le code est monté en lecture seule
            "-w", "/work",
            IMAGE,
            "python", "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider",
            "test_solution.py",
        ]
        try:
            proc = subprocess.run(commande, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  timeout=timeout + 15)  # + temps de démarrage du conteneur
        except subprocess.TimeoutExpired:
            return ResultatExecution(False, 0, 0, f"Délai dépassé ({timeout} s).", delai_depasse=True)

    sortie = (proc.stdout + "\n" + proc.stderr).strip()
    nb_ok = _compter("passed", sortie)
    nb_ko = _compter("failed", sortie) + _compter("errors?", sortie)
    return ResultatExecution(proc.returncode == 0 and nb_ok > 0, nb_ok, nb_ko, sortie[-4000:])
