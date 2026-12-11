"""Marcação manual: o usuario desenha retangulos sobre cada letra da imagem e
o app extrai cada glifo. Com remover/editar para corrigir erros."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from .. import theme
from ..core import charset, segment
from . import icons


class _MarkCanvas(QWidget):
    changed = Signal()
    selectedChanged = Signal(int)

    def __init__(self, gray: np.ndarray):
        super().__init__()
        self.gray = gray
        h, w = gray.shape
        # imagem de fundo (cinza) como QPixmap natural
        rgb = np.repeat(gray[:, :, None], 3, axis=2).copy()
        self._src = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self._iw, self._ih = w, h
        self.selections: list[dict] = []   # {rect: QRect(img), char: str}
        self.selected = -1
        self._drag_start = None
        self._drag_now = None
        self._scale = 1.0
        self._ox = self._oy = 0
        self.setMinimumSize(480, 360)
        self.setMouseTracking(True)
        self.next_char_provider = lambda: ""

    # --- mapeamento de coordenadas ---
    def _recalc(self):
        aw, ah = self.width(), self.height()
        self._scale = min(aw / self._iw, ah / self._ih)
        dw, dh = self._iw * self._scale, self._ih * self._scale
        self._ox = (aw - dw) / 2
        self._oy = (ah - dh) / 2

    def _to_img(self, p: QPoint) -> QPoint:
        x = (p.x() - self._ox) / self._scale
        y = (p.y() - self._oy) / self._scale
        return QPoint(int(round(x)), int(round(y)))

    def _to_view(self, r: QRect) -> QRect:
        return QRect(int(r.x() * self._scale + self._ox),
                     int(r.y() * self._scale + self._oy),
                     int(r.width() * self._scale),
                     int(r.height() * self._scale))

    # --- interacao ---
    def _hit(self, p_img: QPoint) -> int:
        for i in range(len(self.selections) - 1, -1, -1):
            if self.selections[i]["rect"].contains(p_img):
                return i
        return -1

    def mousePressEvent(self, e):
        self._recalc()
        p = self._to_img(e.position().toPoint())
        if e.button() == Qt.RightButton:
            idx = self._hit(p)
            if idx >= 0:
                self.selections.pop(idx)
                self.selected = -1
                self.changed.emit()
                self.selectedChanged.emit(-1)
                self.update()
            return
        idx = self._hit(p)
        if idx >= 0:
            self.selected = idx
            self.selectedChanged.emit(idx)
            self.update()
            self._drag_start = None
        else:
            self._drag_start = p
            self._drag_now = p

    def mouseMoveEvent(self, e):
        if self._drag_start is not None:
            self._drag_now = self._to_img(e.position().toPoint())
            self.update()

    def mouseReleaseEvent(self, e):
        if self._drag_start is None:
            return
        a, b = self._drag_start, self._drag_now
        self._drag_start = None
        r = QRect(a, b).normalized()
        if r.width() < 4 or r.height() < 4:
            self.update()
            return
        r = r.intersected(QRect(0, 0, self._iw, self._ih))
        ch = self.next_char_provider()
        # orig=None: box novo desenhado pelo usuario (sera re-extraido da imagem).
        self.selections.append({"rect": r, "char": ch, "orig": None})
        self.selected = len(self.selections) - 1
        self.changed.emit()
        self.selectedChanged.emit(self.selected)
        self.update()

    def set_selected_char(self, ch: str):
        if 0 <= self.selected < len(self.selections):
            self.selections[self.selected]["char"] = ch
            self.update()
            self.changed.emit()

    def remove_selected(self):
        if 0 <= self.selected < len(self.selections):
            self.selections.pop(self.selected)
            self.selected = -1
            self.changed.emit()
            self.selectedChanged.emit(-1)
            self.update()

    def clear_all(self):
        self.selections.clear()
        self.selected = -1
        self.changed.emit()
        self.selectedChanged.emit(-1)
        self.update()

    def paintEvent(self, _):
        self._recalc()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#151515"))
        tgt = QRect(int(self._ox), int(self._oy),
                    int(self._iw * self._scale), int(self._ih * self._scale))
        p.drawImage(tgt, self._src)
        acc = QColor(theme.ACCENT)
        for i, s in enumerate(self.selections):
            vr = self._to_view(s["rect"])
            sel = (i == self.selected)
            fill = QColor(acc); fill.setAlpha(50 if not sel else 90)
            p.fillRect(vr, fill)
            p.setPen(QPen(QColor("#ffffff") if sel else acc, 2 if sel else 1))
            p.drawRect(vr)
            ch = s["char"] or "?"
            p.setPen(QColor("#ffffff"))
            p.drawText(vr.adjusted(3, 1, 0, 0), Qt.AlignTop | Qt.AlignLeft, ch)
        if self._drag_start is not None and self._drag_now is not None:
            vr = self._to_view(QRect(self._drag_start, self._drag_now).normalized())
            p.setPen(QPen(acc, 1, Qt.DashLine))
            p.drawRect(vr)
        p.end()


class ManualSelectDialog(QDialog):
    def __init__(self, source, parent=None, initial=None):
        super().__init__(parent)
        self.setWindowTitle("Ajustar seleção das letras" if initial else "Marcação manual")
        self.setStyleSheet(theme.build_stylesheet())
        self.setModal(True)
        self.gray = segment.load_gray(source)
        self.result_map: dict[str, object] = {}
        self._seq_idx = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 12)
        root.setSpacing(10)

        head = QLabel("Marque cada letra")
        head.setObjectName("H2")
        root.addWidget(head)
        tip = QLabel("Arraste um retângulo sobre cada letra — o app captura e já "
                     "avança para a próxima. Clique numa marcação para corrigir a "
                     "letra atribuída. Para refazer um retângulo, apague-o (botão "
                     "direito ou Remover) e desenhe de novo.")
        tip.setObjectName("Dim")
        tip.setWordWrap(True)
        root.addWidget(tip)

        self.canvas = _MarkCanvas(self.gray)
        self.canvas.next_char_provider = self._take_next
        # Pre-carrega as deteccoes automaticas como marcacoes editaveis.
        if initial:
            for item in initial:
                rect, ch = item[0], item[1]
                orig = item[2] if len(item) > 2 else None
                self.canvas.selections.append(
                    {"rect": rect, "char": ch, "orig": orig,
                     "orig_rect": QRect(rect)})
            # Avanca a sequencia de sugestao alem das letras ja atribuidas.
            assigned = {item[1] for item in initial if item[1]}
            seq = charset.DEFAULT_ORDER
            while self._seq_idx < len(seq) and seq[self._seq_idx] in assigned:
                self._seq_idx += 1
        self.canvas.changed.connect(self._on_changed)
        self.canvas.selectedChanged.connect(self._on_selected)
        root.addWidget(self.canvas, 1)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(QLabel("Próxima:"))
        self.next_edit = QLineEdit(self._peek_next())
        self.next_edit.setMaxLength(1)
        self.next_edit.setFixedWidth(44)
        self.next_edit.setAlignment(Qt.AlignCenter)
        bar.addWidget(self.next_edit)

        bar.addSpacing(12)
        self.sel_lbl = QLabel("Selecionada:")
        self.sel_lbl.setObjectName("Dim")
        bar.addWidget(self.sel_lbl)
        self.sel_edit = QLineEdit()
        self.sel_edit.setMaxLength(1)
        self.sel_edit.setFixedWidth(44)
        self.sel_edit.setAlignment(Qt.AlignCenter)
        self.sel_edit.setEnabled(False)
        self.sel_edit.textChanged.connect(
            lambda t: self.canvas.set_selected_char(t))
        bar.addWidget(self.sel_edit)
        rem = QPushButton("Remover")
        rem.setIcon(icons.icon("trash", theme.TEXT, 15))
        rem.clicked.connect(self.canvas.remove_selected)
        bar.addWidget(rem)
        clr = QPushButton("Limpar tudo")
        clr.clicked.connect(self._clear)
        bar.addWidget(clr)
        bar.addStretch(1)
        root.addLayout(bar)

        foot = QHBoxLayout()
        foot.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        self.ok = QPushButton("Concluir 0 letras")
        self.ok.setObjectName("Accent")
        self.ok.setIcon(icons.icon("check", "white", 16))
        self.ok.clicked.connect(self._accept)
        foot.addWidget(self.ok)
        root.addLayout(foot)

        self._on_changed()
        self.resize(980, 720)

    # --- sequencia de caracteres ---
    def _peek_next(self) -> str:
        seq = charset.DEFAULT_ORDER
        return seq[self._seq_idx] if self._seq_idx < len(seq) else ""

    def _take_next(self) -> str:
        # usa o que estiver no campo "Próxima" e avanca a sequencia
        ch = self.next_edit.text()
        seq = charset.DEFAULT_ORDER
        if self._seq_idx < len(seq) and ch == seq[self._seq_idx]:
            self._seq_idx += 1
        self.next_edit.setText(self._peek_next())
        return ch

    def _on_changed(self):
        n = sum(1 for s in self.canvas.selections if s["char"])
        self.ok.setText(f"Concluir {n} letra" + ("s" if n != 1 else ""))

    def _on_selected(self, idx):
        if 0 <= idx < len(self.canvas.selections):
            self.sel_edit.setEnabled(True)
            self.sel_edit.blockSignals(True)
            self.sel_edit.setText(self.canvas.selections[idx]["char"])
            self.sel_edit.blockSignals(False)
            self.sel_edit.setFocus()
            self.sel_edit.selectAll()
        else:
            self.sel_edit.setEnabled(False)
            self.sel_edit.blockSignals(True)
            self.sel_edit.clear()
            self.sel_edit.blockSignals(False)

    def _clear(self):
        self.canvas.clear_all()
        self._seq_idx = 0
        self.next_edit.setText(self._peek_next())

    def _accept(self):
        dets = []
        for s in self.canvas.selections:
            ch = s["char"]
            if not ch:
                continue
            r = s["rect"]
            orig = s.get("orig")
            orig_rect = s.get("orig_rect")
            # Box inalterado de uma deteccao automatica: reusa o bitmap ja limpo,
            # evitando recapturar linhas de grade (descendentes como g/j/p/q/y).
            if orig is not None and orig_rect is not None and r == orig_rect:
                d = segment.DetectedGlyph(
                    bitmap=orig.bitmap, row=0,
                    x0=orig.x0, y0=orig.y0, x1=orig.x1, y1=orig.y1)
            else:
                full = segment.glyph_region_full(self.gray, r.left(), r.top(),
                                                 r.right(), r.bottom())
                if full is None:
                    continue
                bmp, ax0, ay0, ax1, ay1 = full
                if not bmp.any():
                    continue
                d = segment.DetectedGlyph(
                    bitmap=bmp, row=0, x0=ax0, y0=ay0, x1=ax1, y1=ay1)
            d.char = ch
            dets.append(d)
        # Padroniza altura/base (linhas agrupadas pela posicao vertical).
        segment.cluster_rows(dets)
        self.result_map = {d.char: d for d in dets}
        self.accept()
