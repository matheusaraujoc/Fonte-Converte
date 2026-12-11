"""Modelo de dados do projeto de fonte."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class Glyph:
    """Um glifo: o caractere ao qual pertence e seu bitmap (True = tinta)."""

    char: str
    bitmap: np.ndarray  # dtype=bool, shape (h, w)
    # Deslocamento vertical manual, em fracao da altura do bitmap (ajuste fino).
    baseline_shift: float = 0.0
    # Multiplicador manual de altura do glifo (1.0 = automatico).
    height_scale: float = 1.0
    # Largura de avanco extra (em unidades de em), para kerning simples por glifo.
    side_bearing_scale: float = 1.0
    # Posicionamento explicito (usado por letras desenhadas sobre guias).
    # Quando definido, sobrepoe a heuristica por classe de caractere.
    #   explicit_scale: unidades de fonte por pixel do bitmap
    #   explicit_baseline_from_top: pixels do topo do bitmap ate a linha de base
    explicit_scale: float | None = None
    explicit_baseline_from_top: float | None = None

    @property
    def is_blank(self) -> bool:
        return self.bitmap is None or not self.bitmap.any()

    @property
    def width(self) -> int:
        return 0 if self.bitmap is None else self.bitmap.shape[1]

    @property
    def height(self) -> int:
        return 0 if self.bitmap is None else self.bitmap.shape[0]


@dataclass
class FontMetrics:
    """Metricas globais da fonte, em unidades de em (UPM)."""

    upm: int = 1000
    ascender: int = 800
    descender: int = -200
    cap_height: int = 700
    x_height: int = 500
    default_side_bearing: int = 60   # espaco lateral padrao de cada glifo
    letter_spacing: int = 0          # espacamento adicional global
    space_width: int = 300           # largura do caractere de espaco


@dataclass
class FontProject:
    """Projeto completo: metadados + glifos."""

    family: str = "Minha Fonte"
    style: str = "Regular"
    glyphs: dict[str, Glyph] = field(default_factory=dict)
    metrics: FontMetrics = field(default_factory=FontMetrics)
    # Reaproveitamento de glifos (feito no cmap, sem novos contornos):
    case_fallback: bool = True     # maiuscula serve de minuscula e vice-versa
    accent_fallback: bool = True   # acentuadas usam a letra base (á usa 'a')

    def set_glyph(self, char: str, bitmap: np.ndarray) -> None:
        if not char:
            return
        self.glyphs[char] = Glyph(char=char, bitmap=bitmap)

    def remove_glyph(self, char: str) -> None:
        self.glyphs.pop(char, None)

    @property
    def assigned_chars(self) -> list[str]:
        return sorted(c for c, g in self.glyphs.items() if not g.is_blank)

    def count(self) -> int:
        return len([c for c, g in self.glyphs.items() if not g.is_blank])
