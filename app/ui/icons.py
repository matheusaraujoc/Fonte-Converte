"""Icones vetoriais desenhados com QPainter (sem depender de emojis/fontes)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from .. import theme


def _pen(p: QPainter, color: QColor, w: float):
    pen = QPen(color, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)


def _draw(name: str, p: QPainter, s: float, color: QColor):
    w = max(1.4, s * 0.09)
    _pen(p, color, w)
    u = s / 24.0  # escala a partir de um grid 24x24

    def P(x, y):
        return QPointF(x * u, y * u)

    if name == "camera":
        p.drawRoundedRect(QRectF(2 * u, 7 * u, 20 * u, 14 * u), 2 * u, 2 * u)
        path = QPainterPath(P(8, 7))
        path.lineTo(*_xy(9.5, 4, u)); path.lineTo(*_xy(14.5, 4, u)); path.lineTo(*_xy(16, 7, u))
        p.drawPath(path)
        p.drawEllipse(P(12, 13.5), 3.3 * u, 3.3 * u)
    elif name == "pencil":
        p.drawLine(P(4, 20), P(4, 16.5))
        p.drawLine(P(4, 16.5), P(15.5, 5))
        p.drawLine(P(15.5, 5), P(19, 8.5))
        p.drawLine(P(19, 8.5), P(7.5, 20))
        p.drawLine(P(4, 20), P(7.5, 20))
        p.drawLine(P(13.5, 7), P(17, 10.5))
    elif name == "image":
        p.drawRoundedRect(QRectF(3 * u, 4 * u, 18 * u, 16 * u), 2 * u, 2 * u)
        p.drawEllipse(P(8.5, 9.5), 1.8 * u, 1.8 * u)
        path = QPainterPath(P(4, 18))
        path.lineTo(*_xy(10, 12, u)); path.lineTo(*_xy(14, 16, u))
        path.lineTo(*_xy(17, 13, u)); path.lineTo(*_xy(20, 16, u))
        p.drawPath(path)
    elif name == "plus":
        p.drawLine(P(12, 5), P(12, 19))
        p.drawLine(P(5, 12), P(19, 12))
    elif name == "download":
        p.drawLine(P(12, 3), P(12, 15))
        path = QPainterPath(P(7, 10)); path.lineTo(*_xy(12, 15, u)); path.lineTo(*_xy(17, 10, u))
        p.drawPath(path)
        p.drawLine(P(4, 20), P(20, 20))
    elif name == "trash":
        p.drawLine(P(4, 6.5), P(20, 6.5))
        p.drawLine(P(9, 6.5), P(9.7, 4.5)); p.drawLine(P(9.7, 4.5), P(14.3, 4.5))
        p.drawLine(P(14.3, 4.5), P(15, 6.5))
        path = QPainterPath(P(6, 6.5)); path.lineTo(*_xy(7, 20, u))
        path.lineTo(*_xy(17, 20, u)); path.lineTo(*_xy(18, 6.5, u))
        p.drawPath(path)
        p.drawLine(P(10, 9.5), P(10.3, 17)); p.drawLine(P(14, 9.5), P(13.7, 17))
    elif name == "refresh":
        path = QPainterPath()
        path.arcMoveTo(QRectF(4 * u, 4 * u, 16 * u, 16 * u), 60)
        path.arcTo(QRectF(4 * u, 4 * u, 16 * u, 16 * u), 60, 250)
        p.drawPath(path)
        a = QPainterPath(P(16.5, 3)); a.lineTo(*_xy(18.2, 7.2, u)); a.lineTo(*_xy(14, 7, u))
        p.drawPath(a)
    elif name == "eraser":
        path = QPainterPath(P(9, 20)); path.lineTo(*_xy(4, 15, u))
        path.lineTo(*_xy(12, 7, u)); path.lineTo(*_xy(18, 13, u))
        path.lineTo(*_xy(13, 18, u)); path.closeSubpath()
        p.drawPath(path)
        p.drawLine(P(9, 20), P(20, 20))
    elif name == "sparkle":
        path = QPainterPath(P(12, 3))
        path.cubicTo(P(13, 10), P(14, 11), P(21, 12))
        path.cubicTo(P(14, 13), P(13, 14), P(12, 21))
        path.cubicTo(P(11, 14), P(10, 13), P(3, 12))
        path.cubicTo(P(10, 11), P(11, 10), P(12, 3))
        p.setBrush(color); p.drawPath(path); p.setBrush(Qt.NoBrush)
    elif name == "menu":
        for y in (7, 12, 17):
            p.drawLine(P(4, y), P(20, y))
    elif name == "sliders":
        p.drawLine(P(4, 8), P(20, 8)); p.drawLine(P(4, 16), P(20, 16))
        p.setBrush(QColor(theme.BG)); p.drawEllipse(P(9, 8), 2.3 * u, 2.3 * u)
        p.drawEllipse(P(15, 16), 2.3 * u, 2.3 * u); p.setBrush(Qt.NoBrush)
    elif name == "check":
        path = QPainterPath(P(5, 12)); path.lineTo(*_xy(10, 17, u)); path.lineTo(*_xy(19, 6, u))
        p.drawPath(path)
    elif name == "x":
        p.drawLine(P(6, 6), P(18, 18)); p.drawLine(P(18, 6), P(6, 18))
    elif name == "caret_up":
        path = QPainterPath(P(7, 15)); path.lineTo(*_xy(12, 9, u)); path.lineTo(*_xy(17, 15, u))
        p.drawPath(path)
    elif name == "caret_down":
        path = QPainterPath(P(7, 9)); path.lineTo(*_xy(12, 15, u)); path.lineTo(*_xy(17, 9, u))
        p.drawPath(path)


def _xy(x, y, u):
    return (x * u, y * u)


def pixmap(name: str, color: str = theme.TEXT, size: int = 20) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    _draw(name, p, size, QColor(color))
    p.end()
    return pm


def icon(name: str, color: str = theme.TEXT, size: int = 20) -> QIcon:
    return QIcon(pixmap(name, color, size))


def export_spin_arrows() -> tuple[str, str]:
    """Salva as setas up/down em arquivos e devolve os caminhos (QSS url=)."""
    import os
    import tempfile

    d = os.path.join(tempfile.gettempdir(), "fonteconverte_ui")
    os.makedirs(d, exist_ok=True)
    up = os.path.join(d, "caret_up.png")
    down = os.path.join(d, "caret_down.png")
    pixmap("caret_up", theme.TEXT, 16).save(up)
    pixmap("caret_down", theme.TEXT, 16).save(down)
    return up.replace("\\", "/"), down.replace("\\", "/")


def export_check() -> str:
    """Salva o 'check' da checkbox e devolve o caminho (QSS url=)."""
    import os
    import tempfile

    d = os.path.join(tempfile.gettempdir(), "fonteconverte_ui")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "check.png")
    pixmap("check", "#ffffff", 14).save(path)
    return path.replace("\\", "/")
