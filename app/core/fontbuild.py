"""Construcao do arquivo de fonte (TTF/OTF/WOFF) a partir do projeto.

Estrategia de metricas:
  - Cada glifo e escalado uniformemente (mantendo proporcao).
  - A posicao vertical (base e altura de referencia) vem do glifo, se definida
    explicitamente (ex.: desenhado sobre guias), ou de uma heuristica por classe
    de caractere (maiuscula, altura-x, ascendente, descendente).
"""
from __future__ import annotations

from dataclasses import dataclass

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from .model import FontProject, Glyph
from .trace import trace_bitmap

# Orientacao: potrace devolve y para baixo; invertemos para o espaco da fonte.
FLIP_Y = True

ASCENDERS = set("bdfhklti")
DESCENDERS = set("gjpqy")
XHEIGHT = set("acemnorsuvwxzçãõáéíóúâêôàäëïöü")

# acentuadas maiusculas e pontuacao tratadas como altura de capitular.


@dataclass
class _Placement:
    scale: float          # unidades de fonte por pixel (original)
    baseline_from_top: float  # pixels (original) do topo ate a linha de base


def _char_class(ch: str) -> str:
    low = ch.lower()
    if ch.isdigit():
        return "cap"
    if low in DESCENDERS:
        return "desc"
    if low != ch and ch.isupper() or ch.isupper():
        return "cap"
    if low in ASCENDERS:
        return "asc"
    if low in XHEIGHT:
        return "xheight"
    if ch.isalpha():
        return "cap"
    return "cap"


def _placement_for(glyph: Glyph, metrics) -> _Placement:
    h = glyph.height
    if h == 0:
        return _Placement(1.0, 0.0)
    hs = glyph.height_scale if glyph.height_scale else 1.0
    if glyph.explicit_scale is not None and glyph.explicit_baseline_from_top is not None:
        baseline = glyph.explicit_baseline_from_top + glyph.baseline_shift * h
        return _Placement(scale=glyph.explicit_scale * hs, baseline_from_top=baseline)
    cls = _char_class(glyph.char)
    cap = metrics.cap_height
    xh = metrics.x_height
    desc = abs(metrics.descender)

    if cls == "cap":
        target = cap
        baseline = h  # base no fundo do bitmap
    elif cls == "asc":
        target = cap
        baseline = h
    elif cls == "xheight":
        target = xh
        baseline = h
    else:  # desc: parte acima (altura-x) e parte abaixo (descendente) da base
        target = xh + desc
        # supoe ~30% da altura abaixo da linha de base
        baseline = h * (xh / (xh + desc))

    scale = (target / h) * hs
    # ajuste fino manual do usuario
    baseline += glyph.baseline_shift * h
    return _Placement(scale=scale, baseline_from_top=baseline)


def _emit_contours(pen, contours, eff_scale, lsb, baseline_top, trace_scale):
    """Desenha os contornos (coord. do bitmap ampliado) no `pen` da fonte."""
    def fx(x):
        return lsb + (x / trace_scale) * eff_scale

    def fy(y):
        yo = y / trace_scale
        v = (baseline_top - yo) if FLIP_Y else yo
        return v * eff_scale

    for contour in contours:
        for cmd in contour:
            kind = cmd[0]
            if kind == "move":
                pen.moveTo((fx(cmd[1][0]), fy(cmd[1][1])))
            elif kind == "line":
                pen.lineTo((fx(cmd[1][0]), fy(cmd[1][1])))
            elif kind == "cubic":
                pen.curveTo(
                    (fx(cmd[1][0]), fy(cmd[1][1])),
                    (fx(cmd[2][0]), fy(cmd[2][1])),
                    (fx(cmd[3][0]), fy(cmd[3][1])),
                )
        pen.closePath()


def glyph_name(ch: str) -> str:
    if ch == " ":
        return "space"
    if ch.isalnum() and ord(ch) < 128:
        return ch if ch.isalpha() else ("digit" + ch)
    return "uni%04X" % ord(ch)


