"""Tela inicial: 'Como voce quer comecar?' (importar foto, desenhar, importar arquivos)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from .. import theme
from . import icons


def _card(title: str, desc: str, icon_name: str, active: bool) -> QFrame:
    card = QFrame()
    card.setObjectName("CardActive" if active else "Card")
    card.setFixedWidth(300)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(22, 22, 22, 22)
    lay.setSpacing(10)

    badge = QLabel()
    badge.setPixmap(icons.pixmap(icon_name, "white", 26))
    badge.setFixedSize(46, 46)
    badge.setAlignment(Qt.AlignCenter)
    badge.setStyleSheet(
        f"background:{theme.ACCENT if active else theme.ACCENT_DIM};"
        "border-radius:4px;"
    )
    lay.addWidget(badge)

    t = QLabel(title)
    t.setObjectName("H2")
    lay.addWidget(t)

    d = QLabel(desc)
    d.setObjectName("Dim")
    d.setWordWrap(True)
    d.setMinimumHeight(60)
    lay.addWidget(d)
    lay.addStretch(1)
    return card


class StartView(QWidget):
    importPhoto = Signal()
    drawLetter = Signal()
    importFiles = Signal()
    demo = Signal()

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 30, 40, 30)
        root.addStretch(1)

        title = QLabel("Como você quer começar?")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignCenter)
        root.addWidget(title)
        root.addSpacing(26)

        cards = QHBoxLayout()
        cards.setSpacing(18)
        cards.addStretch(1)

        # Card 1 - foto
        c1 = _card("Uma foto da sua letra",
                   "Escreva em qualquer folha e tire uma foto: o alfabeto inteiro "
                   "entra de uma vez.", "camera", active=True)
        b1 = QPushButton("Importar uma foto")
        b1.setObjectName("Accent")
        b1.setIcon(icons.icon("camera", "white", 18))
        b1.clicked.connect(self.importPhoto)
        c1.layout().addWidget(b1)
        cards.addWidget(c1)

        # Card 2 - desenhar
        c2 = _card("Desenhe suas letras",
                   "Com o mouse, um caractere depois do outro, sobre as "
                   "linhas-guia.", "pencil", active=False)
        b2 = QPushButton("Desenhar uma letra")
        b2.setIcon(icons.icon("pencil", theme.TEXT, 18))
        b2.clicked.connect(self.drawLetter)
        c2.layout().addWidget(b2)
        cards.addWidget(c2)

        # Card 3 - arquivos
        c3 = _card("SVG ou imagens",
                   "Letras vetoriais mantêm as curvas exatas; a imagem de uma "
                   "única letra é vetorizada.", "image", active=False)
        b3 = QPushButton("Importar arquivos")
        b3.setIcon(icons.icon("image", theme.TEXT, 18))
        b3.clicked.connect(self.importFiles)
        c3.layout().addWidget(b3)
        cards.addWidget(c3)

        cards.addStretch(1)
        root.addLayout(cards)

        root.addSpacing(18)
        hint = QLabel("Você também pode soltar arquivos em qualquer lugar desta janela.")
        hint.setObjectName("Dim")
        hint.setAlignment(Qt.AlignCenter)
        root.addWidget(hint)

        demo = QPushButton("Experimentar com uma fonte de demonstração")
        demo.setObjectName("Link")
        demo.setIcon(icons.icon("sparkle", theme.ACCENT_HOVER, 16))
        demo.setCursor(Qt.PointingHandCursor)
        demo.clicked.connect(self.demo)
        dl = QHBoxLayout()
        dl.addStretch(1)
        dl.addWidget(demo)
        dl.addStretch(1)
        root.addSpacing(6)
        root.addLayout(dl)
        root.addStretch(1)

        credit = QLabel("Desenvolvido por Matheus Araújo")
        credit.setObjectName("Dim")
        credit.setAlignment(Qt.AlignCenter)
        root.addWidget(credit)
