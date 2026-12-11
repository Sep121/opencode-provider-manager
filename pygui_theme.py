"""Light/dark themes and fonts for the Dear PyGui front-end.

Dear PyGui is immediate-mode and GPU-rendered, so there is no style sheet:
a theme is a registry of ImGui colours and style variables, bound globally
(or per item for accent/danger buttons).  The palette keys match
``styles.py`` / ``fltk_theme.py`` / ``qt_theme.py`` so all four front-ends
look the same.
"""

from __future__ import annotations

import os

import dearpygui.dearpygui as dpg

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

# Fonts are loaded from the Windows font directory; a missing file falls back
# to Dear PyGui's built-in font instead of failing.
FONT_FILES = {
    "ui": ("segoeui.ttf", 17),
    "heading": ("segoeui.ttf", 19),
    "title": ("segoeui.ttf", 25),
    "mono": ("consola.ttf", 16),
}


def palette(theme: str) -> dict[str, str]:
    return DARK if theme == "dark" else LIGHT


def to_color(hex_color: str, alpha: int = 255) -> list[int]:
    value = hex_color.lstrip("#")
    return [int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha]


def load_fonts() -> dict[str, int]:
    """Register fonts; missing files are simply skipped."""
    fonts: dict[str, int] = {}
    with dpg.font_registry():
        for name, (filename, size) in FONT_FILES.items():
            path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", filename)
            if not os.path.exists(path):
                continue
            fonts[name] = dpg.add_font(path, size)
    return fonts


def build_theme(colors: dict[str, str]) -> int:
    """Global theme: window colours, frames, tables, scrollbars, spacing."""

    def color(key: str, alpha: int = 255) -> list[int]:
        return to_color(colors[key], alpha)

    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(dpg.mvThemeCol_WindowBg, color("bg"))
            dpg.add_theme_color(dpg.mvThemeCol_ChildBg, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_PopupBg, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_Border, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_BorderShadow, [0, 0, 0, 0])
            dpg.add_theme_color(dpg.mvThemeCol_Text, color("fg"))
            dpg.add_theme_color(dpg.mvThemeCol_TextDisabled, color("muted"))
            dpg.add_theme_color(dpg.mvThemeCol_TextSelectedBg, color("select_bg"))
            dpg.add_theme_color(dpg.mvThemeCol_FrameBg, color("entry_bg"))
            dpg.add_theme_color(dpg.mvThemeCol_FrameBgHovered, color("field"))
            dpg.add_theme_color(dpg.mvThemeCol_FrameBgActive, color("field"))
            dpg.add_theme_color(dpg.mvThemeCol_Button, color("field"))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, color("select_bg"))
            dpg.add_theme_color(dpg.mvThemeCol_Header, color("field"))
            dpg.add_theme_color(dpg.mvThemeCol_HeaderHovered, color("select_bg"))
            dpg.add_theme_color(dpg.mvThemeCol_HeaderActive, color("select_bg"))
            dpg.add_theme_color(dpg.mvThemeCol_CheckMark, color("accent"))
            dpg.add_theme_color(dpg.mvThemeCol_Separator, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_SeparatorHovered, color("muted"))
            dpg.add_theme_color(dpg.mvThemeCol_SeparatorActive, color("accent"))
            dpg.add_theme_color(dpg.mvThemeCol_ScrollbarBg, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrab, color("field_border"))
            dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabHovered, color("muted"))
            dpg.add_theme_color(dpg.mvThemeCol_ScrollbarGrabActive, color("muted"))
            dpg.add_theme_color(dpg.mvThemeCol_ResizeGrip, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_ResizeGripHovered, color("muted"))
            dpg.add_theme_color(dpg.mvThemeCol_ResizeGripActive, color("accent"))
            dpg.add_theme_color(dpg.mvThemeCol_TableHeaderBg, color("field"))
            dpg.add_theme_color(dpg.mvThemeCol_TableBorderStrong, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_TableBorderLight, color("border"))
            dpg.add_theme_color(dpg.mvThemeCol_TableRowBg, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_TableRowBgAlt, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_TitleBg, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_TitleBgActive, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_TitleBgCollapsed, color("panel"))
            dpg.add_theme_color(dpg.mvThemeCol_ModalWindowDimBg, [0, 0, 0, 120])
            dpg.add_theme_color(dpg.mvThemeCol_NavHighlight, color("accent"))

            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 16, 12)
            dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 10)
            dpg.add_theme_style(dpg.mvStyleVar_WindowBorderSize, 0)
            dpg.add_theme_style(dpg.mvStyleVar_ChildRounding, 10)
            dpg.add_theme_style(dpg.mvStyleVar_ChildBorderSize, 1)
            dpg.add_theme_style(dpg.mvStyleVar_PopupRounding, 8)
            dpg.add_theme_style(dpg.mvStyleVar_PopupBorderSize, 1)
            dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 6)
            dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 8, 5)
            dpg.add_theme_style(dpg.mvStyleVar_ItemSpacing, 8, 8)
            dpg.add_theme_style(dpg.mvStyleVar_ItemInnerSpacing, 6, 4)
            dpg.add_theme_style(dpg.mvStyleVar_CellPadding, 6, 5)
            dpg.add_theme_style(dpg.mvStyleVar_ScrollbarSize, 12)
            dpg.add_theme_style(dpg.mvStyleVar_ScrollbarRounding, 6)
            dpg.add_theme_style(dpg.mvStyleVar_GrabRounding, 6)
            dpg.add_theme_style(dpg.mvStyleVar_WindowTitleAlign, 0.5, 0.5)
    return theme


def build_accent_theme(colors: dict[str, str]) -> int:
    """Per-item theme for the primary action buttons."""
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvButton):
            dpg.add_theme_color(dpg.mvThemeCol_Button, to_color(colors["accent"]))
            dpg.add_theme_color(
                dpg.mvThemeCol_ButtonHovered, to_color(colors["accent_hover"])
            )
            dpg.add_theme_color(
                dpg.mvThemeCol_ButtonActive, to_color(colors["accent_hover"])
            )
            dpg.add_theme_color(dpg.mvThemeCol_Text, to_color(colors["accent_fg"]))
    return theme


def build_danger_theme(colors: dict[str, str]) -> int:
    """Per-item theme for the small remove buttons."""
    with dpg.theme() as theme:
        with dpg.theme_component(dpg.mvButton):
            dpg.add_theme_color(dpg.mvThemeCol_Text, to_color(colors["danger"]))
            dpg.add_theme_color(dpg.mvThemeCol_Button, to_color(colors["field"]))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, to_color(colors["border"]))
            dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, to_color(colors["border"]))
    return theme
