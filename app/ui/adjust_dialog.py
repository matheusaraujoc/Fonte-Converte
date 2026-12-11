"""Ajuste manual de um glifo: altura e posicao vertical, com prévia sobre guias."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
)

from .. import theme
from ..core.fontbuild import _placement_for
from ..core.model import FontMetrics, Glyph
from .imageutil import bitmap_to_pixmap


class _Preview(QWidget):
    def __init__(self, glyph: Glyph, metrics: FontMetrics):
        super().__init__()
        self.glyph = glyph
        self.metrics = metrics
        self.setFixedSize(300, 300)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#151515"))
        m = self.metrics
        top_m, bot_m = 36, 36
        span = self.height() - top_m - bot_m
        k = span / m.upm

        def u2y(u):
            return self.height() - bot_m - (u - m.descender) * k

        base_y = u2y(0)
        for u, color, name in [(m.cap_height, "#4a6fa5", "capitular"),
                               (m.x_height, "#4a6fa5", "altura-x"),
                               (0, "#c0564a", "base")]:
            y = u2y(u)
            p.setPen(QPen(QColor(color), 1, Qt.DashLine))
            p.drawLine(0, int(y), self.width(), int(y))
            p.setPen(QColor(color))
            p.drawText(6, int(y) - 3, name)

        g = self.glyph
        if g.bitmap is None or not g.bitmap.any():
            p.end()
            return
        pl = _placement_for(g, m)
        gh_units = g.height * pl.scale
        gw_units = g.width * pl.scale
        ph = max(1, int(gh_units * k))
        pw = max(1, int(gw_units * k))
        pm = bitmap_to_pixmap(g.bitmap, max(ph, pw), ink=(230, 230, 230), pad=0.0)
        pm = pm.scaled(pw, ph, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        top_units = pl.baseline_from_top * pl.scale
        y = base_y - top_units * k
        x = (self.width() - pw) / 2
        p.drawPixmap(int(x), int(y), pm)
        p.end()


class GlyphAdjustDialog(QDialog):
    changed = Signal()

    def __init__(self, glyph: Glyph, metrics: FontMetrics, parent=None):
        super().__init__(parent)
        self.glyph = glyph
        self.setWindowTitle(f"Ajustar '{glyph.char}'")
        self.setStyleSheet(theme.build_stylesheet())
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(12)

        head = QLabel(f"Ajuste manual de '{glyph.char}'")
        head.setObjectName("H2")
        root.addWidget(head)

        self.preview = _Preview(glyph, metrics)
        pw = QHBoxLayout()
        pw.addStretch(1)
        pw.addWidget(self.preview)
        pw.addStretch(1)
        root.addLayout(pw)

        self.h_slider = self._slider(root, "Altura", 50, 170,
                                     int(round(glyph.height_scale * 100)),
                                     self._on_height, "%")
        self.b_slider = self._slider(root, "Posição vertical", -30, 30,
                                     int(round(glyph.baseline_shift * 100)),
                                     self._on_baseline, "")

        foot = QHBoxLayout()
        reset = QPushButton("Automático")
        reset.clicked.connect(self._reset)
        foot.addWidget(reset)
        foot.addStretch(1)
        ok = QPushButton("Concluir")
        ok.setObjectName("Accent")
        ok.clicked.connect(self.accept)
        foot.addWidget(ok)
        root.addLayout(foot)

    def _slider(self, lay, label, lo, hi, val, cb, suffix):
        row = QHBoxLayout()
        name = QLabel(label)
        name.setFixedWidth(120)
        row.addWidget(name)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        val_lab = QLabel(f"{val}{suffix}")
        val_lab.setFixedWidth(46)
        val_lab.setObjectName("Dim")
        val_lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        s.valueChanged.connect(lambda v: (val_lab.setText(f"{v}{suffix}"), cb(v)))
        row.addWidget(s, 1)
        row.addWidget(val_lab)
        host = QWidget()
        host.setLayout(row)
        lay.addWidget(host)
        return s

    def _on_height(self, v):
        self.glyph.height_scale = v / 100.0
        self.preview.update()
        self.changed.emit()

    def _on_baseline(self, v):
        self.glyph.baseline_shift = v / 100.0
        self.preview.update()
        self.changed.emit()

    def _reset(self):
        self.glyph.height_scale = 1.0
        self.glyph.baseline_shift = 0.0
        self.h_slider.setValue(100)
        self.b_slider.setValue(0)
        self.preview.update()
        self.changed.emit()
