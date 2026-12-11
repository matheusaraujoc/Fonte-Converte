"""Tema escuro inspirado no VS Code para a interface PySide6."""

# Paleta
BG = "#1e1e1e"          # fundo principal (editor)
BG_PANEL = "#252526"    # paineis laterais
BG_BAR = "#333333"      # barras / cartoes
BG_HOVER = "#2a2d2e"
BORDER = "#3c3c3c"
TEXT = "#d4d4d4"
TEXT_DIM = "#9d9d9d"
ACCENT = "#1f7fd1"      # azul (coerente com o visual VS Code)
ACCENT_HOVER = "#2a90e6"
ACCENT_DIM = "#17496f"
DANGER = "#f44747"
OK = "#4ec9b0"

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Segoe UI Symbol", "Segoe UI Emoji", "Inter", sans-serif;
    font-size: 13px;
    color: {TEXT};
    outline: none;
}}
QWidget#Root, QMainWindow, QStackedWidget {{
    background: {BG};
}}
QWidget#Panel {{
    background: {BG_PANEL};
    border-left: 1px solid {BORDER};
}}
QLabel#Title {{
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
}}
QLabel#H2 {{
    font-size: 16px;
    font-weight: 700;
    color: #ffffff;
}}
QLabel#Dim {{ color: {TEXT_DIM}; }}
QLabel#Section {{
    color: {TEXT_DIM};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}}

QPushButton {{
    background: {BG_BAR};
    border: 1px solid {BORDER};
    border-radius: 3px;
    padding: 8px 14px;
}}
QPushButton:hover {{ background: {BG_HOVER}; border-color: {ACCENT_DIM}; }}
QPushButton:pressed {{ background: {ACCENT_DIM}; }}

QPushButton#Accent {{
    background: {ACCENT};
    border: none;
    color: white;
    font-weight: 600;
    padding: 10px 16px;
}}
QPushButton#Accent:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Link {{
    background: transparent;
    border: none;
    color: {ACCENT_HOVER};
    text-align: left;
    padding: 4px 0;
}}
QPushButton#Link:hover {{ color: white; }}

QFrame#Card {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
    border-radius: 4px;
}}
QFrame#CardActive {{
    background: #16303f;
    border: 1px solid {ACCENT};
    border-radius: 4px;
}}
QFrame#Glyph {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
    border-radius: 3px;
}}
QFrame#Glyph:hover {{ border-color: {ACCENT}; }}

QLineEdit, QSpinBox {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 3px;
    padding: 7px 10px;
    selection-background-color: {ACCENT_DIM};
}}
QLineEdit:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}

QSpinBox {{ padding-right: 20px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    subcontrol-origin: border;
    width: 18px;
    background: {BG_BAR};
    border-left: 1px solid {BORDER};
}}
QSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 3px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 3px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {BG_HOVER}; }}
QSpinBox::up-arrow {{ image: url("__UP__"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("__DOWN__"); width: 10px; height: 10px; }}

QScrollArea {{ border: none; background: {BG}; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}

QScrollBar:vertical {{ background: {BG}; width: 12px; margin: 0; border: none; }}
QScrollBar::handle:vertical {{ background: #4a4a4a; border-radius: 6px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #5a5a5a; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; background: none; border: none; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: {BG}; }}

QScrollBar:horizontal {{ background: {BG}; height: 12px; margin: 0; border: none; }}
QScrollBar::handle:horizontal {{ background: #4a4a4a; border-radius: 6px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: #5a5a5a; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; background: none; border: none; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: {BG}; }}

QTabBar::tab {{
    background: transparent;
    color: {TEXT_DIM};
    padding: 8px 14px;
    border: none;
}}
QTabBar::tab:selected {{ color: white; border-bottom: 2px solid {ACCENT}; }}
QTabWidget::pane {{ border: none; }}

QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::handle:horizontal {{
    background: {ACCENT}; width: 14px; height: 14px;
    margin: -5px 0; border-radius: 7px;
}}
QToolTip {{ background: {BG_BAR}; color: {TEXT}; border: 1px solid {BORDER}; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: 1px solid {BORDER};
    border-radius: 3px;
    background: {BG};
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    image: url("__CHECK__");
}}
"""


_RESOLVED: str | None = None


def build_stylesheet() -> str:
    """Stylesheet final (cacheado), com as setas dos QSpinBox resolvidas em imagens."""
    global _RESOLVED
    if _RESOLVED is not None:
        return _RESOLVED
    try:
        from .ui import icons
        up, down = icons.export_spin_arrows()
        chk = icons.export_check()
        _RESOLVED = (STYLESHEET.replace("__UP__", up).replace("__DOWN__", down)
                     .replace("__CHECK__", chk))
    except Exception:
        _RESOLVED = STYLESHEET
    return _RESOLVED
