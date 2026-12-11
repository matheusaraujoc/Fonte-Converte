"""Compila o FonteConverte em um executavel (PyInstaller) e gera o instalador (Inno Setup).

Uso (a partir da raiz do projeto, com a venv ativada):
    python build/build.py            # compila o .exe
    python build/build.py --installer  # compila e gera o instalador
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_NAME = "FonteConverte"
VERSION = "1.0.0"

INNO_CANDIDATES = [
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"),
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
]


def run(cmd: list[str]) -> None:
    print(">>", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)


def build_exe() -> None:
    for d in ("build/_work", "dist"):
        p = os.path.join(ROOT, d)
        if os.path.exists(p):
            shutil.rmtree(p, ignore_errors=True)

    sep = ";"  # separador de --add-data no Windows
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME,
        "--icon", os.path.join(ROOT, "assets", "icon.ico"),
        "--distpath", os.path.join(ROOT, "dist"),
        "--workpath", os.path.join(ROOT, "build", "_work"),
        "--specpath", os.path.join(ROOT, "build"),
        f"--add-data={os.path.join(ROOT, 'assets')}{sep}assets",
        "--collect-submodules", "scipy",
        "--collect-data", "scipy",
        os.path.join(ROOT, "run.py"),
    ]
    run(cmd)
    print("\nExecutavel em:", os.path.join(ROOT, "dist", APP_NAME, APP_NAME + ".exe"))


def find_iscc() -> str | None:
    for c in INNO_CANDIDATES:
        if os.path.exists(c):
            return c
    found = shutil.which("iscc")
    return found


def build_installer() -> None:
    iscc = find_iscc()
    if not iscc:
        print("ISCC.exe (Inno Setup) nao encontrado. Pulei o instalador.")
        return
    iss = os.path.join(ROOT, "build", "installer.iss")
    run([iscc, f"/DMyAppVersion={VERSION}", iss])
    print("\nInstalador em:", os.path.join(ROOT, "installer"))


if __name__ == "__main__":
    build_exe()
    if "--installer" in sys.argv:
        build_installer()
