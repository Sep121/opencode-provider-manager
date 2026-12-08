"""ttk theme setup: light and dark palettes for Windows."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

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


def apply_theme(root: tk.Misc, theme: str) -> dict[str, str]:
    """Configure ttk styles for ``theme`` and return the palette used."""
    colors = palette(theme)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(background=colors["bg"])

    style.configure(".", background=colors["bg"], foreground=colors["fg"])
    style.configure("TFrame", background=colors["bg"])
    style.configure("Panel.TFrame", background=colors["panel"])
    style.configure("Card.TFrame", background=colors["panel"])

    style.configure(
        "TLabel", background=colors["bg"], foreground=colors["fg"], font=("Segoe UI", 9)
    )
    style.configure(
        "Panel.TLabel", background=colors["panel"], foreground=colors["fg"]
    )
    style.configure(
        "Card.TLabel", background=colors["panel"], foreground=colors["fg"]
    )
    style.configure(
        "Muted.TLabel",
        background=colors["panel"],
        foreground=colors["muted"],
        font=("Segoe UI", 8),
    )
    style.configure(
        "MutedBg.TLabel",
        background=colors["bg"],
        foreground=colors["muted"],
        font=("Segoe UI", 8),
    )
    style.configure(
        "Header.TLabel",
        background=colors["panel"],
        foreground=colors["fg"],
        font=("Segoe UI Semibold", 10),
    )
    style.configure(
        "Title.TLabel",
        background=colors["bg"],
        foreground=colors["fg"],
        font=("Segoe UI Semibold", 13),
    )
    style.configure(
        "Counter.TLabel",
        background=colors["panel"],
        foreground=colors["muted"],
        font=("Segoe UI Semibold", 9),
    )
    style.configure(
        "Danger.TLabel", background=colors["panel"], foreground=colors["danger"]
    )
    style.configure(
        "Success.TLabel", background=colors["panel"], foreground=colors["success"]
    )

    style.configure(
        "TLabelframe",
        background=colors["panel"],
        bordercolor=colors["border"],
        borderwidth=1,
        relief="solid",
    )
    style.configure(
        "TLabelframe.Label",
        background=colors["panel"],
        foreground=colors["muted"],
        font=("Segoe UI Semibold", 9),
    )

    style.configure(
        "TEntry",
        fieldbackground=colors["entry_bg"],
        foreground=colors["entry_fg"],
        bordercolor=colors["field_border"],
        insertcolor=colors["entry_fg"],
        padding=4,
    )
    style.map(
        "TEntry",
        fieldbackground=[("readonly", colors["field"]), ("disabled", colors["field"])],
        foreground=[("disabled", colors["muted"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=colors["entry_bg"],
        background=colors["entry_bg"],
        foreground=colors["entry_fg"],
        arrowcolor=colors["fg"],
        bordercolor=colors["field_border"],
        padding=4,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", colors["entry_bg"]), ("disabled", colors["field"])],
        foreground=[("readonly", colors["entry_fg"]), ("disabled", colors["muted"])],
        selectbackground=[("readonly", colors["entry_bg"])],
        selectforeground=[("readonly", colors["entry_fg"])],
    )

    style.configure(
        "TButton",
        background=colors["field"],
        foreground=colors["fg"],
        bordercolor=colors["field_border"],
        padding=(10, 5),
        font=("Segoe UI", 9),
    )
    style.map(
        "TButton",
        background=[("pressed", colors["border"]), ("active", colors["field_border"])],
        foreground=[("disabled", colors["muted"])],
    )

    style.configure(
        "Accent.TButton",
        background=colors["accent"],
        foreground=colors["accent_fg"],
        bordercolor=colors["accent"],
        padding=(14, 6),
        font=("Segoe UI Semibold", 9),
    )
    style.map(
        "Accent.TButton",
        background=[("pressed", colors["accent_hover"]), ("active", colors["accent_hover"])],
        foreground=[("disabled", colors["muted"])],
    )

    style.configure(
        "Danger.TButton",
        background=colors["field"],
        foreground=colors["danger"],
        bordercolor=colors["field_border"],
        padding=(6, 2),
        font=("Segoe UI", 9),
    )

    style.configure(
        "TCheckbutton",
        background=colors["panel"],
        foreground=colors["fg"],
        focuscolor=colors["panel"],
    )
    style.map("TCheckbutton", background=[("active", colors["panel"])])

    style.configure(
        "TRadiobutton", background=colors["panel"], foreground=colors["fg"]
    )

    style.configure(
        "TScrollbar",
        background=colors["field"],
        troughcolor=colors["bg"],
        bordercolor=colors["border"],
        arrowcolor=colors["muted"],
    )
    style.map("TScrollbar", background=[("active", colors["field_border"])])

    style.configure("TSeparator", background=colors["border"])

    # Combobox dropdown list is a plain Tk listbox: style it separately.
    root.option_add("*TCombobox*Listbox.background", colors["entry_bg"])
    root.option_add("*TCombobox*Listbox.foreground", colors["entry_fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", colors["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", colors["accent_fg"])

    return colors


def configure_text(widget: tk.Text, colors: dict[str, str], *, mono: bool = True) -> None:
    widget.configure(
        background=colors["entry_bg"],
        foreground=colors["entry_fg"],
        insertbackground=colors["entry_fg"],
        selectbackground=colors["select_bg"],
        selectforeground=colors["fg"],
        highlightbackground=colors["field_border"],
        highlightcolor=colors["accent"],
        highlightthickness=1,
        relief="flat",
        borderwidth=0,
        font=("Consolas", 10) if mono else ("Segoe UI", 9),
        padx=8,
        pady=6,
    )
