"""Editor principal: grade de glifos + painel lateral (visualizacao / opcoes / exportar)."""
from __future__ import annotations

import os
import tempfile

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QProgressDialog, QPushButton, QScrollArea, QSlider,
    QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from .. import theme
from ..core.fontbuild import build_font
from ..core.model import FontProject
from . import icons
from .adjust_dialog import GlyphAdjustDialog
from .flowlayout import FlowLayout
from .imageutil import bitmap_to_pixmap


class _Worker(QThread):
    """Executa uma funcao pesada (build/render) fora da thread da interface.

    Mantem a janela responsiva: a vetorizacao da fonte e cara na primeira vez,
    entao nunca deve rodar na thread da UI (senao a janela 'trava').
    """
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def run(self):
        try:
            self.done.emit(self._fn())
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class GlyphCard(QFrame):
    editRequested = Signal(str)
    deleteRequested = Signal(str)
    adjustRequested = Signal(str)

    def __init__(self, char: str, pixmap: QPixmap):
        super().__init__()
        self.char = char
        self.setObjectName("Glyph")
        self.setFixedSize(132, 150)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 6)
        lay.setSpacing(2)

        preview = QLabel()
        preview.setPixmap(pixmap)
        preview.setAlignment(Qt.AlignCenter)
        preview.setStyleSheet("background:#1b1b1b; border-radius:3px;")
        preview.setFixedHeight(96)
        lay.addWidget(preview)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(2, 0, 2, 0)
        bottom.setSpacing(3)
        name = QLabel(char if char != " " else "espaço")
        name.setStyleSheet("font-weight:700;")
        bottom.addWidget(name)
        bottom.addStretch(1)
        for icon_name, tip, sig in (
            ("sliders", "Ajustar altura", self.adjustRequested),
            ("pencil", "Redesenhar", self.editRequested),
            ("trash", "Remover", self.deleteRequested),
        ):
            btn = QPushButton()
            btn.setIcon(icons.icon(icon_name, theme.TEXT, 15))
            btn.setFixedSize(24, 24)
            btn.setToolTip(tip)
            btn.clicked.connect(lambda _=False, s=sig: s.emit(self.char))
            bottom.addWidget(btn)
        lay.addLayout(bottom)


