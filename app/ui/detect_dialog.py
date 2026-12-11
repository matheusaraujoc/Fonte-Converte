"""Dialogo 'Confira suas letras': associa os glifos detectados a caracteres.

O conteudo e dimensionado para caber na tela sem barras de rolagem: o tamanho
das miniaturas e calculado a partir do numero de linhas e da largura disponivel.
"""
from __future__ import annotations

from collections import defaultdict

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QWidget,
)

from .. import theme
from ..core import charset
from ..core.segment import DetectedGlyph
from . import icons
from .imageutil import bitmap_to_pixmap


class _RowWidget(QFrame):
    def __init__(self, index: int, glyphs: list[DetectedGlyph], thumb: int, on_change):
        super().__init__()
        self.setObjectName("Card")
        self.glyphs = glyphs
        self._thumbs: list[QLabel] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(6)

        top = QHBoxLayout()
        num = QLabel(str(index + 1))
        num.setStyleSheet(f"color:{theme.ACCENT_HOVER}; font-weight:700;")
        num.setFixedWidth(16)
        top.addWidget(num)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(f"Linha {index + 1}")
        self.edit.textChanged.connect(lambda: (self._refresh(), on_change()))
        top.addWidget(self.edit, 1)
        self.count = QLabel(f"0 / {len(glyphs)}")
        self.count.setObjectName("Dim")
        top.addWidget(self.count)
        lay.addLayout(top)

        strip = QHBoxLayout()
        strip.setSpacing(4)
        for g in glyphs:
            cell = QVBoxLayout()
            cell.setSpacing(1)
            cell.setContentsMargins(0, 0, 0, 0)
            pic = QLabel()
            pic.setPixmap(bitmap_to_pixmap(g.bitmap, thumb - 4, ink=(20, 20, 20)))
            pic.setStyleSheet("background:white; border-radius:4px;")
            pic.setFixedSize(thumb, thumb)
            pic.setAlignment(Qt.AlignCenter)
            lab = QLabel("·")
            lab.setAlignment(Qt.AlignCenter)
            lab.setObjectName("Dim")
            self._thumbs.append(lab)
            cell.addWidget(pic)
            cell.addWidget(lab)
            w = QWidget()
            w.setLayout(cell)
            strip.addWidget(w)
        strip.addStretch(1)
        lay.addLayout(strip)

    def chars(self) -> list[str]:
        return [c for c in self.edit.text() if not c.isspace()]

    def _refresh(self):
        chars = self.chars()
        self.count.setText(f"{len(chars)} / {len(self.glyphs)}")
        for i, lab in enumerate(self._thumbs):
            if i < len(chars):
                lab.setText(chars[i])
                lab.setStyleSheet("color:white; font-weight:700;")
            else:
                lab.setText("·")
                lab.setStyleSheet(f"color:{theme.TEXT_DIM};")

    def set_text(self, text: str):
        self.edit.setText(text)


