"""Light/dark palettes and Qt style sheets for the PySide6 front-end.

The palette keys match ``styles.py`` so all three front-ends look the same.
Qt has no ttk-style engine, so the look comes from one generated style sheet
plus an application :class:`QPalette` (the palette also colours placeholders,
native dialogs and the checkbox indicator that the style sheet leaves alone).
"""

from __future__ import annotations

from string import Template

from PySide6.QtGui import QColor, QPalette

LIGHT = {
    "bg": "#f4f5f7",
    "panel": "#ffffff",
    "fg": "#1c2024",
    "muted": "#5b6572",
    "border": "#d8dde4",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "accent_fg": "#ffffff",
    "entry_bg": "#ffffff",
    "entry_fg": "#1c2024",
    "select_bg": "#cfe0ff",
    "danger": "#b42318",
    "success": "#067647",
    "field": "#eef1f5",
    "field_border": "#c9d1db",
}

DARK = {
    "bg": "#15181c",
    "panel": "#1d2127",
    "fg": "#e8ecf1",
    "muted": "#9aa6b2",
    "border": "#2c323a",
    "accent": "#4f8cff",
    "accent_hover": "#6ba0ff",
    "accent_fg": "#0b1220",
    "entry_bg": "#242a31",
    "entry_fg": "#e8ecf1",
    "select_bg": "#33507d",
    "danger": "#ff6b6b",
    "success": "#4ade80",
    "field": "#20252c",
    "field_border": "#343c46",
}


def palette(theme: str) -> dict[str, str]:
    return DARK if theme == "dark" else LIGHT


def build_palette(colors: dict[str, str]) -> QPalette:
    """Application palette: used by native dialogs and placeholder text."""
    result = QPalette()
    result.setColor(QPalette.Window, QColor(colors["bg"]))
    result.setColor(QPalette.WindowText, QColor(colors["fg"]))
    result.setColor(QPalette.Base, QColor(colors["entry_bg"]))
    result.setColor(QPalette.AlternateBase, QColor(colors["field"]))
    result.setColor(QPalette.Text, QColor(colors["entry_fg"]))
    result.setColor(QPalette.PlaceholderText, QColor(colors["muted"]))
    result.setColor(QPalette.Button, QColor(colors["panel"]))
    result.setColor(QPalette.ButtonText, QColor(colors["fg"]))
    result.setColor(QPalette.Highlight, QColor(colors["accent"]))
    result.setColor(QPalette.HighlightedText, QColor(colors["accent_fg"]))
    result.setColor(QPalette.ToolTipBase, QColor(colors["panel"]))
    result.setColor(QPalette.ToolTipText, QColor(colors["fg"]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        result.setColor(QPalette.Disabled, role, QColor(colors["muted"]))
    return result


_QSS = Template(
    """
    QWidget {
        color: ${fg};
        font-family: "Segoe UI", "Noto Sans", sans-serif;
        font-size: 9pt;
    }
    QMainWindow, QDialog, QScrollArea, QStackedWidget {
        background: ${bg};
    }
    QFrame#card {
        background: ${panel};
        border: 1px solid ${border};
        border-radius: 10px;
    }
    QLabel { background: transparent; }
    QLabel#title { font-size: 17pt; font-weight: 600; }
    QLabel#subtitle { color: ${muted}; font-size: 8pt; }
    QLabel#cardTitle { font-size: 11pt; font-weight: 600; }
    QLabel#muted { color: ${muted}; font-size: 8pt; }
    QLabel#counter { color: ${muted}; font-size: 8pt; font-weight: 600; }
    QLabel#index { color: ${muted}; font-size: 8pt; }

    QLineEdit, QComboBox, QPlainTextEdit {
        background: ${entry_bg};
        color: ${entry_fg};
        border: 1px solid ${field_border};
        border-radius: 6px;
        padding: 5px 8px;
        selection-background-color: ${select_bg};
        selection-color: ${fg};
    }
    QLineEdit:hover, QComboBox:hover, QPlainTextEdit:hover {
        border-color: ${muted};
    }
    QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {
        border-color: ${accent};
    }
    QLineEdit:disabled, QComboBox:disabled {
        background: ${field};
        color: ${muted};
        border-color: ${border};
    }
    QComboBox { padding-right: 30px; }
    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: center right;
        width: 28px;
        border: none;
        background: transparent;
    }
    QComboBox QAbstractItemView {
        background: ${entry_bg};
        color: ${entry_fg};
        border: 1px solid ${border};
        selection-background-color: ${select_bg};
        selection-color: ${fg};
        outline: none;
    }
    QPlainTextEdit#json {
        font-family: "Cascadia Mono", "Consolas", monospace;
        font-size: 9pt;
    }

    QPushButton {
        background: ${panel};
        color: ${fg};
        border: 1px solid ${field_border};
        border-radius: 6px;
        padding: 6px 14px;
    }
    QPushButton:hover { background: ${field}; }
    QPushButton:pressed { background: ${border}; }
    QPushButton:disabled {
        background: ${field};
        color: ${muted};
        border-color: ${border};
    }
    QPushButton#accent {
        background: ${accent};
        border-color: ${accent};
        color: ${accent_fg};
        font-weight: 600;
    }
    QPushButton#accent:hover {
        background: ${accent_hover};
        border-color: ${accent_hover};
    }
    QPushButton#danger {
        color: ${danger};
        font-weight: 600;
        padding: 4px 8px;
    }
    QPushButton#danger:hover { background: ${field}; }

    QCheckBox { background: transparent; spacing: 6px; }

    QScrollArea { border: none; }
    QScrollArea > QWidget > QWidget { background: transparent; }

    QScrollBar:vertical {
        background: transparent;
        width: 12px;
        margin: 0px;
    }
    QScrollBar::handle:vertical {
        background: ${field_border};
        border-radius: 5px;
        min-height: 28px;
        margin: 2px;
    }
    QScrollBar::handle:vertical:hover { background: ${muted}; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
        background: transparent;
    }
    QScrollBar:horizontal {
        background: transparent;
        height: 12px;
        margin: 0px;
    }
    QScrollBar::handle:horizontal {
        background: ${field_border};
        border-radius: 5px;
        min-width: 28px;
        margin: 2px;
    }
    QScrollBar::handle:horizontal:hover { background: ${muted}; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0px; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
        background: transparent;
    }

    QStatusBar {
        background: ${bg};
        color: ${muted};
        border-top: 1px solid ${border};
        padding: 2px 6px;
    }
    QStatusBar::item { border: none; }
    """
)


def stylesheet(colors: dict[str, str]) -> str:
    return _QSS.substitute(colors)
