"""Conversao de bitmaps numpy para QPixmap (previews dos glifos)."""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap


def bitmap_to_pixmap(bitmap: np.ndarray, size: int = 96,
                     ink=(230, 230, 230), pad: float = 0.16) -> QPixmap:
    """Renderiza o bitmap (tinta=True) centralizado num quadro `size`x`size`."""
    canvas = QPixmap(size, size)
    canvas.fill(Qt.transparent)
    if bitmap is None or not bitmap.any():
        return canvas

    h, w = bitmap.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[bitmap, 0] = ink[0]
    rgba[bitmap, 1] = ink[1]
    rgba[bitmap, 2] = ink[2]
    rgba[bitmap, 3] = 255
    img = QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).copy()

    avail = int(size * (1 - 2 * pad))
    scaled = img.scaled(avail, avail, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    from PySide6.QtGui import QPainter
    p = QPainter(canvas)
    x = (size - scaled.width()) // 2
    y = (size - scaled.height()) // 2
    p.drawImage(x, y, scaled)
    p.end()
    return canvas
