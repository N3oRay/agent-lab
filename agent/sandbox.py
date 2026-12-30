"""Exécute les tests du code généré, isolé par bubblewrap."""
import os
import re
import resource
import shutil
import subprocess
import sys
from pathlib import Path


def _limites():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))        # 1 Go de RAM
    resource.setrlimit(resource.RLIMIT_FSIZE, (10 << 20, 10 << 20))   # 10 Mo par fichier


def tester(dossier: Path, delai: int = 60, isoler: bool = True) -> tuple[bool, str]:
    dossier = dossier.resolve()
    pytest = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "test_solution.py"]
    if isoler:
        if not shutil.which("bwrap"):
            raise RuntimeError("bubblewrap absent : sudo apt install bubblewrap")
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv",
               "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev",
               "--tmpfs", "/tmp"]
        for d in ("/bin", "/lib", "/lib64"):
            cmd += ["--ro-bind-try", d, d]
        for d in {sys.prefix, sys.base_prefix}:  # environnement virtuel éventuel
            cmd += ["--ro-bind", d, d]
        test = str(dossier / "test_solution.py")
        cmd += ["--bind", str(dossier), str(dossier),
                "--ro-bind", test, test,          # le test n'est pas modifiable
                "--chdir", str(dossier), sys.executable] + pytest
    else:
        cmd = [sys.executable] + pytest

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        p = subprocess.run(cmd, cwd=dossier, env=env, capture_output=True,
                           text=True, timeout=delai, preexec_fn=_limites)
    except subprocess.TimeoutExpired:
        return False, f"Délai de {delai} s dépassé"
    sortie = (p.stdout + p.stderr)[-3000:]
    # Un code de retour 0 sans test réussi (ex. sortie forcée) ne compte pas.
    return p.returncode == 0 and bool(re.search(r"\d+ passed", sortie)), sortie
