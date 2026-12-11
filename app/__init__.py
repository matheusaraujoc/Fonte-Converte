"""FonteConverte - converte imagens de letras desenhadas em fontes TTF/OTF/WOFF."""
import os
import sys

__version__ = "1.0.0"
APP_NAME = "FonteConverte"


def resource_path(*parts: str) -> str:
    """Caminho de um recurso, funcionando tanto em dev quanto empacotado (PyInstaller)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, *parts)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, *parts)
