"""Vetorizacao de bitmaps em contornos Bezier usando o potrace (potracer).

As coordenadas retornadas estao no espaco de pixels do bitmap, com y para baixo.
O construtor da fonte (fontbuild) faz a inversao de y e a escala.
"""
from __future__ import annotations

import numpy as np

# Cada contorno e uma lista de comandos:
#   ("move", (x, y))
#   ("line", (x, y))
#   ("cubic", (c1x, c1y), (c2x, c2y), (x, y))
# O fechamento do contorno e implicito.
Contour = list


def _smooth_upscale(bitmap: np.ndarray, target: int = 680) -> tuple[np.ndarray, float]:
    """Reamostra o bitmap com anti-aliasing + desfoque forte e arredondamento.

    As imagens de origem sao de baixa resolucao, entao a borda tracada fica
    ondulada (segue o grao dos pixels). Ampliamos, aplicamos um desfoque
    passa-baixa proporcional ao degrau de pixel (que ARREDONDA as ondulacoes) e
    um fechamento morfologico leve, deixando o contorno 'lisinho' sem apagar
    detalhes pequenos (pingos de i/j, pontos). Retorna (mascara, escala).
    """
    from PIL import Image, ImageFilter

    h, w = bitmap.shape
    m = max(h, w)
    if m == 0:
        return bitmap, 1.0
    factor = min(max(1.0, target / m), 28.0)
    nh = max(1, int(round(h * factor)))
    nw = max(1, int(round(w * factor)))

    img = Image.fromarray((bitmap.astype(np.uint8) * 255), mode="L")
    # Interpolacao suave (LANCZOS) gera tons de cinza nas bordas (anti-alias).
    img = img.resize((nw, nh), Image.LANCZOS)
    # Desfoque proporcional ao degrau de pixel: arredonda as ondulacoes da borda.
    radius = max(1.0, factor * 1.0)
    img = img.filter(ImageFilter.GaussianBlur(radius))
    # Suavizacao extra do contorno (mediana) remove dentes residuais.
    img = img.filter(ImageFilter.MedianFilter(3))
    arr = np.asarray(img) >= 128
    return arr, nh / h


# Cache de resultados do traçado. A vetorizacao em Python puro (potracer) e o
# gargalo da exportacao/preview; como o mesmo bitmap e traçado varias vezes
# (preview a cada ajuste, depois exportacao em TTF/OTF/WOFF), guardamos o
# resultado por conteudo do bitmap. Limite simples para nao crescer sem fim.
_TRACE_CACHE: dict[tuple, tuple[list, float]] = {}
_TRACE_CACHE_MAX = 512


def _cache_key(bitmap: np.ndarray, turdsize, alphamax, opttolerance):
    return (bitmap.shape, bitmap.tobytes(), turdsize, round(alphamax, 4), round(opttolerance, 4))


def trace_bitmap(
    bitmap: np.ndarray,
    turdsize: int = 2,
    alphamax: float = 1.334,
    opttolerance: float = 2.0,
) -> tuple[list[Contour], float]:
    """Vetoriza `bitmap` (bool, tinta=True).

    Retorna (contornos, escala_usada). A escala indica quantos pixels do
    bitmap ampliado correspondem a 1 pixel do bitmap original.
    """
    from potrace import Bitmap  # import tardio: pesa menos no startup

    if bitmap is None or not bitmap.any():
        return [], 1.0

    key = _cache_key(bitmap, turdsize, alphamax, opttolerance)
    cached = _TRACE_CACHE.get(key)
    if cached is not None:
        return cached

    big, scale = _smooth_upscale(bitmap)
    if not big.any():
        return [], 1.0

    # O potracer preenche os pixels False (convencao PBM); invertemos a tinta.
    bmp = Bitmap(np.logical_not(big))
    path = bmp.trace(
        turdsize=turdsize,
        alphamax=alphamax,
        opticurve=True,
        opttolerance=opttolerance,
    )

    contours: list[Contour] = []
    for curve in path:
        sp = curve.start_point
        contour: Contour = [("move", (sp.x, sp.y))]
        for seg in curve.segments:
            end = seg.end_point
            if seg.is_corner:
                c = seg.c
                contour.append(("line", (c.x, c.y)))
                contour.append(("line", (end.x, end.y)))
            else:
                c1 = seg.c1
                c2 = seg.c2
                contour.append(("cubic", (c1.x, c1.y), (c2.x, c2.y), (end.x, end.y)))
        contours.append(contour)

    if len(_TRACE_CACHE) >= _TRACE_CACHE_MAX:
        _TRACE_CACHE.clear()
    _TRACE_CACHE[key] = (contours, scale)
    return contours, scale