class DetectDialog(QDialog):
    def __init__(self, detected: list[DetectedGlyph], parent=None, source=None):
        super().__init__(parent)
        self.setWindowTitle("Confira suas letras")
        self.setStyleSheet(theme.build_stylesheet())
        self.detected = detected
        self.source = source
        self.result_map: dict[str, object] = {}
        self._as_single_flag = False
        self._manual_flag = False
        self._edit_flag = False
        self._edit_initial: list = []

        by_row: dict[int, list[DetectedGlyph]] = defaultdict(list)
        for g in detected:
            by_row[g.row].append(g)
        for r in by_row:
            by_row[r].sort(key=lambda g: g.x0)
        ordered_rows = [by_row[r] for r in sorted(by_row)]
        n_rows = len(ordered_rows)
        max_in_row = max((len(r) for r in ordered_rows), default=1)

        # ----- dimensionamento para caber na tela sem rolagem -----
        screen = QApplication.primaryScreen().availableGeometry()
        max_w = min(1120, screen.width() - 80)
        max_h = screen.height() - 120
        chrome_h = 250          # cabecalho + chips + rodape (aprox.)
        row_overhead = 66       # line edit + rotulo + margens de cada linha
        gap = 10
        budget_h = max_h - chrome_h - (n_rows - 1) * gap
        h_limit = max(24, budget_h // max(n_rows, 1) - row_overhead)
        w_limit = max(24, (max_w - 80) // max(max_in_row, 1) - 6)
        thumb = int(max(26, min(60, h_limit, w_limit)))

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 16)
        root.setSpacing(10)

        title = QLabel("Confira suas letras")
        title.setObjectName("Title")
        root.addWidget(title)

        info = QLabel(f"{len(detected)} letras encontradas · {n_rows} linhas")
        info.setStyleSheet("font-weight:700;")
        root.addWidget(info)
        hint = QLabel("Digite cada linha como está escrita, sem os espaços. "
                      "Deixe uma linha vazia para pulá-la.")
        hint.setObjectName("Dim")
        hint.setWordWrap(True)
        root.addWidget(hint)

        chips = QHBoxLayout()
        chips.setSpacing(8)
        auto = QPushButton("Preencher automaticamente")
        auto.setIcon(icons.icon("sparkle", theme.TEXT, 16))
        auto.clicked.connect(self._autofill)
        chips.addWidget(auto)
        for label, seq in (("A–Z", charset.UPPER), ("a–z", charset.LOWER),
                           ("0–9", charset.DIGITS)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, s=seq: self._fill_class(s))
            chips.addWidget(b)
        chips.addStretch(1)
        root.addLayout(chips)

        rows_box = QVBoxLayout()
        rows_box.setSpacing(gap)
        self.rows = []
        for i, glyphs in enumerate(ordered_rows):
            rw = _RowWidget(i, glyphs, thumb, self._update_count)
            self.rows.append(rw)
            rows_box.addWidget(rw)
        rows_box.addStretch(1)
        root.addLayout(rows_box, 1)

        foot = QHBoxLayout()
        if source is not None:
            fix = QPushButton("Corrigir seleção (uma letra)")
            fix.setObjectName("Link")
            fix.setCursor(Qt.PointingHandCursor)
            fix.setIcon(icons.icon("pencil", theme.ACCENT_HOVER, 15))
            fix.setToolTip("Abre a imagem com as letras já marcadas para você "
                           "corrigir apenas as que ficaram erradas.")
            fix.clicked.connect(self._edit_selection)
            foot.addWidget(fix)
        manual = QPushButton("Marcar do zero")
        manual.setObjectName("Link")
        manual.setCursor(Qt.PointingHandCursor)
        manual.setIcon(icons.icon("sliders", theme.ACCENT_HOVER, 15))
        manual.clicked.connect(self._go_manual)
        foot.addWidget(manual)
        single = QPushButton("Importar como imagem única")
        single.setObjectName("Link")
        single.setCursor(Qt.PointingHandCursor)
        single.clicked.connect(self._as_single)
        foot.addWidget(single)
        foot.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        self.create_btn = QPushButton("Criar 0 letras")
        self.create_btn.setObjectName("Accent")
        self.create_btn.setIcon(icons.icon("check", "white", 16))
        self.create_btn.clicked.connect(self._accept)
        foot.addWidget(self.create_btn)
        root.addLayout(foot)

        # Ajusta o tamanho ao conteudo, limitado a tela.
        self.adjustSize()
        w = min(max(self.sizeHint().width(), 720), max_w)
        h = min(self.sizeHint().height(), max_h)
        self.resize(w, h)
        self.setMaximumSize(max_w, max_h)

    def _autofill(self):
        seq = charset.DEFAULT_ORDER
        idx = 0
        for rw in self.rows:
            n = len(rw.glyphs)
            rw.set_text("".join(seq[idx:idx + n]))
            idx += n
        self._update_count()

    def _fill_class(self, seq):
        idx = 0
        for rw in self.rows:
            if rw.chars():
                continue
            n = len(rw.glyphs)
            rw.set_text("".join(seq[idx:idx + n]))
            idx += n
            if idx >= len(seq):
                break
        self._update_count()

    def _update_count(self):
        total = sum(min(len(rw.chars()), len(rw.glyphs)) for rw in self.rows)
        self.create_btn.setText(f"Criar {total} letra" + ("s" if total != 1 else ""))

    def _as_single(self):
        self._as_single_flag = True
        self.accept()

    def _go_manual(self):
        self._manual_flag = True
        self.accept()

    def _edit_selection(self):
        """Abre o editor de marcacao ja com as deteccoes atuais, para corrigir
        letras individuais sem refazer tudo."""
        initial = []
        for rw in self.rows:
            chars = rw.chars()
            for i, g in enumerate(rw.glyphs):
                ch = chars[i] if i < len(chars) else ""
                rect = QRect(g.x0, g.y0, g.x1 - g.x0, g.y1 - g.y0)
                # Carrega tambem o glifo original: boxes nao alterados reusam o
                # bitmap ja limpo (sem recapturar linhas de grade).
                initial.append((rect, ch, g))
        self._edit_initial = initial
        self._edit_flag = True
        self.accept()

    def _accept(self):
        mapping = {}
        for rw in self.rows:
            for ch, g in zip(rw.chars(), rw.glyphs):
                mapping[ch] = g          # DetectedGlyph (com escala/base padronizadas)
        self.result_map = mapping
        self.accept()

    @property
    def import_as_single(self) -> bool:
        return self._as_single_flag

    @property
    def use_manual(self) -> bool:
        return getattr(self, "_manual_flag", False)

    @property
    def edit_selection(self) -> bool:
        return getattr(self, "_edit_flag", False)

    @property
    def edit_initial(self) -> list:
        return getattr(self, "_edit_initial", [])
