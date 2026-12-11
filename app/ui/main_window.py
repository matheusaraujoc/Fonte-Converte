"""Janela principal: orquestra a tela inicial, deteccao, desenho e editor."""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog, QMessageBox, QStackedWidget, QMainWindow,
)

from .. import APP_NAME, resource_path, theme
from ..core import segment
from ..core.model import FontProject
from .detect_dialog import DetectDialog
from .draw_canvas import DrawDialog
from .editor_view import EditorView
from .start_view import StartView

IMAGE_FILTER = "Imagens (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1180, 760)
        self.setStyleSheet(theme.build_stylesheet())
        self.setAcceptDrops(True)

        self.project = FontProject()
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.start = StartView()
        self.start.importPhoto.connect(self.import_photo)
        self.start.drawLetter.connect(self.draw_new)
        self.start.importFiles.connect(self.import_files)
        self.start.demo.connect(self.load_demo)
        self.stack.addWidget(self.start)

        self.editor = None

    # ---------------- navegacao ----------------
    def _ensure_editor(self):
        if self.editor is None:
            self.editor = EditorView(self.project)
            self.editor.addGlyph.connect(self.draw_new)
            self.editor.drawGlyph.connect(self.draw_existing)
            self.editor.backHome.connect(lambda: self.stack.setCurrentWidget(self.start))
            self.stack.addWidget(self.editor)
        return self.editor

    def _go_editor(self):
        ed = self._ensure_editor()
        ed.refresh()
        self.stack.setCurrentWidget(ed)

    # ---------------- importar foto (folha inteira) ----------------
    def import_photo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Importar foto", "", IMAGE_FILTER)
        if path:
            self._process_sheet(path)

    def _process_sheet(self, path: str):
        try:
            detected = segment.segment_image(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Erro", f"Não foi possível ler a imagem:\n{e}")
            return
        if not detected:
            resp = QMessageBox.question(
                self, APP_NAME,
                "Nenhuma letra foi detectada automaticamente nessa imagem.\n\n"
                "Deseja marcar as letras manualmente?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if resp == QMessageBox.Yes:
                self._manual_mode(path)
            return
        dlg = DetectDialog(detected, self, source=path)
        if dlg.exec() != DetectDialog.Accepted:
            return
        if dlg.use_manual:
            self._manual_mode(path)
            return
        if dlg.edit_selection:
            self._manual_mode(path, initial=dlg.edit_initial)
            return
        if dlg.import_as_single:
            bmp = segment.load_single_glyph(path)
            self._draw_for_single(bmp)
            return
        self._apply_detected(dlg.result_map)
        self._go_editor()

    def _apply_detected(self, result_map: dict):
        """Insere glifos detectados (DetectedGlyph) no projeto com escala/base."""
        for ch, det in result_map.items():
            self.project.set_glyph(ch, det.bitmap)
            g = self.project.glyphs[ch]
            if getattr(det, "scale", 0) and det.scale > 0:
                g.explicit_scale = det.scale
                g.explicit_baseline_from_top = det.baseline_from_top

    def _manual_mode(self, path: str, initial=None):
        from .manual_select import ManualSelectDialog
        dlg = ManualSelectDialog(path, self, initial=initial)
        if dlg.exec() != ManualSelectDialog.Accepted:
            return
        if not dlg.result_map:
            return
        self._apply_detected(dlg.result_map)
        self._go_editor()

    # ---------------- importar arquivos (1 letra por arquivo) ----------------
    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Importar imagens de letras", "",
            IMAGE_FILTER + ";;SVG (*.svg)")
        if not paths:
            return
        self._import_single_files(paths)

    def _import_single_files(self, paths):
        added = 0
        unknown = []
        for p in paths:
            ext = os.path.splitext(p)[1].lower()
            if ext == ".svg":
                unknown.append(p)
                continue
            bmp = segment.load_single_glyph(p)
            if bmp is None:
                continue
            ch = self._guess_char(p)
            if ch:
                self.project.set_glyph(ch, bmp)
                added += 1
            else:
                unknown.append(p)
        if unknown:
            QMessageBox.information(
                self, APP_NAME,
                "Alguns arquivos precisam de associação manual (nomeie o arquivo com "
                "a letra, ex.: A.png) ou use 'Desenhar'. SVG ainda não é suportado nesta "
                "versão.")
        if added:
            self._go_editor()

    @staticmethod
    def _guess_char(path: str) -> str:
        name = os.path.splitext(os.path.basename(path))[0]
        if len(name) == 1:
            return name
        # nomes como 'maiusc_A' ou 'letra-A'
        for sep in ("_", "-", " "):
            if sep in name and len(name.rsplit(sep, 1)[-1]) == 1:
                return name.rsplit(sep, 1)[-1]
        return ""

    # ---------------- desenhar ----------------
    def draw_new(self):
        dlg = DrawDialog(self.project.metrics, parent=self)
        dlg.saved.connect(self._on_drawn)
        dlg.exec()
        self._go_editor()

    def draw_existing(self, char: str):
        dlg = DrawDialog(self.project.metrics, char=char, parent=self)
        dlg.saved.connect(self._on_drawn)
        dlg.exec()
        self._go_editor()

    def _draw_for_single(self, bitmap):
        dlg = DrawDialog(self.project.metrics, parent=self)
        dlg.saved.connect(self._on_drawn)
        dlg.exec()
        self._go_editor()

    def _on_drawn(self, char, bitmap, scale, baseline_from_top):
        self.project.set_glyph(char, bitmap)
        g = self.project.glyphs[char]
        g.explicit_scale = scale
        g.explicit_baseline_from_top = baseline_from_top
        if self.editor:
            self.editor.refresh()

    # ---------------- demo ----------------
    def load_demo(self):
        """Carrega a imagem de exemplo da pasta conceitos, se existir."""
        candidates = [
            resource_path("assets", "demo.png"),
            resource_path("modelos_de_fonte", "Fonte_De_Exemplo.png"),
        ]
        for c in candidates:
            if os.path.exists(c):
                self._process_sheet(c)
                return
        QMessageBox.information(self, APP_NAME,
                               "Arquivo de demonstração não encontrado.")

    # ---------------- drag & drop ----------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if not paths:
            return
        if len(paths) == 1:
            self._process_sheet(paths[0])
        else:
            self._import_single_files(paths)