@dataclass
class _BuiltGlyph:
    name: str
    char: str
    contours: list
    trace_scale: float
    placement: _Placement
    advance: int
    lsb: int


def _prepare_glyphs(project: FontProject) -> list[_BuiltGlyph]:
    m = project.metrics
    built: list[_BuiltGlyph] = []
    for ch in sorted(project.glyphs.keys()):
        g = project.glyphs[ch]
        if g.is_blank:
            continue
        contours, tscale = trace_bitmap(g.bitmap)
        if not contours:
            continue
        pl = _placement_for(g, m)
        width_units = g.width * pl.scale
        lsb = m.default_side_bearing
        advance = int(round(lsb * 2 + width_units + m.letter_spacing))
        built.append(
            _BuiltGlyph(
                name=glyph_name(ch),
                char=ch,
                contours=contours,
                trace_scale=tscale,
                placement=pl,
                advance=max(advance, 1),
                lsb=lsb,
            )
        )
    return built


def _apply_fallbacks(cmap: dict, char_to_name: dict, project: FontProject) -> None:
    """Preenche caracteres faltantes reaproveitando glifos existentes (so no cmap).

    - case_fallback: se so existe a maiuscula, a minuscula a reutiliza (e vice-versa).
    - accent_fallback: letras acentuadas usam o glifo da letra base.
    """
    import unicodedata

    def ensure(ch: str, name: str):
        cp = ord(ch)
        if cp not in cmap:
            cmap[cp] = name

    if project.case_fallback:
        for ch, name in list(char_to_name.items()):
            if ch.isalpha() and len(ch) == 1:
                if ch.isupper() and ch.lower() not in char_to_name:
                    ensure(ch.lower(), name)
                elif ch.islower() and ch.upper() not in char_to_name:
                    ensure(ch.upper(), name)

    if project.accent_fallback:
        # Varre um conjunto amplo de acentuadas comuns e mapeia para a base.
        from ..core import charset
        candidates = (charset.PT_EXTRA + charset.PT_EXTRA_LOWER +
                      list("ÀÁÂÃÄÅÇÈÉÊËÌÍÎÏÑÒÓÔÕÖÙÚÛÜÝ"
                           "àáâãäåçèéêëìíîïñòóôõöùúûüýÿ"))
        for ch in candidates:
            if ord(ch) in cmap:
                continue
            base = unicodedata.normalize("NFD", ch)[0]
            # procura a base na mesma caixa; senao, usa fallback de caixa
            name = char_to_name.get(base)
            if not name and project.case_fallback:
                name = char_to_name.get(base.swapcase())
            if name:
                cmap[ord(ch)] = name


def _build_common(project: FontProject, is_ttf: bool):
    m = project.metrics
    built = _prepare_glyphs(project)

    glyph_order = [".notdef", "space"] + [b.name for b in built]
    # Evita nomes duplicados.
    seen = set()
    glyph_order = [g for g in glyph_order if not (g in seen or seen.add(g))]

    fb = FontBuilder(m.upm, isTTF=is_ttf)
    fb.setupGlyphOrder(glyph_order)

    cmap = {0x20: "space"}
    char_to_name = {b.char: b.name for b in built}
    for b in built:
        cmap[ord(b.char)] = b.name
    _apply_fallbacks(cmap, char_to_name, project)
    fb.setupCharacterMap(cmap)

    advances = {".notdef": m.space_width, "space": m.space_width}
    glyphs = {}

    # .notdef e space: vazios
    if is_ttf:
        glyphs[".notdef"] = TTGlyphPen(None).glyph()
        glyphs["space"] = TTGlyphPen(None).glyph()
    else:
        glyphs[".notdef"] = T2CharStringPen(m.space_width, None).getCharString()
        glyphs["space"] = T2CharStringPen(m.space_width, None).getCharString()

    hmetrics = {".notdef": (m.space_width, 0), "space": (m.space_width, 0)}

    for b in built:
        eff_scale = b.placement.scale
        if is_ttf:
            tt = TTGlyphPen(None)
            pen = Cu2QuPen(tt, max_err=1.0, reverse_direction=False)
            _emit_contours(pen, b.contours, eff_scale, b.lsb,
                           b.placement.baseline_from_top, b.trace_scale)
            glyphs[b.name] = tt.glyph()
        else:
            t2 = T2CharStringPen(b.advance, None)
            _emit_contours(t2, b.contours, eff_scale, b.lsb,
                           b.placement.baseline_from_top, b.trace_scale)
            glyphs[b.name] = t2.getCharString()
        hmetrics[b.name] = (b.advance, b.lsb)

    return fb, glyphs, hmetrics, m