class EditorView(QWidget):
    addGlyph = Signal()          # botao "+"
    drawGlyph = Signal(str)      # redesenhar um caractere
    backHome = Signal()

    def __init__(self, project: FontProject):
        super().__init__()
        self.project = project
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- area central ---
        center = QWidget()
        clay = QVBoxLayout(center)
        clay.setContentsMargins(18, 14, 18, 14)
        clay.setSpacing(12)

        bar = QHBoxLayout()
        home = QPushButton()
        home.setIcon(icons.icon("menu", theme.TEXT, 18))
        home.setFixedSize(32, 32)
        home.setToolTip("Tela inicial")
        home.clicked.connect(self.backHome)
        bar.addWidget(home)
        title = QLabel("Letras")
        title.setObjectName("Title")
        bar.addWidget(title)
        self.progress = QLabel("")
        self.progress.setObjectName("Dim")
        bar.addWidget(self.progress)
        bar.addStretch(1)
        add = QPushButton("Adicionar")
        add.setObjectName("Accent")
        add.setIcon(icons.icon("plus", "white", 18))
        add.clicked.connect(self.addGlyph)
        bar.addWidget(add)
        clay.addLayout(bar)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.grid_host = QWidget()
        self.grid = FlowLayout(self.grid_host, margin=0, spacing=12)
        self.scroll.setWidget(self.grid_host)
        clay.addWidget(self.scroll, 1)

        root.addWidget(center, 1)

        # --- painel lateral ---
        panel = QWidget()
        panel.setObjectName("Panel")
        panel.setFixedWidth(360)
        play = QVBoxLayout(panel)
        play.setContentsMargins(16, 14, 16, 14)
        play.setSpacing(10)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._tab_preview(), "Visualização")
        self.tabs.addTab(self._tab_options(), "Opções")
        self.tabs.addTab(self._tab_export(), "Exportar")
        self.tabs.currentChanged.connect(self._on_tab)
        play.addWidget(self.tabs)

        credit = QLabel("Desenvolvido por Matheus Araújo")
        credit.setObjectName("Dim")
        credit.setAlignment(Qt.AlignCenter)
        credit.setStyleSheet("font-size:11px;")
        play.addWidget(credit)
        root.addWidget(panel)

        self._cards = []
        self.refresh()

    # ---------- abas ----------
    def _tab_preview(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(350)
        self._preview_timer.timeout.connect(self._update_preview)
        self.preview_input = QLineEdit("Olá Mundo 123")
        # Debounce: so reconstroi a fonte depois que o usuario para de digitar.
        self.preview_input.textChanged.connect(self._preview_timer.start)
        lay.addWidget(self.preview_input)
        self.preview_label = QLabel("Digite acima para ver a prévia.")
        self.preview_label.setWordWrap(True)
        self.preview_label.setObjectName("Dim")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumHeight(260)
        self.preview_label.setStyleSheet("background:#151515; border-radius:3px;")
        lay.addWidget(self.preview_label)
        refresh = QPushButton("Atualizar prévia")
        refresh.setIcon(icons.icon("refresh", theme.TEXT, 16))
        refresh.clicked.connect(self._update_preview)
        lay.addWidget(refresh)
        lay.addStretch(1)
        return w

    def _tab_options(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 6, 0)
        lay.setSpacing(8)

        lay.addWidget(self._section("IDENTIDADE"))
        self.family_edit = QLineEdit(self.project.family)
        self.family_edit.textChanged.connect(self._set_family)
        lay.addWidget(QLabel("Nome da fonte"))
        lay.addWidget(self.family_edit)

        lay.addSpacing(6)
        lay.addWidget(self._section("ESPAÇAMENTO"))
        self.sb_sidebearing = self._spin(lay, "Espaço lateral", 0, 300,
                                         self.project.metrics.default_side_bearing,
                                         "default_side_bearing")
        self.sb_tracking = self._spin(lay, "Entre letras", -100, 300,
                                      self.project.metrics.letter_spacing,
                                      "letter_spacing")
        self.sb_space = self._spin(lay, "Largura do espaço", 100, 800,
                                   self.project.metrics.space_width, "space_width")

        lay.addSpacing(6)
        lay.addWidget(self._section("COBERTURA"))
        self.cb_case = self._check_row(
            lay, "Usar a mesma letra para maiúscula e minúscula",
            self.project.case_fallback, self._on_case)
        self.cb_accent = self._check_row(
            lay, "Gerar letras acentuadas a partir das básicas",
            self.project.accent_fallback, self._on_accent)
        cov = QLabel("Reaproveitam os glifos existentes sem redesenhar: p. ex. 'A' "
                     "cobre 'a', e 'a' cobre 'á à â ã'.")
        cov.setObjectName("Dim")
        cov.setWordWrap(True)
        lay.addWidget(cov)

        lay.addSpacing(6)
        lay.addWidget(self._section("ALTURA DAS LETRAS"))
        note = QLabel("As alturas são padronizadas automaticamente. Para ajustar uma "
                      "letra específica, use o ícone de controles no card dela.")
        note.setObjectName("Dim")
        note.setWordWrap(True)
        lay.addWidget(note)
        reset_all = QPushButton("Redefinir alturas (automático)")
        reset_all.setIcon(icons.icon("refresh", theme.TEXT, 16))
        reset_all.clicked.connect(self._reset_all_heights)
        lay.addWidget(reset_all)
        lay.addStretch(1)
        scroll.setWidget(w)
        return scroll

    def _tab_export(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 12, 0, 0)
        lay.setSpacing(10)

        lay.addWidget(self._section("NOME DA FONTE"))
        self.export_family_edit = QLineEdit(self.project.family)
        self.export_family_edit.setPlaceholderText("Ex.: Minha Letra")
        self.export_family_edit.textChanged.connect(self._set_family)
        lay.addWidget(self.export_family_edit)
        hint = QLabel("É assim que a fonte vai aparecer na lista do Word, Canva, etc.")
        hint.setObjectName("Dim")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        lay.addSpacing(8)

        big = QPushButton("Baixar minha fonte")
        big.setObjectName("Accent")
        big.setMinimumHeight(44)
        big.setIcon(icons.icon("download", "white", 18))
        big.clicked.connect(lambda: self._export("ttf"))
        lay.addWidget(big)
        info = QLabel("TTF — funciona em qualquer lugar: Windows, Mac, Word, Canva.")
        info.setObjectName("Dim")
        info.setWordWrap(True)
        lay.addWidget(info)

        lay.addSpacing(6)
        lay.addWidget(self._section("OUTROS FORMATOS"))
        otf = QPushButton("Baixar OTF")
        otf.setIcon(icons.icon("download", theme.TEXT, 16))
        otf.clicked.connect(lambda: self._export("otf"))
        lay.addWidget(otf)
        woff = QPushButton("Baixar WOFF (web)")
        woff.setIcon(icons.icon("download", theme.TEXT, 16))
        woff.clicked.connect(lambda: self._export("woff"))
        lay.addWidget(woff)

        lay.addSpacing(8)
        note = QLabel("A fonte é gerada a partir das letras desenhadas. Quanto mais "
                      "caracteres, mais completa.")
        note.setObjectName("Dim")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch(1)
        return w

    def _section(self, text):
        lab = QLabel(text)
        lab.setObjectName("Section")
        return lab

    def _check_row(self, lay, text, checked, callback):
        """Checkbox com rótulo que quebra linha (nunca corta o texto)."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        cb = QCheckBox()
        cb.setChecked(checked)
        cb.toggled.connect(callback)
        cb.setCursor(Qt.PointingHandCursor)
        row.addWidget(cb, 0, Qt.AlignTop)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setCursor(Qt.PointingHandCursor)
        lab.mousePressEvent = lambda _e, c=cb: c.toggle()
        row.addWidget(lab, 1)
        host = QWidget()
        host.setLayout(row)
        lay.addWidget(host)
        return cb

    def _spin(self, lay, label, lo, hi, val, attr):
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addStretch(1)
        sp = QSpinBox()
        sp.setRange(lo, hi)
        sp.setValue(val)
        sp.valueChanged.connect(lambda v: setattr(self.project.metrics, attr, v))
        row.addWidget(sp)
        host = QWidget()
        host.setLayout(row)
        lay.addWidget(host)
        return sp

    # ---------- grade ----------
    def refresh(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        self._cards = []
        for ch in sorted(self.project.glyphs.keys()):
            g = self.project.glyphs[ch]
            pm = bitmap_to_pixmap(g.bitmap, 90)
            card = GlyphCard(ch, pm)
            card.editRequested.connect(self.drawGlyph)
            card.deleteRequested.connect(self._delete)
            card.adjustRequested.connect(self._adjust)
            self.grid.addWidget(card)
            self._cards.append(card)
        self.progress.setText(f"{self.project.count()} caracteres")

    def _delete(self, ch):
        self.project.remove_glyph(ch)
        self.refresh()

    def _set_family(self, text):
        """Atualiza o nome da fonte e mantem os dois campos (Opcoes/Exportar) iguais."""
        self.project.family = text or "Minha Fonte"
        for edit in (getattr(self, "family_edit", None),
                     getattr(self, "export_family_edit", None)):
            if edit is not None and edit.text() != text:
                edit.blockSignals(True)
                edit.setText(text)
                edit.blockSignals(False)

    def _on_case(self, v):
        self.project.case_fallback = v

    def _on_accent(self, v):
        self.project.accent_fallback = v

    def _reset_all_heights(self):
        for g in self.project.glyphs.values():
            g.height_scale = 1.0
            g.baseline_shift = 0.0
        self.refresh()

    def _adjust(self, ch):
        g = self.project.glyphs.get(ch)
        if not g:
            return
        dlg = GlyphAdjustDialog(g, self.project.metrics, self)
        dlg.changed.connect(self.refresh)
        dlg.exec()
        self.refresh()

    def _on_tab(self, idx):
        if self.tabs.tabText(idx) == "Visualização":
            self._update_preview()

    # ---------- preview / export ----------
    def _build_temp(self, flavor="ttf"):
        fd, path = tempfile.mkstemp(suffix="." + flavor, prefix="fc_")
        os.close(fd)
        build_font(self.project, path, flavor)
        return path

    def _render_preview_png(self, text):
        """Constroi a fonte e renderiza o texto. Roda em thread de trabalho.

        Retorna os bytes do PNG (QPixmap so pode ser criado na thread da UI).
        """
        path = self._build_temp("ttf")
        try:
            from PIL import Image, ImageDraw, ImageFont
            font = ImageFont.truetype(path, 72)
            tmp = Image.new("RGB", (10, 10))
            box = ImageDraw.Draw(tmp).textbbox((0, 0), text, font=font)
            w = max(10, box[2] - box[0] + 40)
            h = max(10, box[3] - box[1] + 40)
            img = Image.new("RGBA", (w, h), (21, 21, 21, 255))
            ImageDraw.Draw(img).text((20 - box[0], 20 - box[1]), text,
                                     font=font, fill=(230, 230, 230, 255))
            import io
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def _update_preview(self):
        if self.project.count() == 0:
            self.preview_label.setText("Nenhuma letra ainda.")
            self.preview_label.setPixmap(QPixmap())
            return
        # Se ja ha uma previa sendo gerada, agenda a proxima para depois.
        if getattr(self, "_preview_worker", None) and self._preview_worker.isRunning():
            self._preview_pending = True
            return
        text = self.preview_input.text() or "Abc"
        self.preview_label.setText("Gerando prévia…")
        self._preview_worker = _Worker(lambda t=text: self._render_preview_png(t))
        self._preview_worker.done.connect(self._on_preview_ready)
        self._preview_worker.failed.connect(
            lambda m: self.preview_label.setText(f"Não foi possível gerar a prévia:\n{m}"))
        self._preview_worker.finished.connect(self._on_preview_finished)
        self._preview_worker.start()

    def _on_preview_ready(self, data):
        pm = QPixmap()
        pm.loadFromData(data, "PNG")
        avail = self.preview_label.width() - 16
        if pm.width() > avail:
            pm = pm.scaledToWidth(avail, Qt.SmoothTransformation)
        self.preview_label.setPixmap(pm)

    def _on_preview_finished(self):
        if getattr(self, "_preview_pending", False):
            self._preview_pending = False
            self._update_preview()

    def _export(self, flavor):
        if self.project.count() == 0:
            QMessageBox.information(self, "FonteConverte",
                                   "Adicione ao menos uma letra antes de exportar.")
            return
        default = f"{self.project.family}.{flavor}".replace(" ", "")
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar fonte", default, f"Fonte (*.{flavor})")
        if not path:
            return

        dlg = QProgressDialog("Exportando fonte…", None, 0, 0, self)
        dlg.setWindowTitle("FonteConverte")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setCancelButton(None)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)

        worker = _Worker(lambda: (build_font(self.project, path, flavor), path)[1])
        self._export_worker = worker

        def _ok(saved):
            dlg.close()
            QMessageBox.information(self, "FonteConverte",
                                   f"Fonte exportada:\n{saved}")

        def _err(msg):
            dlg.close()
            QMessageBox.critical(self, "Erro ao exportar", msg)

        worker.done.connect(_ok)
        worker.failed.connect(_err)
        worker.start()
        dlg.exec()
