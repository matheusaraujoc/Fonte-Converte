"""Canvas de desenho de glifos, com linhas-guia (base, altura-x, capitular...)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider,
    QVBoxLayout, QWidget,
)

from .. import theme
from ..core.model import FontMetrics
from . import icons


class _Canvas(QWidget):
    """Area de desenho. Guarda o traco em um QImage ARGB (tinta = alpha>0)."""

    def __init__(self, metrics: FontMetrics, w=560, h=640):
        super().__init__()
        self.metrics = metrics
        self.cw, self.ch = w, h
        self.setFixedSize(w, h)
        self.image = QImage(w, h, QImage.Format_ARGB32)
        self.image.fill(Qt.transparent)
        self.pen_width = 22
        self.erasing = False
        self._last = None

        # Posicoes das guias (px), a partir de uma margem superior/inferior.
        top_m, bot_m = 60, 60
        span = h - top_m - bot_m                      # ascender..descender
        upm = metrics.upm
        self.asc_y = top_m
        self.desc_y = h - bot_m
        u2y = lambda u: self.desc_y - (u - metrics.descender) / upm * span
        self.cap_y = u2y(metrics.cap_height)
        self.xh_y = u2y(metrics.x_height)
        self.base_y = u2y(0)
        self._span_px = span

    def clear(self):
        self.image.fill(Qt.transparent)
        self.update()

    def _draw_to(self, p1, p2):
        painter = QPainter(self.image)
        if self.erasing:
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            pen = QPen(Qt.transparent, self.pen_width * 1.6)
        else:
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
            pen = QPen(QColor(0, 0, 0), self.pen_width)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(p1, p2)
        painter.end()
        self.update()

    def mousePressEvent(self, e):
        self._last = e.position().toPoint()
        self._draw_to(self._last, self._last)

    def mouseMoveEvent(self, e):
        if self._last is not None:
            p = e.position().toPoint()
            self._draw_to(self._last, p)
            self._last = p

    def mouseReleaseEvent(self, e):
        self._last = None

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#ffffff"))
        # guias
        def gline(y, color, text):
            p.setPen(QPen(QColor(color), 1, Qt.DashLine))
            p.drawLine(0, int(y), self.cw, int(y))
            p.setPen(QColor(color))
            p.drawText(6, int(y) - 3, text)
        gline(self.asc_y, "#c9c9c9", "ascendente")
        gline(self.cap_y, "#b0a0e0", "capitular")
        gline(self.xh_y, "#b0a0e0", "altura-x")
        gline(self.base_y, "#e06a6a", "base")
        gline(self.desc_y, "#c9c9c9", "descendente")
        p.drawImage(0, 0, self.image)

    # --- exportacao ---
    def to_glyph(self):
        """Retorna (bitmap, explicit_scale, baseline_from_top) ou None se vazio."""
        buf = self.image.constBits()
        arr = np.frombuffer(buf, np.uint8).reshape(self.ch, self.cw, 4)
        alpha = arr[:, :, 3]
        ink = alpha > 40
        if not ink.any():
            return None
        ys, xs = np.where(ink)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        crop = ink[y0:y1, x0:x1].copy()
        scale = self.metrics.upm / self._span_px          # unidades por px
        baseline_from_top = self.base_y - y0              # px no bitmap recortado
        return crop, scale, baseline_from_top


class DrawDialog(QDialog):
    saved = Signal(str, object, float, float)  # char, bitmap, scale, baseline_from_top

    def __init__(self, metrics: FontMetrics, char: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Desenhar letra")
        self.setStyleSheet(theme.build_stylesheet())
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        title = QLabel("Desenhe sobre as guias")
        title.setObjectName("H2")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(QLabel("Caractere:"))
        self.char_edit = QLineEdit(char)
        self.char_edit.setMaxLength(1)
        self.char_edit.setFixedWidth(50)
        self.char_edit.setAlignment(Qt.AlignCenter)
        head.addWidget(self.char_edit)
        root.addLayout(head)

        self.canvas = _Canvas(metrics)
        cwrap = QHBoxLayout()
        cwrap.addStretch(1)
        cwrap.addWidget(self.canvas)
        cwrap.addStretch(1)
        root.addLayout(cwrap)

        tools = QHBoxLayout()
        tools.setSpacing(8)
        self.pen_btn = QPushButton("Caneta")
        self.pen_btn.setObjectName("Accent")
        self.pen_btn.setIcon(icons.icon("pencil", "white", 18))
        self.pen_btn.clicked.connect(lambda: self._set_erase(False))
        self.eraser_btn = QPushButton("Borracha")
        self.eraser_btn.setIcon(icons.icon("eraser", theme.TEXT, 18))
        self.eraser_btn.clicked.connect(lambda: self._set_erase(True))
        tools.addWidget(self.pen_btn)
        tools.addWidget(self.eraser_btn)
        tools.addSpacing(10)
        tools.addWidget(QLabel("Espessura"))
        sld = QSlider(Qt.Horizontal)
        sld.setRange(4, 60)
        sld.setValue(self.canvas.pen_width)
        sld.setFixedWidth(120)
        sld.valueChanged.connect(lambda v: setattr(self.canvas, "pen_width", v))
        tools.addWidget(sld)
        clear = QPushButton("Limpar")
        clear.clicked.connect(self.canvas.clear)
        tools.addWidget(clear)
        tools.addStretch(1)
        root.addLayout(tools)

        foot = QHBoxLayout()
        foot.addStretch(1)
        cancel = QPushButton("Fechar")
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        save = QPushButton("Salvar letra")
        save.setObjectName("Accent")
        save.setIcon(icons.icon("check", "white", 16))
        save.clicked.connect(self._save)
        foot.addWidget(save)
        root.addLayout(foot)

    def _set_erase(self, val):
        self.canvas.erasing = val
        self.pen_btn.setObjectName("" if val else "Accent")
        self.eraser_btn.setObjectName("Accent" if val else "")
        self.pen_btn.setIcon(icons.icon("pencil", theme.TEXT if val else "white", 18))
        self.eraser_btn.setIcon(icons.icon("eraser", "white" if val else theme.TEXT, 18))
        self.pen_btn.setStyleSheet("")
        self.eraser_btn.setStyleSheet("")
        self.setStyleSheet(theme.build_stylesheet())

    def _save(self):
        ch = self.char_edit.text().strip()
        if not ch:
            self.char_edit.setFocus()
            return
        res = self.canvas.to_glyph()
        if res is None:
            return
        bitmap, scale, base = res
        self.saved.emit(ch, bitmap, scale, base)
        self.canvas.clear()
        self.char_edit.clear()
        self.char_edit.setFocus()
