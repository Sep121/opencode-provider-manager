"""Light/dark palettes and widget theming for the pyFLTK front-end.

pyFLTK has no style engine, so widgets register a role when they are created
and :func:`apply` recolours them by role whenever the theme changes.
"""

from __future__ import annotations

from typing import Iterable

import fltk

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


def rgb(hex_color: str) -> int:
    """Convert ``#rrggbb`` to an FLTK packed colour."""
    value = hex_color.lstrip("#")
    return fltk.fl_rgb_color(
        int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    )


def setup() -> None:
    """One-time global setup: scheme and the Windows UI font."""
    try:
        fltk.Fl.scheme("gtk+")
    except Exception:
        pass
    try:
        fltk.Fl.set_font(fltk.FL_HELVETICA, "Segoe UI")
    except Exception:
        pass


def _set(widget, name: str, value) -> None:
    setter = getattr(widget, name, None)
    if setter is None:
        return
    try:
        setter(value)
    except Exception:
        pass


def apply(entries: Iterable[tuple[object, str]], theme: str) -> dict[str, str]:
    """Recolour every registered widget and return the palette used."""
    colors = palette(theme)
    bg = rgb(colors["bg"])
    panel = rgb(colors["panel"])
    fg = rgb(colors["fg"])
    muted = rgb(colors["muted"])
    accent = rgb(colors["accent"])
    accent_fg = rgb(colors["accent_fg"])
    entry_bg = rgb(colors["entry_bg"])
    entry_fg = rgb(colors["entry_fg"])
    select_bg = rgb(colors["select_bg"])
    field = rgb(colors["field"])
    danger = rgb(colors["danger"])

    try:
        fltk.Fl.background(bg)
        fltk.Fl.background2(panel)
        fltk.Fl.foreground(fg)
    except Exception:
        pass

    for widget, role in list(entries):
        try:
            if role == "window":
                _set(widget, "color", bg)
            elif role in ("scroll", "content"):
                _set(widget, "color", bg)
                _set(widget, "selection_color", bg)
            elif role == "scrollbar":
                _set(widget, "color", field)
                _set(widget, "selection_color", muted)
            elif role == "card":
                _set(widget, "color", panel)
            elif role in ("title", "header"):
                _set(widget, "color", panel)
                _set(widget, "labelcolor", fg)
            elif role == "label":
                _set(widget, "color", panel)
                _set(widget, "labelcolor", fg)
            elif role == "muted":
                _set(widget, "color", panel)
                _set(widget, "labelcolor", muted)
            elif role == "muted_bg":
                _set(widget, "color", bg)
                _set(widget, "labelcolor", muted)
            elif role in ("input", "choice"):
                _set(widget, "color", entry_bg)
                _set(widget, "textcolor", entry_fg)
                _set(widget, "selection_color", select_bg)
                _set(widget, "labelcolor", fg)
            elif role == "check":
                _set(widget, "color", panel)
                _set(widget, "selection_color", accent)
                _set(widget, "labelcolor", fg)
            elif role == "button":
                _set(widget, "color", field)
                _set(widget, "selection_color", accent)
                _set(widget, "labelcolor", fg)
            elif role == "accent":
                _set(widget, "color", accent)
                _set(widget, "selection_color", rgb(colors["accent_hover"]))
                _set(widget, "labelcolor", accent_fg)
            elif role == "danger":
                _set(widget, "color", field)
                _set(widget, "selection_color", danger)
                _set(widget, "labelcolor", danger)
            elif role == "text":
                _set(widget, "color", entry_bg)
                _set(widget, "textcolor", entry_fg)
                _set(widget, "selection_color", select_bg)
        except Exception:
            # Widgets from removed model rows may already be gone.
            continue

    return colors
