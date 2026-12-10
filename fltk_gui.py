"""pyFLTK user interface for OpenCode Provider Manager.

A parallel front-end to the Tkinter ``gui.py``: same layout, same behaviour,
and the same toolkit-free logic modules (``config_manager``,
``provider_builder``, ``validators``).

pyFLTK has no layout managers, so every card positions its children manually
and :meth:`FltkProviderManagerApp.relayout` re-runs whenever the window is
resized or a model row is added/removed.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import fltk

import config_manager
import fltk_theme
import provider_builder
import validators

MAX_MODELS = validators.MAX_MODELS
APP_TITLE = "OpenCode Provider Manager"
APP_VERSION = "1.0.0"

# ---- layout constants (pixels) -----------------------------------------
PAD = 14
HEADER_TOP = 12
TITLE_H = 26
SUBTITLE_H = 18
BODY_TOP = 72
STATUS_H = 24
CARD_PAD = 14
CARD_GAP = 10
LABEL_W = 150
ROW_H = 24
HINT_H = 15
FIELD_GAP = 9
CARD_BODY_TOP = 58
CARD_BODY_TOP_PLAIN = 44
BTN_H = 28
SB_W = 14


# ----------------------------------------------------------------------
# dialogs
# ----------------------------------------------------------------------


def _dialog_text(text: str, width: int = 76) -> str:
    lines: list[str] = []
    for raw in str(text).splitlines():
        if not raw.strip():
            lines.append("")
            continue
        lines.extend(textwrap.wrap(raw, width) or [""])
    return "\n".join(lines)


def show_info(message: str) -> None:
    fltk.fl_message(_dialog_text(message))


def show_error(message: str) -> None:
    fltk.fl_alert(_dialog_text(message))


def ask_yes_no(message: str) -> bool:
    return fltk.fl_choice(_dialog_text(message), "No", "Yes", None) == 1


def _menu_label(text: str) -> str:
    """Escape characters FLTK interprets in menu labels (``/`` opens a submenu)."""
    return text.replace("\\", "\\\\").replace("/", "\\/")


# ----------------------------------------------------------------------
# small building blocks
# ----------------------------------------------------------------------


class Card:
    """A raised panel with a title and an optional subtitle."""

    def __init__(self, app: "FltkProviderManagerApp", title: str, subtitle: str | None = None) -> None:
        self.app = app
        self.group = fltk.Fl_Group(0, 0, 100, 100)
        self.group.box(fltk.FL_UP_BOX)
        app._reg(self.group, "card")
        self.group.begin()

        self.title_box = fltk.Fl_Box(fltk.FL_NO_BOX, CARD_PAD, 12, 600, 22, "")
        self.title_box.copy_label(title)
        self.title_box.labelfont(fltk.FL_HELVETICA | fltk.FL_BOLD)
        self.title_box.labelsize(13)
        self.title_box.align(fltk.FL_ALIGN_LEFT | fltk.FL_ALIGN_INSIDE)
        app._reg(self.title_box, "label")

        self.subtitle_box = None
        if subtitle:
            self.subtitle_box = fltk.Fl_Box(
                fltk.FL_NO_BOX, CARD_PAD, 34, 600, 16, ""
            )
            self.subtitle_box.copy_label(subtitle)
            self.subtitle_box.labelsize(10)
            self.subtitle_box.align(fltk.FL_ALIGN_LEFT | fltk.FL_ALIGN_INSIDE)
            app._reg(self.subtitle_box, "muted")

        # The group is intentionally left open: the caller adds the card's
        # widgets, then calls end().

    def end(self) -> None:
        # Without this FLTK treats the first child as resizable and stretches
        # it whenever the card is resized.
        self.group.resizable(None)
        self.group.end()


class ModelRow:
    """One editable model row inside the models list."""

    INDEX_W = 26
    REMOVE_W = 26
    GAP = 6

    def __init__(self, app: "FltkProviderManagerApp", index: int) -> None:
        self.app = app
        self.widgets: list[object] = []
        self.group = fltk.Fl_Group(0, 0, 100, ROW_H)
        self.group.begin()

        self.index_box = fltk.Fl_Box(fltk.FL_NO_BOX, 2, 0, self.INDEX_W, ROW_H, "")
        self.index_box.copy_label(f"{index}.")
        self.index_box.labelsize(10)
        self.index_box.align(fltk.FL_ALIGN_LEFT | fltk.FL_ALIGN_INSIDE)
        self.widgets.append(self.index_box)
        app._reg(self.index_box, "muted")

        self.name_input = fltk.Fl_Input(0, 0, 100, ROW_H)
        self.name_input.textsize(11)
        self.name_input.when(fltk.FL_WHEN_CHANGED)
        self.name_input.callback(app._on_models_changed)
        self.widgets.append(self.name_input)
        app._reg(self.name_input, "input")

        self.id_input = fltk.Fl_Input(0, 0, 100, ROW_H)
        self.id_input.textsize(11)
        self.id_input.when(fltk.FL_WHEN_CHANGED)
        self.id_input.callback(app._on_models_changed)
        self.widgets.append(self.id_input)
        app._reg(self.id_input, "input")

        self.remove_button = fltk.Fl_Button(0, 0, self.REMOVE_W, ROW_H)
        self.remove_button.copy_label("\u2715")
        self.remove_button.labelsize(11)
        self.remove_button.callback(lambda *_: app.remove_model_row(self))
        self.widgets.append(self.remove_button)
        app._reg(self.remove_button, "danger")

        self.group.resizable(None)
        self.group.end()

    def values(self) -> tuple[str, str]:
        return self.name_input.value().strip(), self.id_input.value().strip()

    def set_index(self, index: int) -> None:
        self.index_box.copy_label(f"{index}.")
        self.index_box.redraw()

    def focus(self) -> None:
        self.name_input.take_focus()

    def layout(self, x: int, y: int, width: int) -> None:
        self.group.resize(x, y, width, ROW_H)
        col_w = (width - self.INDEX_W - self.REMOVE_W - 2 * self.GAP) // 2
        self.index_box.resize(x, y, self.INDEX_W, ROW_H)
        self.name_input.resize(x + self.INDEX_W + self.GAP, y, col_w, ROW_H)
        self.id_input.resize(
            x + self.INDEX_W + self.GAP + col_w + self.GAP, y, col_w, ROW_H
        )
        self.remove_button.resize(x + width - self.REMOVE_W, y, self.REMOVE_W, ROW_H)

    def destroy(self) -> None:
        self.app._unregister(self.widgets)
        self.group.hide()
        parent = self.group.parent()
        if parent is not None:
            parent.remove(self.group)


# ----------------------------------------------------------------------
# windows
# ----------------------------------------------------------------------


class _MainWindow(fltk.Fl_Window):
    def __init__(self, width: int, height: int, title: str, app: "FltkProviderManagerApp") -> None:
        super().__init__(width, height)
        self.copy_label(title)
        self.app = app

    def resize(self, x: int, y: int, w: int, h: int) -> None:
        super().resize(x, y, w, h)
        app = getattr(self, "app", None)
        if app is not None:
            app.relayout()

    def handle(self, event: int) -> int:
        if event == fltk.FL_MOUSEWHEEL:
            app = getattr(self, "app", None)
            if app is not None:
                app.scroll_by(int(-fltk.Fl.event_dy() * 48))
                return 1
        return super().handle(event)


class _PreviewWindow(fltk.Fl_Window):
    def __init__(self, width: int, height: int, title: str, preview: "JsonPreviewWindow") -> None:
        super().__init__(width, height)
        self.copy_label(title)
        self.preview = preview

    def resize(self, x: int, y: int, w: int, h: int) -> None:
        super().resize(x, y, w, h)
        preview = getattr(self, "preview", None)
        if preview is not None:
            preview.layout()

    def handle(self, event: int) -> int:
        if event == fltk.FL_KEYBOARD and fltk.Fl.event_key() == fltk.FL_Escape:
            preview = getattr(self, "preview", None)
            if preview is not None:
                preview.close()
                return 1
        return super().handle(event)


class JsonPreviewWindow:
    """Preview window with masked secrets and clipboard support."""

    def __init__(
        self,
        app: "FltkProviderManagerApp",
        *,
        config: dict[str, Any],
        path: str,
        provider_id: str,
    ) -> None:
        self.app = app
        self.config = config
        self.path = path
        self.revealed = False
        self.themed: list[tuple[object, str]] = []

        self.win = _PreviewWindow(820, 640, f"JSON Preview \u2014 {provider_id}", self)
        width = self.win.w()

        self.lbl_title = self._label("Preview of the merged opencode.json", "label", 13, bold=True)
        self.lbl_path = self._label(str(path), "muted", 10)
        self.chk_reveal = fltk.Fl_Check_Button(0, 0, 150, 24)
        self.chk_reveal.copy_label("Reveal API key")
        self.chk_reveal.labelsize(11)
        self.chk_reveal.callback(self._toggle_reveal)
        self._reg(self.chk_reveal, "check")

        self.txt = fltk.Fl_Text_Display(0, 0, 100, 100)
        self.buf = fltk.Fl_Text_Buffer()
        self.txt.buffer(self.buf)
        self.txt.textfont(fltk.FL_COURIER)
        self.txt.textsize(11)
        self.txt.wrap_mode(fltk.Fl_Text_Display.WRAP_AT_BOUNDS, 0)
        self._reg(self.txt, "text")

        self.lbl_footer = self._label(
            "Nothing is written to disk until you click 'Add / Update Provider'.",
            "muted",
            10,
        )
        self.btn_copy = self._button("Copy to Clipboard", "accent", self.copy, 150)
        self.btn_close = self._button("Close", "button", self.close, 90)

        self.win.end()
        self.layout()
        self.refresh()
        fltk_theme.apply(self.themed, app.theme)
        self.win.show()

    # -- helpers ------------------------------------------------------

    def _reg(self, widget, role: str):
        self.themed.append((widget, role))
        return widget

    def _label(self, text: str, role: str = "label", size: int = 11, bold: bool = False):
        box = fltk.Fl_Box(fltk.FL_NO_BOX, 0, 0, 100, 20, "")
        box.copy_label(text)
        box.labelsize(size)
        if bold:
            box.labelfont(fltk.FL_HELVETICA | fltk.FL_BOLD)
        box.align(fltk.FL_ALIGN_LEFT | fltk.FL_ALIGN_INSIDE)
        return self._reg(box, role)

    def _button(self, text: str, role: str, callback, width: int):
        button = fltk.Fl_Button(0, 0, width, BTN_H)
        button.copy_label(text)
        button.labelsize(11)
        button.callback(callback)
        button.when(fltk.FL_WHEN_RELEASE)
        return self._reg(button, role)

    # -- layout -------------------------------------------------------

    def layout(self) -> None:
        w, h = self.win.w(), self.win.h()
        inner = w - 2 * PAD
        self.lbl_title.resize(PAD, 14, inner - 200, 22)
        self.lbl_path.resize(PAD, 38, inner - 200, 18)
        self.chk_reveal.resize(w - PAD - 150, 20, 150, 24)
        text_top = 66
        text_h = max(120, h - text_top - 62)
        self.txt.resize(PAD, text_top, inner, text_h)
        self.lbl_footer.resize(PAD, h - 46, inner - 320, 20)
        self.btn_copy.resize(w - PAD - 90 - 8 - 150, h - 50, 150, BTN_H)
        self.btn_close.resize(w - PAD - 90, h - 50, 90, BTN_H)
        self.win.redraw()

    # -- actions ------------------------------------------------------

    def refresh(self) -> None:
        text = provider_builder.dumps(self.config, mask=not self.revealed)
        self.buf.text(text)
        self.txt.redraw()

    def _toggle_reveal(self, *_args) -> None:
        self.revealed = bool(self.chk_reveal.value())
        self.refresh()

    def copy(self, *_args) -> None:
        text = self.buf.text()
        fltk.Fl.copy(text, len(text.encode("utf-8")))
        self.app.set_status("JSON copied to the clipboard.")
        if self.revealed:
            show_info(
                "Copied with the API key visible. Be careful where you paste it."
            )

    def close(self, *_args) -> None:
        self.win.hide()
        if self in self.app.preview_windows:
            self.app.preview_windows.remove(self)


# ----------------------------------------------------------------------
# main application
# ----------------------------------------------------------------------


class FltkProviderManagerApp:
    def __init__(self) -> None:
        self.theme = "light"
        self.colors = fltk_theme.palette("light")
        self.settings = config_manager.load_settings()
        self.model_rows: list[ModelRow] = []
        self.themed: list[tuple[object, str]] = []
        self.preview_windows: list[JsonPreviewWindow] = []
        self._default_model_options: list[str] = []
        self.scroll_offset = 0
        self._max_offset = 0
        self._content_height = 0
        self._built = False

        self.win = _MainWindow(1020, 820, f"{APP_TITLE} {APP_VERSION}", self)
        self._build_ui()
        self.win.end()
        self._built = True

        self.apply_theme(str(self.settings.get("theme", "light")))
        self._load_settings_into_form()
        self.add_model_row(focus=False)
        self.on_models_changed()
        self._update_auth_state()
        self.relayout()
        self._fit_and_center()
        self.win.show()

    # -- construction -------------------------------------------------

    def _reg(self, widget, role: str):
        self.themed.append((widget, role))
        return widget

    def _unregister(self, widgets) -> None:
        doomed = {id(widget) for widget in widgets}
        self.themed = [(w, role) for (w, role) in self.themed if id(w) not in doomed]

    def _label(self, text: str, role: str = "label", size: int = 11, bold: bool = False):
        box = fltk.Fl_Box(fltk.FL_NO_BOX, 0, 0, 100, 20, "")
        box.copy_label(text)
        box.labelsize(size)
        if bold:
            box.labelfont(fltk.FL_HELVETICA | fltk.FL_BOLD)
        box.align(fltk.FL_ALIGN_LEFT | fltk.FL_ALIGN_INSIDE)
        return self._reg(box, role)

    def _hint(self, text: str):
        return self._label(text, "muted", 10)

    def _input(self):
        widget = fltk.Fl_Input(0, 0, 100, ROW_H)
        widget.textsize(11)
        widget.when(fltk.FL_WHEN_CHANGED)
        return self._reg(widget, "input")

    def _choice(self, items: tuple[str, ...], selected: str | None = None):
        widget = fltk.Fl_Choice(0, 0, 100, ROW_H)
        widget._items = list(items)
        for item in items:
            widget.add(_menu_label(item))
        widget.textsize(11)
        widget.labelsize(11)
        widget.when(fltk.FL_WHEN_CHANGED)
        self._reg(widget, "choice")
        self._set_choice_text(widget, selected if selected is not None else (items[0] if items else ""))
        return widget

    def _button(self, text: str, role: str, callback, width: int):
        button = fltk.Fl_Button(0, 0, width, BTN_H)
        button.copy_label(text)
        button.labelsize(11)
        button.callback(callback)
        button.when(fltk.FL_WHEN_RELEASE)
        return self._reg(button, role)

    def _build_ui(self) -> None:
        width, height = self.win.w(), self.win.h()
        self._reg(self.win, "window")

        self.lbl_title = self._label(APP_TITLE, "label", 17, bold=True)
        self.lbl_subtitle = self._label(
            "Add custom OpenAI-compatible providers to your OpenCode configuration.",
            "muted",
            11,
        )
        self.lbl_theme = self._label("Theme:", "muted", 11)
        self.btn_theme = self._button("Dark mode", "button", self.toggle_theme, 130)

        content_w = width - 2 * PAD - SB_W
        view_h = height - BODY_TOP - STATUS_H - 8
        self.viewport = fltk.Fl_Group(PAD, BODY_TOP, content_w, view_h)
        self.viewport.box(fltk.FL_FLAT_BOX)
        self.viewport.clip_children(1)
        self.viewport.resizable(None)
        self._reg(self.viewport, "scroll")
        self.viewport.begin()

        self.card_provider = self._build_provider_card()
        self.card_models = self._build_models_card()
        self.card_config = self._build_config_card()
        self.card_actions = self._build_actions_card()

        self.viewport.end()

        self.scrollbar = fltk.Fl_Scrollbar(PAD + content_w, BODY_TOP, SB_W, view_h)
        self.scrollbar.callback(self._on_scrollbar)
        self._reg(self.scrollbar, "scrollbar")

        self.lbl_status = self._label("Ready.", "muted", 11)

    # ---- card 1: provider ----
    def _build_provider_card(self) -> Card:
        card = Card(
            self,
            "Provider",
            "Fields marked * are required. The provider name becomes the provider ID.",
        )

        self.lbl_provider_name = self._label("Provider name *")
        self.in_provider_name = self._input()
        self.in_provider_name.callback(self._on_provider_name_changed)
        self.hint_provider_name = self._hint("e.g. manageit")

        self.lbl_display_name = self._label("Display name")
        self.in_display_name = self._input()
        self.hint_display_name = self._hint("e.g. ManageIt API (defaults to provider name)")

        self.lbl_base_url = self._label("Base URL *")
        self.in_base_url = self._input()
        self.hint_base_url = self._hint("e.g. https://ai.manageit.dev/api/v1")

        self.lbl_api_key = self._label("API key *")
        self.key_group = fltk.Fl_Group(0, 0, 100, ROW_H)
        self.key_group.begin()
        self.in_api_key = self._input()
        self.in_api_key.type(fltk.FL_SECRET_INPUT)
        self.in_api_key.callback(self._on_api_key_changed)
        self.chk_show = fltk.Fl_Check_Button(0, 0, 84, ROW_H)
        self.chk_show.copy_label("Show")
        self.chk_show.labelsize(11)
        self.chk_show.callback(self._toggle_key_visibility)
        self._reg(self.chk_show, "check")
        self.key_group.resizable(None)
        self.key_group.end()
        self.hint_api_key = self._hint(
            "Stored only in your local opencode.json (plain text)."
        )

        self.lbl_auth = self._label("Authentication *")
        self.ch_auth = self._choice(provider_builder.AUTH_METHODS)
        self.ch_auth.callback(self._update_auth_state)

        self.lbl_custom_header = self._label("Custom header name")
        self.in_custom_header = self._input()

        self.lbl_api_type = self._label("API type *")
        self.ch_api_type = self._choice(
            tuple(provider_builder.API_SHAPES), provider_builder.API_CHAT
        )
        self.hint_api_type = self._hint(
            "Use Responses API if the provider rejects /chat/completions "
            "(error mentioning /v1/responses)."
        )

        card.end()
        return card

    # ---- card 2: models ----
    def _build_models_card(self) -> Card:
        card = Card(
            self,
            "Models",
            "Display name is shown in OpenCode; model ID is sent to the API. Maximum 30.",
        )
        self.btn_add_model = self._button(
            "+  Add Model", "accent", lambda *_: self.add_model_row(), 120
        )
        self.lbl_model_counter = self._label("0/30 Models", "muted", 11)
        self.lbl_model_counter.align(fltk.FL_ALIGN_RIGHT | fltk.FL_ALIGN_INSIDE)
        self.lbl_col_name = self._hint("   Display name")
        self.lbl_col_id = self._hint("Model ID")
        card.end()
        return card

    # ---- card 3: configuration ----
    def _build_config_card(self) -> Card:
        card = Card(
            self,
            "OpenCode configuration",
            "Existing settings, providers and agents are always preserved.",
        )
        self.lbl_config_path = self._label("Configuration file")
        self.in_config_path = self._input()
        self.btn_browse = self._button("Browse\u2026", "button", self.browse_config, 90)
        self.btn_default_path = self._button(
            "Use default", "button", self.use_default_config_path, 104
        )
        self.hint_config_path = self._hint(
            "A timestamped backup is created before every write."
        )

        self.lbl_default_model = self._label("Default model")
        self.ch_default_model = self._choice(())
        self.btn_clear_model = self._button(
            "Clear", "button", self._clear_default_model, 70
        )
        self.hint_default_model = self._hint(
            "Optional. Leave empty to keep the current default model unchanged."
        )
        card.end()
        return card

    # ---- card 4: actions ----
    def _build_actions_card(self) -> Card:
        card = Card(self, "Actions")
        self.btn_preview = self._button("Preview JSON", "button", self.preview_json, 112)
        self.btn_save = self._button(
            "Add / Update Provider", "accent", self.save_provider, 168
        )
        self.btn_validate = self._button(
            "Validate Configuration", "button", self.validate_configuration, 160
        )
        self.btn_folder = self._button(
            "Open Configuration Folder", "button", self.open_config_folder, 190
        )
        self.btn_clear = self._button("Clear Form", "button", self.clear_form, 100)
        card.end()
        return card

    # -- layout -------------------------------------------------------

    def relayout(self) -> None:
        if not self._built:
            return
        w, h = self.win.w(), self.win.h()
        inner = w - 2 * PAD

        self.lbl_title.resize(PAD, HEADER_TOP, inner - 330, TITLE_H)
        self.lbl_subtitle.resize(PAD, HEADER_TOP + TITLE_H + 2, inner - 330, SUBTITLE_H)
        self.btn_theme.resize(w - PAD - 130, HEADER_TOP + 6, 130, BTN_H)
        self.lbl_theme.resize(w - PAD - 130 - 52, HEADER_TOP + 12, 44, 20)

        content_w = max(320, inner - SB_W)
        view_h = max(140, h - BODY_TOP - STATUS_H - 8)
        self.viewport.resize(PAD, BODY_TOP, content_w, view_h)
        self.scrollbar.resize(PAD + content_w, BODY_TOP, SB_W, view_h)

        cards = (
            (self.card_provider, self._layout_provider_card),
            (self.card_models, self._layout_models_card),
            (self.card_config, self._layout_config_card),
            (self.card_actions, self._layout_actions_card),
        )

        # Pass 1: measure.  Children are placed at a throw-away origin; only
        # the returned card heights matter.
        heights = [layout(0, 0, content_w) for _card, layout in cards]
        total = sum(heights) + CARD_GAP * (len(cards) - 1)
        self._content_height = total

        self._max_offset = max(0, total - view_h)
        self.scroll_offset = max(0, min(self.scroll_offset, self._max_offset))
        self.scrollbar.value(self.scroll_offset, view_h, 0, max(total, view_h))
        self.scrollbar.redraw()

        # Pass 2: place cards and their children in absolute window
        # coordinates (FLTK does not offset children by their parent).
        y = BODY_TOP - self.scroll_offset
        for (card, layout), height in zip(cards, heights):
            card.group.resize(PAD, y, content_w, height)
            card.title_box.resize(
                PAD + CARD_PAD, y + 12, content_w - 2 * CARD_PAD, 22
            )
            if card.subtitle_box is not None:
                card.subtitle_box.resize(
                    PAD + CARD_PAD, y + 34, content_w - 2 * CARD_PAD, 16
                )
            layout(PAD, y, content_w)
            y += height + CARD_GAP

        self.lbl_status.resize(PAD, h - STATUS_H - 2, inner, STATUS_H)
        self.win.redraw()

    def _layout_provider_card(self, ox: int, oy: int, width: int) -> int:
        x0 = ox + CARD_PAD
        xw = x0 + LABEL_W + 12
        ww = width - LABEL_W - 12 - 2 * CARD_PAD
        y = oy + CARD_BODY_TOP

        def field(label, widget, hint=None, height: int = ROW_H) -> None:
            nonlocal y
            label.resize(x0, y + 3, LABEL_W, 20)
            widget.resize(xw, y, ww, height)
            y += height
            if hint is not None:
                hint.resize(xw, y + 2, ww, HINT_H)
                y += HINT_H + 2
            y += FIELD_GAP

        field(self.lbl_provider_name, self.in_provider_name, self.hint_provider_name)
        field(self.lbl_display_name, self.in_display_name, self.hint_display_name)
        field(self.lbl_base_url, self.in_base_url, self.hint_base_url)

        key_y = y
        field(self.lbl_api_key, self.key_group, self.hint_api_key)
        self.in_api_key.resize(xw, key_y, ww - 92, ROW_H)
        self.chk_show.resize(xw + ww - 84, key_y, 84, ROW_H)

        field(self.lbl_auth, self.ch_auth)
        field(self.lbl_custom_header, self.in_custom_header)
        field(self.lbl_api_type, self.ch_api_type, self.hint_api_type)
        return (y - oy) + CARD_PAD

    def _layout_models_card(self, ox: int, oy: int, width: int) -> int:
        y = oy + CARD_BODY_TOP
        self.btn_add_model.resize(ox + CARD_PAD, y, 120, BTN_H)
        self.lbl_model_counter.resize(ox + width - CARD_PAD - 130, y + 5, 130, 18)
        y += BTN_H + 10

        inner = width - 2 * CARD_PAD
        gap = ModelRow.GAP
        col_w = (inner - ModelRow.INDEX_W - ModelRow.REMOVE_W - 2 * gap) // 2
        self.lbl_col_name.resize(
            ox + CARD_PAD + ModelRow.INDEX_W + gap, y, col_w, 16
        )
        self.lbl_col_id.resize(
            ox + CARD_PAD + ModelRow.INDEX_W + gap + col_w + gap, y, col_w, 16
        )
        y += 16 + 6

        for row in self.model_rows:
            row.layout(ox + CARD_PAD, y, inner)
            y += ROW_H + 2
        return (y - oy) + CARD_PAD

    def _layout_config_card(self, ox: int, oy: int, width: int) -> int:
        x0 = ox + CARD_PAD
        xw = x0 + LABEL_W + 12
        ww = width - LABEL_W - 12 - 2 * CARD_PAD
        y = oy + CARD_BODY_TOP

        browse_w, default_w, gap = 90, 104, 6
        path_w = ww - browse_w - default_w - 2 * gap
        self.lbl_config_path.resize(x0, y + 3, LABEL_W, 20)
        self.in_config_path.resize(xw, y, path_w, ROW_H)
        self.btn_browse.resize(xw + path_w + gap, y, browse_w, ROW_H)
        self.btn_default_path.resize(
            xw + path_w + gap + browse_w + gap, y, default_w, ROW_H
        )
        y += ROW_H + 2
        self.hint_config_path.resize(xw, y, ww, HINT_H)
        y += HINT_H + FIELD_GAP + 6

        clear_w = 70
        self.lbl_default_model.resize(x0, y + 3, LABEL_W, 20)
        self.ch_default_model.resize(xw, y, ww - clear_w - gap, ROW_H)
        self.btn_clear_model.resize(xw + ww - clear_w, y, clear_w, ROW_H)
        y += ROW_H + 2
        self.hint_default_model.resize(xw, y, ww, HINT_H)
        return (y - oy) + HINT_H + CARD_PAD

    def _layout_actions_card(self, ox: int, oy: int, width: int) -> int:
        y = oy + CARD_BODY_TOP_PLAIN
        x = ox + CARD_PAD
        gap = 8
        for button in (
            self.btn_preview,
            self.btn_save,
            self.btn_validate,
            self.btn_folder,
        ):
            button.resize(x, y, button.w(), BTN_H)
            x += button.w() + gap
        self.btn_clear.resize(ox + width - CARD_PAD - 100, y, 100, BTN_H)
        return (y - oy) + BTN_H + CARD_PAD

    # -- scrolling ----------------------------------------------------

    def _on_scrollbar(self, *_args) -> None:
        self.scroll_offset = int(self.scrollbar.value())
        self.relayout()

    def scroll_by(self, delta: int) -> None:
        target = max(0, min(int(self.scroll_offset + delta), self._max_offset))
        if target != self.scroll_offset:
            self.scroll_offset = target
            self.relayout()

    def _fit_and_center(self) -> None:
        try:
            sx, sy, sw, sh = fltk.Fl.screen_work_area()
        except Exception:
            sx, sy, sw, sh = 0, 0, 1920, 1040

        width = min(1040, max(880, sw - 120))
        needed = self._content_height + BODY_TOP + STATUS_H + 20
        height = max(640, min(needed, sh - 80))
        x = sx + max((sw - width) // 2, 0)
        y = sy + max((sh - height) // 2 - 20, 0)

        self.win.resize(x, y, width, height)
        self.win.size_range(min(880, width), min(620, height))
        self.relayout()

    # -- theme --------------------------------------------------------

    def apply_theme(self, theme: str) -> None:
        self.theme = "dark" if theme == "dark" else "light"
        self.colors = fltk_theme.apply(self.themed, self.theme)
        self.btn_theme.copy_label("Light mode" if self.theme == "dark" else "Dark mode")
        self.win.redraw()

    def toggle_theme(self, *_args) -> None:
        self.apply_theme("light" if self.theme == "dark" else "dark")
        self.settings["theme"] = self.theme
        config_manager.save_settings(self.settings)

    # -- choices ------------------------------------------------------

    @staticmethod
    def _choice_text(choice) -> str:
        items = getattr(choice, "_items", [])
        index = choice.value()
        if 0 <= index < len(items):
            return items[index].strip()
        return ""

    @staticmethod
    def _set_choice_text(choice, text: str) -> None:
        items = getattr(choice, "_items", [])
        text = (text or "").strip()
        for index, item in enumerate(items):
            if item.strip() == text:
                choice.value(index)
                return
        choice.value(-1)

    # -- models -------------------------------------------------------

    def add_model_row(self, focus: bool = True) -> None:
        if len(self.model_rows) >= MAX_MODELS:
            show_info(f"You can add at most {MAX_MODELS} models per provider.")
            return
        self.card_models.group.begin()
        row = ModelRow(self, len(self.model_rows) + 1)
        self.card_models.group.end()
        self.model_rows.append(row)
        if focus:
            row.focus()
        self.relayout()
        self.on_models_changed()

    def remove_model_row(self, row: ModelRow) -> None:
        if row not in self.model_rows:
            return
        if len(self.model_rows) == 1:
            if not ask_yes_no("This is the last model row. Clear it instead of removing it?"):
                return
            row.name_input.value("")
            row.id_input.value("")
            self.on_models_changed()
            return
        index = self.model_rows.index(row)
        self.model_rows.pop(index)
        row.destroy()
        self._renumber_rows()
        self.relayout()
        self.on_models_changed()

    def _renumber_rows(self) -> None:
        for index, row in enumerate(self.model_rows, start=1):
            row.set_index(index)

    def _on_models_changed(self, *_args) -> None:
        self.on_models_changed()

    def _on_provider_name_changed(self, *_args) -> None:
        self._refresh_default_model_options()

    def _on_api_key_changed(self, *_args) -> None:
        pass  # intentionally no logging of key material

    def on_models_changed(self) -> None:
        count = len(self.model_rows)
        self.lbl_model_counter.copy_label(f"{count}/{MAX_MODELS} Models")
        self.lbl_model_counter.redraw()
        if count >= MAX_MODELS:
            self.btn_add_model.deactivate()
        else:
            self.btn_add_model.activate()
        self._refresh_default_model_options()

    def _refresh_default_model_options(self) -> None:
        provider_id = self.in_provider_name.value().strip()
        current = self._choice_text(self.ch_default_model)
        options: list[str] = []
        seen: set[str] = set()
        for row in self.model_rows:
            _name, model_id = row.values()
            if not model_id:
                continue
            key = provider_builder.derive_model_key(model_id, provider_id)
            if not key:
                continue
            ref = (
                provider_builder.build_default_model_ref(provider_id, key)
                if provider_id
                else key
            )
            if ref in seen:
                continue
            seen.add(ref)
            options.append(ref)

        self._default_model_options = options
        self.ch_default_model.clear()
        for option in options:
            self.ch_default_model.add(_menu_label(option))
        self.ch_default_model._items = options
        if current in options:
            self._set_choice_text(self.ch_default_model, current)
        else:
            self.ch_default_model.value(-1)
        self.ch_default_model.redraw()

    def _clear_default_model(self, *_args) -> None:
        self.ch_default_model.value(-1)
        self.ch_default_model.redraw()

    def collect_models(self) -> list[tuple[str, str]]:
        return [row.values() for row in self.model_rows if any(row.values())]

    # -- auth / key ---------------------------------------------------

    def _update_auth_state(self, *_args) -> None:
        is_custom = self._choice_text(self.ch_auth) == provider_builder.AUTH_CUSTOM
        if is_custom:
            self.in_custom_header.activate()
        else:
            self.in_custom_header.deactivate()

    def _toggle_key_visibility(self, *_args) -> None:
        self.in_api_key.type(
            fltk.FL_NORMAL_INPUT if self.chk_show.value() else fltk.FL_SECRET_INPUT
        )
        self.in_api_key.redraw()

    # -- validation ---------------------------------------------------

    def validate_form(self) -> tuple[bool, list[str]]:
        errors: list[str] = []

        for check, value in (
            (validators.validate_provider_id, self.in_provider_name.value()),
            (validators.validate_display_name, self.in_display_name.value()),
            (validators.validate_url, self.in_base_url.value()),
            (validators.validate_api_key, self.in_api_key.value()),
        ):
            message = check(value)
            if message:
                errors.append(message)

        if self._choice_text(self.ch_auth) == provider_builder.AUTH_CUSTOM:
            message = validators.validate_header_name(self.in_custom_header.value())
            if message:
                errors.append(message)

        errors.extend(validators.validate_models(self.collect_models()))

        path_message = validators.validate_config_path(self.in_config_path.value())
        if path_message:
            errors.append(path_message)

        return (not errors), errors

    def _show_errors(self, errors: list[str]) -> None:
        show_error("Please fix the following:\n\n" + "\n".join(f"\u2022 {e}" for e in errors))

    # -- build config -------------------------------------------------

    def build_provider_entry(self) -> dict[str, Any]:
        return provider_builder.build_provider_entry(
            provider_id=self.in_provider_name.value(),
            display_name=self.in_display_name.value(),
            base_url=self.in_base_url.value(),
            api_key=self.in_api_key.value(),
            auth_method=self._choice_text(self.ch_auth),
            models=self.collect_models(),
            custom_header_name=self.in_custom_header.value(),
            api_shape=self._choice_text(self.ch_api_type),
        )

    def build_merged_config(self) -> tuple[dict[str, Any], Any, str]:
        provider_id = self.in_provider_name.value().strip()
        path = self.in_config_path.value().strip()
        existing = config_manager.read_config(path)
        entry = self.build_provider_entry()

        default_model = self._choice_text(self.ch_default_model) or None
        result = config_manager.merge_provider(
            existing,
            provider_id,
            entry,
            default_model=default_model,
        )
        return result.config, result, path

    # -- actions ------------------------------------------------------

    def preview_json(self, *_args) -> None:
        ok, errors = self.validate_form()
        if not ok:
            self._show_errors(errors)
            return
        try:
            config, result, path = self.build_merged_config()
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return
        except ValueError as error:
            show_error(str(error))
            return

        window = JsonPreviewWindow(
            self,
            config=config,
            path=path,
            provider_id=result.provider_id,
        )
        self.preview_windows.append(window)
        self.set_status("Preview generated (API key masked).")

    def save_provider(self, *_args) -> None:
        ok, errors = self.validate_form()
        if not ok:
            self._show_errors(errors)
            return

        path = self.in_config_path.value().strip()
        provider_id = self.in_provider_name.value().strip()

        try:
            existing = config_manager.read_config(path)
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return

        existing_hit = config_manager.find_provider(existing, provider_id)
        if existing_hit is not None:
            section, entry = existing_hit
            models_count = len(entry.get("models") or {})
            warning = (
                f"A provider with the ID '{provider_id}' already exists "
                f"in '{section}' ({models_count} model(s)).\n\n"
                "Updating replaces its name, package, settings, headers and models. "
                "All other providers and settings are preserved.\n\n"
                "Continue and update this provider?"
            )
            if not ask_yes_no(warning):
                self.set_status("Update cancelled.")
                return

        try:
            config, result, _path = self.build_merged_config()
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return
        except ValueError as error:
            show_error(str(error))
            return

        try:
            backup = config_manager.save_config(path, config)
        except (OSError, config_manager.ConfigError) as error:
            show_error(f"Could not save configuration\n\nThe configuration was not written.\n\n{error}")
            self.set_status("Save failed.")
            return

        self.settings["last_config_path"] = path
        config_manager.save_settings(self.settings)

        action = "updated" if result.replaced_existing else "added"
        lines = [f"Provider '{provider_id}' {action} successfully.", ""]
        lines.append(f"File: {path}")
        if backup:
            lines.append(f"Backup: {backup.name}")
        if result.deprecated_hit:
            lines.append("")
            lines.append(
                "Note: this provider lives under the deprecated 'provider' key. "
                "OpenCode 2.x still reads it, but consider migrating it to 'providers'."
            )
        default_model = self._choice_text(self.ch_default_model)
        if default_model:
            lines.append(f"Default model set to: {default_model}")
        else:
            lines.append("Existing default model left unchanged.")

        show_info("\n".join(lines))
        self.set_status(f"Provider '{provider_id}' {action}.")

    def validate_configuration(self, *_args) -> None:
        path = self.in_config_path.value().strip()
        path_message = validators.validate_config_path(path)
        if path_message:
            self._show_errors([path_message])
            return

        file_path = Path(path)
        if not file_path.exists():
            show_info(
                f"{path}\n\ndoes not exist yet. "
                "It will be created when you save a provider."
            )
            return

        try:
            config = config_manager.read_config(path)
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return

        providers_modern = (
            config.get("providers") if isinstance(config.get("providers"), dict) else {}
        )
        providers_legacy = (
            config.get("provider") if isinstance(config.get("provider"), dict) else {}
        )
        total = len(providers_modern) + len(providers_legacy)

        lines = [
            "The configuration file is valid JSON.",
            "",
            f"Providers (modern 'providers'): {len(providers_modern)}",
            f"Providers (deprecated 'provider'): {len(providers_legacy)}",
            f"Total providers: {total}",
            f"Default model: {config.get('model', '(not set)')}",
        ]

        overlaps = set(providers_modern) & set(providers_legacy)
        if overlaps:
            lines.extend(
                [
                    "",
                    "Warning: these provider IDs appear in both sections: "
                    + ", ".join(sorted(overlaps)),
                ]
            )

        show_info("\n".join(lines))
        self.set_status("Configuration validated.")

    def _handle_config_error(self, error: config_manager.ConfigError) -> None:
        path = error.path or self.in_config_path.value().strip()
        show_error(f"Invalid configuration file\n\n{error}\n\nThe file was NOT modified.")
        self.set_status("Configuration error - nothing was written.")
        if path and Path(path).exists():
            if ask_yes_no("Open the file in your default editor to repair it manually?"):
                self._open_path(Path(path))

    def browse_config(self, *_args) -> None:
        current = Path(
            self.in_config_path.value().strip() or config_manager.default_config_path()
        )
        chooser = fltk.Fl_Native_File_Chooser()
        chooser.title("Select or create opencode.json")
        chooser.type(fltk.Fl_Native_File_Chooser.BROWSE_SAVE_FILE)
        try:
            if current.parent.exists():
                chooser.directory(str(current.parent))
            chooser.preset_file(current.name)
            chooser.filter("OpenCode configuration\t*.json\nAll files\t*.*")
            chooser.options(fltk.Fl_Native_File_Chooser.SAVEAS_CONFIRM)
            result = chooser.show()
            chosen = chooser.filename() if result == 0 else None
        except Exception:
            chosen = fltk.fl_input("Configuration file path:", str(current))

        if chosen:
            self.in_config_path.value(chosen)
            self.settings["last_config_path"] = chosen
            config_manager.save_settings(self.settings)
            self.set_status(f"Configuration path set to {chosen}")

    def use_default_config_path(self, *_args) -> None:
        self.in_config_path.value(str(config_manager.default_config_path()))
        self.set_status("Using the default OpenCode configuration path.")

    def open_config_folder(self, *_args) -> None:
        path = Path(
            self.in_config_path.value().strip() or config_manager.default_config_path()
        )
        folder = path.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            show_error(f"Cannot open folder\n\n{folder}\n\n{error}")
            return
        self._open_path(folder)

    @staticmethod
    def _open_path(path: Path) -> None:
        try:
            if sys.platform.startswith("win"):
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError:
            pass

    def clear_form(self, *_args) -> None:
        if not ask_yes_no("Clear all provider fields and models?"):
            return
        self.in_provider_name.value("")
        self.in_display_name.value("")
        self.in_base_url.value("")
        self.in_api_key.value("")
        self.in_custom_header.value("")
        self._set_choice_text(self.ch_auth, provider_builder.AUTH_BEARER)
        self._set_choice_text(self.ch_api_type, provider_builder.API_CHAT)
        self.ch_default_model.value(-1)
        self.chk_show.value(0)
        self.in_api_key.type(fltk.FL_SECRET_INPUT)

        for row in list(self.model_rows):
            row.destroy()
        self.model_rows.clear()
        self.add_model_row(focus=False)
        self._update_auth_state()
        self.relayout()
        self.on_models_changed()
        self.set_status("Form cleared.")

    # -- settings -----------------------------------------------------

    def _load_settings_into_form(self) -> None:
        last_path = self.settings.get("last_config_path")
        if last_path:
            self.in_config_path.value(str(last_path))
        else:
            self.in_config_path.value(str(config_manager.default_config_path()))

    def set_status(self, message: str) -> None:
        self.lbl_status.copy_label(message)
        self.lbl_status.redraw()


def run() -> FltkProviderManagerApp:
    fltk_theme.setup()
    app = FltkProviderManagerApp()
    fltk.Fl.run()
    return app


if __name__ == "__main__":
    run()