def _setup_tables(fb, glyphs, hmetrics, m, project, is_ttf):
    if is_ttf:
        fb.setupGlyf(glyphs)
    else:
        fb.setupCFF(
            project.family,
            {"FullName": f"{project.family} {project.style}"},
            glyphs,
            {},
        )
    fb.setupHorizontalMetrics(hmetrics)
    fb.setupHorizontalHeader(ascent=m.ascender, descent=m.descender)

    family = project.family
    style = project.style
    ps_name = f"{family}-{style}".replace(" ", "")
    name_strings = {
        "familyName": family,
        "styleName": style,
        "uniqueFontIdentifier": f"FonteConverte;{ps_name}",
        "fullName": f"{family} {style}",
        "psName": ps_name,
        "version": "Version 1.000",
        "designer": "Matheus Araújo",
        "manufacturer": "Matheus Araújo",
        "copyright": "Criado com FonteConverte — Desenvolvido por Matheus Araújo",
    }
    fb.setupNameTable(name_strings)

    # fsSelection: bit6 REGULAR (obrigatorio p/ o Word reconhecer o estilo) +
    # bit7 USE_TYPO_METRICS (usa as metricas tipograficas no entrelinhamento).
    REGULAR = 0x40
    USE_TYPO_METRICS = 0x80
    fs_selection = REGULAR | USE_TYPO_METRICS

    fb.setupOS2(
        version=4,
        usWeightClass=400,
        usWidthClass=5,
        fsType=0,                 # instalacao/edicao livres
        achVendID="FCNV",         # 4 caracteres (obrigatorio)
        fsSelection=fs_selection,
        # Intervalos Unicode: Basic Latin + Latin-1 Supplement + Latin Extended-A.
        ulUnicodeRange1=(1 << 0) | (1 << 1) | (1 << 2),
        # Paginas de codigo: 1252 (Latin-1 Ocidental) e 1250 (Latin-2). SEM isto
        # o Word nao considera a fonte utilizavel e cai na fonte padrao.
        ulCodePageRange1=(1 << 0) | (1 << 1),
        sTypoAscender=m.ascender,
        sTypoDescender=m.descender,
        sTypoLineGap=0,
        usWinAscent=m.ascender,
        usWinDescent=abs(m.descender),
        sxHeight=m.x_height,
        sCapHeight=m.cap_height,
    )
    if is_ttf:
        fb.setupPost()
    else:
        fb.setupPost()
    fb.setupDummyDSIG()


def build_font(project: FontProject, output_path: str, flavor: str = "ttf") -> str:
    """Gera o arquivo de fonte. flavor: 'ttf', 'otf' ou 'woff'."""
    flavor = flavor.lower()
    is_ttf = flavor in ("ttf", "woff")
    fb, glyphs, hmetrics, m = _build_common(project, is_ttf)
    _setup_tables(fb, glyphs, hmetrics, m, project, is_ttf)

    if flavor == "woff":
        fb.font.flavor = "woff"
    fb.save(output_path)
    return output_path
