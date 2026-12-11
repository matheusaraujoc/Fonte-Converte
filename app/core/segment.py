"""Segmentacao de imagens: separa uma folha de letras em glifos individuais.

Fluxo:
  1. Carrega e converte para tons de cinza.
  2. Binariza (Otsu) deixando tinta = True.
  3. Detecta linhas de texto por projecao horizontal.
  4. Em cada linha, rotula componentes conectados e os agrupa por
     sobreposicao horizontal (para unir pingos de 'i'/'j', acentos, etc.).
  5. Retorna os bitmaps recortados, ordenados (cima->baixo, esq->dir).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image
from scipy import ndimage


@dataclass
class DetectedGlyph:
    bitmap: np.ndarray   # bool, tinta=True, recortado na bounding box
    row: int             # indice da linha de texto
    x0: int
    y0: int
    x1: int
    y1: int
    # Posicionamento padronizado (calculado por linha), em unidades de fonte:
    #   scale: unidades de fonte por pixel do bitmap
    #   baseline_from_top: pixels (do bitmap recortado) do topo ate a linha de base
    scale: float = 0.0
    baseline_from_top: float = 0.0


def _to_gray(img: Image.Image) -> np.ndarray:
    if img.mode != "L":
        # Achata transparencia sobre branco antes de converter.
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            img = Image.alpha_composite(bg, img).convert("L")
        else:
            img = img.convert("L")
    return np.asarray(img, dtype=np.uint8)


def _otsu_threshold(gray: np.ndarray) -> int:
    hist, _ = np.histogram(gray, bins=256, range=(0, 256))
    total = gray.size
    sum_total = np.dot(np.arange(256), hist)
    sum_b = 0.0
    w_b = 0.0
    max_var = -1.0
    threshold = 127
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_total - sum_b) / w_f
        var = w_b * w_f * (m_b - m_f) ** 2
        if var > max_var:
            max_var = var
            threshold = t
    return threshold


def binarize(gray: np.ndarray, threshold: int | None = None) -> np.ndarray:
    """Retorna mascara booleana onde a tinta (parte escura) e True."""
    if threshold is None:
        threshold = _otsu_threshold(gray)
    ink = gray < threshold
    # Se a "tinta" ocupar mais da metade, a imagem e clara sobre fundo escuro: inverte.
    if ink.mean() > 0.5:
        ink = ~ink
    return ink


def _clean_mask(mask: np.ndarray, drop_small: bool = True):
    """Remove fundo/moldura (componentes grandes na borda).

    Com drop_small=True tambem descarta componentes minusculos (para PONTUAR a
    polaridade). Com drop_small=False mantem pontos pequenos (pingos de i/j,
    ponto final), removendo apenas o fundo. Retorna (mascara_limpa, componentes).
    """
    total = mask.shape[0] * mask.shape[1]
    H, W = mask.shape
    labels, n = ndimage.label(mask)
    if n == 0:
        return mask, []
    objs = ndimage.find_objects(labels)
    min_area = max(12, int(total * 0.00008))
    keep = np.zeros(n + 1, dtype=bool)
    valid = []
    for i, sl in enumerate(objs, start=1):
        if sl is None:
            continue
        ys, xs = sl
        area = int((labels[sl] == i).sum())
        bbox = (xs.stop - xs.start) * (ys.stop - ys.start)
        touch = (xs.start == 0 or ys.start == 0 or xs.stop == W or ys.stop == H)
        if area > 0.5 * total:
            continue
        if touch and area > 0.03 * total:   # fundo/moldura
            continue
        if drop_small and area < min_area:
            continue
        keep[i] = True
        valid.append({"area": area, "fill": area / max(bbox, 1)})
    return keep[labels], valid


def _ink_mask(gray: np.ndarray) -> np.ndarray:
    """Escolhe automaticamente a polaridade (tinta clara ou escura) e remove o
    fundo, lidando com casos como letras escuras dentro de blocos coloridos.
    Mantem pontos pequenos (pingos, pontuacao)."""
    t = _otsu_threshold(gray)
    best = None
    for dark in (True, False):
        mask = gray < t if dark else gray > t
        _, valid = _clean_mask(mask, drop_small=True)   # so para pontuar
        if not valid:
            continue
        n = len(valid)
        fill = float(np.median([c["fill"] for c in valid]))
        # Favorece muitos componentes "de letra" (pouco preenchidos, nao blocos).
        score = n * (1.25 - min(fill, 1.0))
        if best is None or score > best[0]:
            # mascara retornada MANTEM pontos pequenos
            best = (score, _clean_mask(mask, drop_small=False)[0])
    if best is None:
        return binarize(gray)
    return best[1]


def _remove_grid_lines(ink: np.ndarray) -> np.ndarray:
    """Remove linhas de grade longas (divisorias de celulas de uma folha-modelo).

    Uma linha de grade e um traco fino que cruza grande parte da imagem. Uma
    letra fina ('I', 'l', '1') ocupa no maximo a altura de uma linha de texto,
    nunca metade da folha, entao nunca e removida aqui.
    """
    H, W = ink.shape
    labels, n = ndimage.label(ink)
    if n == 0:
        return ink
    objs = ndimage.find_objects(labels)
    drop = np.zeros(n + 1, dtype=bool)
    vmax = max(6, int(W * 0.02))   # espessura maxima de uma barra vertical
    hmax = max(6, int(H * 0.02))   # espessura maxima de uma barra horizontal
    for i, sl in enumerate(objs, start=1):
        if sl is None:
            continue
        ys, xs = sl
        w = xs.stop - xs.start
        h = ys.stop - ys.start
        vertical = h >= 0.5 * H and w <= vmax
        horizontal = w >= 0.5 * W and h <= hmax
        if vertical or horizontal:
            drop[i] = True
    if not drop.any():
        return ink
    return np.where(drop[labels], False, ink)


def _detect_rows(ink: np.ndarray, min_gap_frac: float = 0.012) -> list[tuple[int, int]]:
    """Encontra faixas verticais com tinta (linhas de texto)."""
    row_has_ink = ink.any(axis=1)
    h = ink.shape[0]
    min_gap = max(2, int(h * min_gap_frac))
    rows: list[tuple[int, int]] = []
    start = None
    gap = 0
    for y in range(h):
        if row_has_ink[y]:
            if start is None:
                start = y
            gap = 0
        else:
            if start is not None:
                gap += 1
                if gap >= min_gap:
                    rows.append((start, y - gap + 1))
                    start = None
                    gap = 0
    if start is not None:
        rows.append((start, h))
    # Remove faixas muito finas (ruido).
    min_height = max(4, int(h * 0.02))
    return [(a, b) for a, b in rows if (b - a) >= min_height]


def _thin_bar_centers(labels: np.ndarray, n: int) -> list[float]:
    """Centros-x dos componentes do tipo barra fina e alta (candidatos a grade)."""
    if n == 0:
        return []
    out = []
    for sl in ndimage.find_objects(labels):
        if sl is None:
            continue
        ys, xs = sl
        w = xs.stop - xs.start
        h = ys.stop - ys.start
        if w <= 8 and h >= 10 and (h / max(w, 1)) >= 3.5:
            out.append((xs.start + xs.stop) / 2)
    return out


def _detect_grid_columns(bands_centers: list[list[float]], tol: float = 6.0) -> list[float]:
    """Colunas de grade: x de barra fina que aparece em 2+ linhas (alinhadas).

    Divisorias de grade sao continuas na vertical, entao reaparecem no mesmo x em
    varias faixas. 'I'/'l'/'1' reais ocorrem em um x unico de uma unica faixa.
    """
    flat = [(cx, bi) for bi, cs in enumerate(bands_centers) for cx in cs]
    grid = []
    for cx, bi in flat:
        bands_with = {bj for cj, bj in flat if abs(cj - cx) <= tol}
        if len(bands_with) >= 2:
            grid.append(cx)
    # Agrupa valores proximos em um unico representante.
    grid.sort()
    merged: list[float] = []
    for cx in grid:
        if merged and abs(cx - merged[-1]) <= tol:
            continue
        merged.append(cx)
    return merged


def _group_components(labels: np.ndarray, n: int, standalone_min: int,
                      band_h: int, grid_cols: list[float] | None = None,
                      col_offset: int = 0) -> list[tuple[int, int, int, int]]:
    """Monta cada glifo a partir de seus componentes.

    - Partes pequenas (pingos de i/j, acentos) sao anexadas a letra com a qual se
      alinham horizontalmente E estao proximas na vertical.
    - Pontos isolados perto da base (ex.: '.') viram glifos proprios.
    - Partes pequenas soltas e distantes no alto (rotulos/cabecalhos de grade,
      ruido) sao descartadas.
    - Letras normais nunca sao fundidas com as vizinhas.
    """
    if n == 0:
        return []
    slices = ndimage.find_objects(labels)
    raw = []
    for i, sl in enumerate(slices, start=1):
        if sl is None:
            continue
        ys, xs = sl
        w = xs.stop - xs.start
        h = ys.stop - ys.start
        area = int((labels[sl] == i).sum())
        raw.append({"x0": xs.start, "x1": xs.stop, "y0": ys.start,
                    "y1": ys.stop, "area": area, "w": w, "h": h})
    if not raw:
        return []

    # Larguras das letras "normais" (nao-barra), para reconhecer barras finas.
    wide = [c for c in raw if c["w"] >= 10]

    def _is_grid_bar(c):
        """Barra fina e alta que e divisoria de grade (nao letra)."""
        if not (c["w"] <= 6 and c["h"] >= 10 and (c["h"] / max(c["w"], 1)) >= 4.0):
            return False
        # Fragmento de borda: sobrepoe o x de uma letra larga (fica colado nela).
        for g in wide:
            if c["x1"] > g["x0"] and c["x0"] < g["x1"]:
                return True
        # Divisoria continua: alinhada na mesma coluna em varias linhas.
        if grid_cols:
            cx = (c["x0"] + c["x1"]) / 2 + col_offset
            if any(abs(cx - gc) <= 6 for gc in grid_cols):
                return True
        return False

    comps = [c for c in raw if not _is_grid_bar(c)]
    if not comps:
        return []

    med_h = float(np.median([c["y1"] - c["y0"] for c in comps]))
    med_a = float(np.median([c["area"] for c in comps]))
    mains, smalls = [], []
    for c in comps:
        tall = (c["y1"] - c["y0"]) >= 0.5 * med_h
        big = c["area"] >= 0.4 * med_a
        (mains if (tall or big) else smalls).append(c)
    if not mains:  # linha so de pontos/pequenos (ex.: pontuacao)
        mains, smalls = comps, []

    groups = [[m["x0"], m["x1"], m["y0"], m["y1"]] for m in sorted(mains, key=lambda c: c["x0"])]
    htol = max(2.0, 0.4 * med_h)     # tolerancia horizontal
    vtol = max(3.0, 0.9 * med_h)     # distancia vertical maxima p/ anexar
    for s in smalls:
        scx = (s["x0"] + s["x1"]) / 2
        best, bestd = None, 1e9
        for g in groups:
            if s["x1"] > g[0] and s["x0"] < g[1]:
                hd = 0.0
            else:
                hd = min(abs(s["x0"] - g[1]), abs(g[0] - s["x1"]))
            # distancia vertical ate a faixa y do main
            vd = max(0.0, g[2] - s["y1"], s["y0"] - g[3])
            if hd <= htol and vd < bestd:
                bestd, best = vd, g
        if best is not None and bestd <= vtol:
            best[0] = min(best[0], s["x0"]); best[1] = max(best[1], s["x1"])
            best[2] = min(best[2], s["y0"]); best[3] = max(best[3], s["y1"])
        else:
            # Solto: so vira glifo se for um ponto perto da base (parte de baixo
            # da faixa) com area suficiente. Senao e cabecalho/ruido -> descarta.
            cy = (s["y0"] + s["y1"]) / 2
            if s["area"] >= standalone_min and cy >= 0.45 * band_h:
                groups.append([s["x0"], s["x1"], s["y0"], s["y1"]])
    groups.sort(key=lambda g: g[0])
    return [(g[0], g[1], g[2], g[3]) for g in groups]


def _standardize_rows(results: list[DetectedGlyph], cap_height: int) -> None:
    """Padroniza a folha inteira com UMA escala global e uma base por linha.

    Usar a mesma escala em todas as letras preserva a proporcao real do desenho:
    as minusculas, que sao menores na imagem, continuam menores (altura-x correta)
    em vez de serem infladas ate a altura das maiusculas. A referencia de escala e
    a altura das letras mais altas (maiusculas/ascendentes) da folha.
    """
    if not results:
        return
    heights = np.array([g.y1 - g.y0 for g in results], dtype=float)
    # Percentil alto = altura tipica das letras altas (maiusculas/ascendentes).
    ref = float(np.percentile(heights, 82))
    if ref <= 1:
        ref = float(heights.max()) or 1.0
    scale = cap_height / ref

    by_row: dict[int, list[DetectedGlyph]] = {}
    for g in results:
        by_row.setdefault(g.row, []).append(g)

    for glyphs in by_row.values():
        bottoms = np.array([g.y1 for g in glyphs], dtype=float)
        # A maioria das letras assenta na linha de base: a mediana dos fundos.
        baseline = float(np.median(bottoms))
        for g in glyphs:
            g.scale = scale
            g.baseline_from_top = baseline - g.y0


def segment_image(
    source: str | Image.Image,
    threshold: int | None = None,
    merge_gap_frac: float = 0.004,
    min_area_frac: float = 0.00006,
    cap_height: int = 700,
) -> list[DetectedGlyph]:
    """Detecta glifos em uma folha com varias letras."""
    img = Image.open(source) if isinstance(source, str) else source
    gray = _to_gray(img)
    # Deteccao automatica de polaridade + remocao de fundo/moldura/blocos.
    ink = binarize(gray, threshold) if threshold is not None else _ink_mask(gray)
    # Remove divisorias de grade antes de detectar linhas/letras.
    ink = _remove_grid_lines(ink)

    rows = _detect_rows(ink)
    if not rows:
        return []

    total_area = ink.shape[0] * ink.shape[1]
    # Area minima para um PONTO isolado virar glifo proprio (ex.: '.'); ruido
    # menor que isso e descartado. Pingos/acentos sao anexados independentemente.
    standalone_min = max(8, int(total_area * min_area_frac))
    speck = max(2, int(total_area * 0.000006))   # ruido minusculo a remover

    # 1a passagem: limpa cada faixa (remove specks) e coleta candidatos a barra
    # de grade (barras finas) por faixa, para achar colunas de grade alinhadas.
    band_labels: list = []
    bands_centers: list[list[float]] = []
    for (ytop, ybot) in rows:
        band = ink[ytop:ybot, :]
        labels, n = ndimage.label(band)
        if n == 0:
            band_labels.append((None, 0))
            bands_centers.append([])
            continue
        sizes = ndimage.sum(np.ones_like(band), labels, index=range(1, n + 1))
        keep = np.zeros(n + 1, dtype=bool)
        for i, s in enumerate(sizes, start=1):
            if s >= speck:
                keep[i] = True
        clean = np.where(keep[labels], labels, 0)
        clabels, cn = ndimage.label(clean > 0)
        band_labels.append((clabels, cn))
        bands_centers.append(_thin_bar_centers(clabels, cn))

    grid_cols = _detect_grid_columns(bands_centers)

    # 2a passagem: agrupa componentes em glifos, ignorando barras de grade.
    results: list[DetectedGlyph] = []
    for ri, (ytop, ybot) in enumerate(rows):
        band = ink[ytop:ybot, :]
        clabels, cn = band_labels[ri]
        if cn == 0:
            continue
        groups = _group_components(clabels, cn, standalone_min, band.shape[0],
                                   grid_cols=grid_cols, col_offset=0)

        for (gx0, gx1, gy0, gy1) in groups:
            crop = band[gy0:gy1, gx0:gx1].copy()
            if not crop.any():
                continue
            results.append(
                DetectedGlyph(
                    bitmap=crop,
                    row=ri,
                    x0=gx0,
                    y0=ytop + gy0,
                    x1=gx1,
                    y1=ytop + gy1,
                )
            )
    _standardize_rows(results, cap_height)
    return results


def load_gray(source: str | Image.Image) -> np.ndarray:
    """Carrega a imagem em tons de cinza (array uint8)."""
    img = Image.open(source) if isinstance(source, str) else source
    return _to_gray(img)


def glyph_from_region(gray: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> np.ndarray | None:
    """Extrai o glifo de uma regiao marcada manualmente.

    A polaridade e deduzida pela borda do recorte (o que estiver na borda e o
    fundo), funcionando para letra escura em bloco claro, clara em fundo escuro, etc.
    """
    x0, x1 = sorted((max(0, x0), min(gray.shape[1], x1)))
    y0, y1 = sorted((max(0, y0), min(gray.shape[0], y1)))
    sub = gray[y0:y1, x0:x1]
    if sub.size == 0 or sub.shape[0] < 2 or sub.shape[1] < 2:
        return None
    t = _otsu_threshold(sub)
    border = np.concatenate([sub[0, :], sub[-1, :], sub[:, 0], sub[:, -1]])
    bg_bright = float(np.median(border)) >= t
    ink = sub < t if bg_bright else sub > t
    if not ink.any():
        return None
    ys, xs = np.where(ink)
    return ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def glyph_region_full(gray: np.ndarray, x0: int, y0: int, x1: int, y1: int):
    """Como glyph_from_region, mas tambem devolve a bounding box absoluta ajustada.

    Retorna (bitmap, ax0, ay0, ax1, ay1) onde o recorte e feito justo em torno da
    tinta encontrada dentro da regiao marcada. Util para padronizar a altura/base
    das letras marcadas manualmente junto com as detectadas automaticamente.
    """
    x0, x1 = sorted((max(0, x0), min(gray.shape[1], x1)))
    y0, y1 = sorted((max(0, y0), min(gray.shape[0], y1)))
    sub = gray[y0:y1, x0:x1]
    if sub.size == 0 or sub.shape[0] < 2 or sub.shape[1] < 2:
        return None
    t = _otsu_threshold(sub)
    border = np.concatenate([sub[0, :], sub[-1, :], sub[:, 0], sub[:, -1]])
    bg_bright = float(np.median(border)) >= t
    ink = sub < t if bg_bright else sub > t
    if not ink.any():
        return None
    ys, xs = np.where(ink)
    ry0, ry1 = int(ys.min()), int(ys.max()) + 1
    rx0, rx1 = int(xs.min()), int(xs.max()) + 1
    crop = ink[ry0:ry1, rx0:rx1].copy()
    return crop, x0 + rx0, y0 + ry0, x0 + rx1, y0 + ry1


def cluster_rows(items: list, cap_height: int = 700) -> None:
    """Atribui `row` a uma lista de DetectedGlyph pela posicao vertical e padroniza.

    Agrupa por sobreposicao vertical (linhas de texto) e chama _standardize_rows,
    dando escala/base consistentes a letras marcadas manualmente.
    """
    if not items:
        return
    order = sorted(items, key=lambda g: (g.y0 + g.y1) / 2)
    med_h = float(np.median([g.y1 - g.y0 for g in order])) or 1.0
    row = 0
    cur_bottom = None
    for g in order:
        cy = (g.y0 + g.y1) / 2
        if cur_bottom is not None and cy > cur_bottom + 0.6 * med_h:
            row += 1
            cur_bottom = None
        g.row = row
        cur_bottom = g.y1 if cur_bottom is None else max(cur_bottom, g.y1)
    _standardize_rows(items, cap_height)


def load_single_glyph(source: str | Image.Image, threshold: int | None = None) -> np.ndarray | None:
    """Carrega uma imagem de UMA letra e retorna o bitmap recortado (tinta=True)."""
    img = Image.open(source) if isinstance(source, str) else source
    gray = _to_gray(img)
    ink = binarize(gray, threshold) if threshold is not None else _ink_mask(gray)
    if not ink.any():
        return None
    ys, xs = np.where(ink)
    return ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
