"""Dear PyGui user interface for OpenCode Provider Manager.

This is the fourth front-end next to Tkinter (``gui.py``), pyFLTK
(``fltk_gui.py``) and PySide6 (``qt_gui.py``).  It mirrors the same four
cards and reuses ``config_manager.py``, ``provider_builder.py`` and
``validators.py`` unchanged, so validation, merging, backups and atomic
writes behave the same.

Dear PyGui is immediate-mode, so there are no native message boxes: errors,
confirmations and the JSON preview are modal Dear PyGui windows, and the file
picker is Dear PyGui's own ``file_dialog``.  Confirmation flows are written as
callbacks (``on_yes``) instead of blocking calls.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import dearpygui.dearpygui as dpg

import config_manager
import provider_builder
import pygui_theme
import validators

MAX_MODELS = validators.MAX_MODELS
APP_TITLE = "OpenCode Provider Manager"
APP_VERSION = "1.0.0"

VIEWPORT_WIDTH = 1020
VIEWPORT_HEIGHT = 900
LABEL_WIDTH = 150


class ProviderManagerApp:
    def __init__(self) -> None:
        self.settings = config_manager.load_settings()
        self.theme = "light"
        self.colors = pygui_theme.palette(self.theme)
        self.model_rows: list[dict[str, Any]] = []
        self.muted_items: list[int] = []
        self.accent_buttons: list[int] = []
        self.danger_buttons: list[int] = []

        self.fonts = pygui_theme.load_fonts()
        if "ui" in self.fonts:
            dpg.bind_font(self.fonts["ui"])

        self.themes = {
            "light": pygui_theme.build_theme(pygui_theme.LIGHT),
            "dark": pygui_theme.build_theme(pygui_theme.DARK),
        }
        self.accent_themes = {
            "light": pygui_theme.build_accent_theme(pygui_theme.LIGHT),
            "dark": pygui_theme.build_accent_theme(pygui_theme.DARK),
        }
        self.danger_themes = {
            "light": pygui_theme.build_danger_theme(pygui_theme.LIGHT),
            "dark": pygui_theme.build_danger_theme(pygui_theme.DARK),
        }

        self._preview_config: dict[str, Any] = {}

        self._build_ui()
        self._load_settings_into_form()
        self.add_model_row(focus=False)
        self.apply_theme(self.settings.get("theme", "light"))

    # ------------------------------------------------------------------ #
    # construction helpers
    # ------------------------------------------------------------------ #

    def _muted(self, text: str, wrap: int = 0) -> int:
        tag = dpg.add_text(text, color=pygui_theme.to_color(self.colors["muted"]), wrap=wrap)
        self.muted_items.append(tag)
        return tag

    def _accent_button(self, label: str, callback: Callable[..., None], **kwargs: Any) -> int:
        tag = dpg.add_button(label=label, callback=callback, **kwargs)
        self.accent_buttons.append(tag)
        return tag

    @contextmanager
    def _card(self, title: str, subtitle: str | None = None) -> Iterator[None]:
        with dpg.group():
            with dpg.child_window(border=True, autosize_y=True, width=-1):
                heading = dpg.add_text(title)
                if "heading" in self.fonts:
                    dpg.bind_item_font(heading, self.fonts["heading"])
                if subtitle:
                    self._muted(subtitle, wrap=-1)
                dpg.add_spacer(height=4)
                yield

    @contextmanager
    def _table(self) -> Iterator[None]:
        with dpg.table(
            header_row=False,
            policy=dpg.mvTable_SizingStretchProp,
            borders_innerH=False,
            borders_outerH=False,
            borders_innerV=False,
            borders_outerV=False,
            pad_outerX=False,
            row_background=False,
        ):
            dpg.add_table_column(init_width_or_weight=LABEL_WIDTH, width_fixed=True)
            dpg.add_table_column(init_width_or_weight=1.0)
            yield

    def _field(
        self,
        label: str,
        tag: str,
        *,
        hint: str | None = None,
        password: bool = False,
        callback: Callable[..., None] | None = None,
        trailing: Callable[[], None] | None = None,
        value: str = "",
    ) -> None:
        with dpg.table_row():
            dpg.add_text(label)
            with dpg.group():
                if trailing is None:
                    dpg.add_input_text(
                        tag=tag,
                        width=-1,
                        password=password,
                        default_value=value,
                        callback=callback,
                    )
                else:
                    with dpg.group(horizontal=True):
                        dpg.add_input_text(
                            tag=tag,
                            width=-100,
                            password=password,
                            default_value=value,
                            callback=callback,
                        )
                        trailing()
                if hint:
                    self._muted(hint, wrap=-1)

    def _combo_field(
        self,
        label: str,
        tag: str,
        items: tuple[str, ...] | list[str],
        *,
        value: str,
        hint: str | None = None,
        callback: Callable[..., None] | None = None,
    ) -> None:
        with dpg.table_row():
            dpg.add_text(label)
            with dpg.group():
                dpg.add_combo(
                    list(items),
                    tag=tag,
                    width=-1,
                    default_value=value,
                    callback=callback,
                )
                if hint:
                    self._muted(hint, wrap=-1)

    # ------------------------------------------------------------------ #
    # layout
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        with dpg.window(
            tag="primary",
            no_title_bar=True,
            no_resize=True,
            no_move=True,
            no_collapse=True,
            no_scrollbar=True,
            no_scroll_with_mouse=True,
            no_saved_settings=True,
        ):
            self._build_header()
            with dpg.child_window(tag="body", height=-32, border=False):
                self._build_provider_card()
                self._build_models_card()
                self._build_config_card()
                self._build_actions_card()
            self.status_tag = self._muted("Ready.")

        self._build_file_dialog()

    def _build_header(self) -> None:
        with dpg.table(
            header_row=False,
            policy=dpg.mvTable_SizingStretchProp,
            borders_innerH=False,
            borders_outerH=False,
            borders_innerV=False,
            borders_outerV=False,
            pad_outerX=False,
        ):
            dpg.add_table_column(init_width_or_weight=1.0)
            dpg.add_table_column(init_width_or_weight=190, width_fixed=True)
            with dpg.table_row():
                with dpg.group():
                    title = dpg.add_text(APP_TITLE)
                    if "title" in self.fonts:
                        dpg.bind_item_font(title, self.fonts["title"])
                    self._muted(
                        "Add custom OpenAI-compatible providers to your "
                        "OpenCode configuration.",
                        wrap=-1,
                    )
                with dpg.group(horizontal=True):
                    self._muted("Theme:")
                    dpg.add_button(
                        label="Dark mode", tag="theme_button", callback=self.toggle_theme
                    )

    def _build_provider_card(self) -> None:
        with self._card(
            "Provider",
            "Fields marked * are required. The provider name becomes the provider ID.",
        ):
            with self._table():
                self._field(
                    "Provider name *",
                    "provider_id",
                    hint="e.g. manageit",
                    callback=self._on_provider_id_changed,
                )
                self._field(
                    "Display name",
                    "display_name",
                    hint="e.g. ManageIt API (defaults to provider name)",
                )
                self._field(
                    "Base URL *",
                    "base_url",
                    hint="e.g. https://ai.manageit.dev/api/v1",
                )
                self._field(
                    "API key *",
                    "api_key",
                    password=True,
                    hint="Stored only in your local opencode.json (plain text).",
                    trailing=lambda: dpg.add_checkbox(
                        label="Show", tag="show_key", callback=self._on_show_key
                    ),
                )
                self._combo_field(
                    "Authentication *",
                    "auth_method",
                    provider_builder.AUTH_METHODS,
                    value=provider_builder.AUTH_BEARER,
                    callback=self._on_auth_changed,
                )
                self._field("Custom header name", "custom_header", hint="e.g. X-API-Key")
                self._combo_field(
                    "API type *",
                    "api_shape",
                    list(provider_builder.API_SHAPES),
                    value=provider_builder.API_CHAT,
                    hint="Use Responses API if the provider rejects /chat/completions "
                    "(error mentioning /v1/responses).",
                )

    def _build_models_card(self) -> None:
        with self._card(
            "Models",
            "Display name is shown in OpenCode; model ID is sent to the API. "
            f"Maximum {MAX_MODELS}.",
        ):
            with dpg.table(
                header_row=False,
                policy=dpg.mvTable_SizingStretchProp,
                borders_innerH=False,
                borders_outerH=False,
                borders_innerV=False,
                borders_outerV=False,
                pad_outerX=False,
            ):
                dpg.add_table_column(init_width_or_weight=140, width_fixed=True)
                dpg.add_table_column(init_width_or_weight=1.0)
                dpg.add_table_column(init_width_or_weight=130, width_fixed=True)
                with dpg.table_row():
                    self._accent_button(
                        "+  Add Model",
                        self._on_add_model,
                        tag="add_model",
                    )
                    dpg.add_spacer()
                    self.model_counter_tag = self._muted(f"0/{MAX_MODELS} Models")

            with dpg.table(
                tag="models_table",
                header_row=True,
                policy=dpg.mvTable_SizingStretchProp,
                borders_innerH=False,
                borders_outerH=False,
                borders_innerV=False,
                borders_outerV=False,
                pad_outerX=False,
                row_background=False,
            ):
                dpg.add_table_column(
                    label="", init_width_or_weight=24, width_fixed=True, no_resize=True
                )
                dpg.add_table_column(label="Display name", init_width_or_weight=1.0)
                dpg.add_table_column(label="Model ID", init_width_or_weight=1.0)
                dpg.add_table_column(
                    label="", init_width_or_weight=34, width_fixed=True, no_resize=True
                )

    def _build_config_card(self) -> None:
        with self._card(
            "OpenCode configuration",
            "Existing settings, providers and agents are always preserved.",
        ):
            with self._table():
                with dpg.table_row():
                    dpg.add_text("Configuration file")
                    with dpg.group():
                        with dpg.group(horizontal=True):
                            dpg.add_input_text(
                                tag="config_path",
                                width=-230,
                                default_value=str(config_manager.default_config_path()),
                            )
                            dpg.add_button(label="Browse\u2026", callback=self.browse_config)
                            dpg.add_button(
                                label="Use default", callback=self.use_default_config_path
                            )
                        self._muted("A timestamped backup is created before every write.", wrap=-1)

                with dpg.table_row():
                    dpg.add_text("Default model")
                    with dpg.group():
                        with dpg.group(horizontal=True):
                            dpg.add_combo(
                                [],
                                tag="default_model",
                                width=-100,
                                default_value="",
                            )
                            dpg.add_button(
                                label="Clear",
                                callback=lambda: dpg.set_value("default_model", ""),
                            )
                        self._muted(
                            "Optional. Leave empty to keep the current default model "
                            "unchanged.",
                            wrap=-1,
                        )

    def _build_actions_card(self) -> None:
        with self._card("Actions"):
            with dpg.group(horizontal=True):
                dpg.add_button(
                    label="Preview JSON", tag="btn_preview", callback=self.preview_json
                )
                self._accent_button(
                    "Add / Update Provider", self.save_provider, tag="save_button"
                )
                dpg.add_button(
                    label="Validate Configuration",
                    tag="btn_validate",
                    callback=self.validate_configuration,
                )
                dpg.add_button(
                    label="Open Configuration Folder",
                    tag="btn_folder",
                    callback=self.open_config_folder,
                )
                dpg.add_spacer(width=20, tag="actions_spacer")
                dpg.add_button(
                    label="Clear Form", tag="btn_clear", callback=self.clear_form
                )

    def _build_file_dialog(self) -> None:
        dpg.add_file_dialog(
            tag="file_dialog",
            directory_selector=False,
            show=False,
            modal=True,
            width=720,
            height=460,
            default_filename="opencode.json",
            callback=self._on_file_selected,
        )

    # ------------------------------------------------------------------ #
    # theme
    # ------------------------------------------------------------------ #

    def apply_theme(self, theme: str) -> None:
        self.theme = "dark" if theme == "dark" else "light"
        self.colors = pygui_theme.palette(self.theme)
        dpg.bind_theme(self.themes[self.theme])

        dpg.configure_item(
            "theme_button", label="Light mode" if self.theme == "dark" else "Dark mode"
        )

        muted = pygui_theme.to_color(self.colors["muted"])
        for tag in self.muted_items:
            if dpg.does_item_exist(tag):
                dpg.configure_item(tag, color=muted)

        for tag in self.accent_buttons:
            if dpg.does_item_exist(tag):
                dpg.bind_item_theme(tag, self.accent_themes[self.theme])
        for tag in self.danger_buttons:
            if dpg.does_item_exist(tag):
                dpg.bind_item_theme(tag, self.danger_themes[self.theme])

    def toggle_theme(self, *_args: Any) -> None:
        new_theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme(new_theme)
        self.settings["theme"] = new_theme
        config_manager.save_settings(self.settings)

    def _on_viewport_resize(self, *_args: Any) -> None:
        self._layout_actions()

    def _layout_actions(self) -> None:
        """Push 'Clear Form' to the right edge, like the other front-ends."""
        if not dpg.does_item_exist("actions_spacer"):
            return
        tags = ["btn_preview", "save_button", "btn_validate", "btn_folder", "btn_clear"]
        if not all(dpg.does_item_exist(tag) for tag in tags):
            return
        try:
            used = sum(dpg.get_item_rect_size(tag)[0] for tag in tags) + 5 * 8
            available = dpg.get_item_rect_size("body")[0] - 2 * 16 - 12
        except Exception:  # noqa: BLE001 - items are not laid out yet
            return
        dpg.configure_item("actions_spacer", width=max(16, available - used))

    # ------------------------------------------------------------------ #
    # dialogs
    # ------------------------------------------------------------------ #

    def _viewport_center(self, width: int, height: int) -> list[int]:
        try:
            vw = dpg.get_viewport_width()
            vh = dpg.get_viewport_height()
        except Exception:  # noqa: BLE001 - viewport not created yet
            vw, vh = VIEWPORT_WIDTH, VIEWPORT_HEIGHT
        return [max(0, (vw - width) // 2), max(0, (vh - height) // 2)]

    @staticmethod
    def _dialog_height(text: str, width: int) -> int:
        chars_per_line = max(24, int((width - 48) / 8.4))
        lines = 0
        for line in text.splitlines() or [""]:
            lines += max(1, math.ceil(len(line) / chars_per_line))
        return 56 + lines * 22 + 48

    def _dialog(
        self,
        title: str,
        text: str,
        buttons: list[tuple[str, Callable[[], None] | None]],
        *,
        width: int = 460,
    ) -> None:
        height = self._dialog_height(text, width)
        tag = dpg.generate_uuid()
        with dpg.window(
            tag=tag,
            label=title,
            modal=True,
            show=True,
            no_resize=True,
            no_collapse=True,
            no_move=True,
            width=width,
            height=height,
            pos=self._viewport_center(width, height),
            no_saved_settings=True,
        ):
            dpg.add_text(text, wrap=width - 48)
            dpg.add_spacer(height=6)
            with dpg.group(horizontal=True):
                for label, action in buttons:
                    dpg.add_button(
                        label=label,
                        callback=self._on_dialog_button,
                        user_data=(tag, action),
                    )

    @staticmethod
    def _on_dialog_button(sender: int, app_data: Any, user_data: Any) -> None:
        tag, action = user_data
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)
        if action is not None:
            action()

    def _info(self, title: str, text: str) -> None:
        self._dialog(title, text, [("OK", None)])

    def _confirm(self, title: str, text: str, on_yes: Callable[[], None]) -> None:
        self._dialog(title, text, [("Yes", on_yes), ("No", None)])

    def _show_errors(self, errors: list[str]) -> None:
        text = "\n".join(f"\u2022 {error}" for error in errors)
        self._dialog("Please fix the following", text, [("OK", None)], width=520)

    # ------------------------------------------------------------------ #
    # models
    # ------------------------------------------------------------------ #

    def _on_add_model(self, *_args: Any) -> None:
        self.add_model_row(focus=True)

    def add_model_row(self, focus: bool = True) -> None:
        if len(self.model_rows) >= MAX_MODELS:
            self._info(APP_TITLE, f"You can add at most {MAX_MODELS} models per provider.")
            return

        row_tag = dpg.generate_uuid()
        row: dict[str, Any] = {"group": row_tag}
        with dpg.table_row(parent="models_table", tag=row_tag):
            row["index"] = dpg.add_text(f"{len(self.model_rows) + 1}.")
            row["name"] = dpg.add_input_text(
                width=-1, callback=self._on_models_changed
            )
            row["id"] = dpg.add_input_text(width=-1, callback=self._on_models_changed)
            row["remove"] = dpg.add_button(
                label="\u2715", callback=self._on_remove_model, user_data=row
            )
        self.danger_buttons.append(row["remove"])
        dpg.bind_item_theme(row["remove"], self.danger_themes[self.theme])

        self.model_rows.append(row)
        if focus:
            dpg.focus_item(row["name"])
        self._on_models_changed()

    def _on_remove_model(self, sender: int, app_data: Any, user_data: Any) -> None:
        row = user_data
        if row not in self.model_rows:
            return
        if len(self.model_rows) == 1:
            self._confirm(
                APP_TITLE,
                "This is the last model row. Clear it instead of removing it?",
                lambda: self._clear_row(row),
            )
            return
        self.model_rows.remove(row)
        dpg.delete_item(row["group"])
        self._renumber_rows()
        self._on_models_changed()

    @staticmethod
    def _clear_row(row: dict[str, Any]) -> None:
        dpg.set_value(row["name"], "")
        dpg.set_value(row["id"], "")

    def _renumber_rows(self) -> None:
        for index, row in enumerate(self.model_rows, start=1):
            dpg.set_value(row["index"], f"{index}.")

    def _on_models_changed(self, *_args: Any) -> None:
        count = len(self.model_rows)
        dpg.set_value(self.model_counter_tag, f"{count}/{MAX_MODELS} Models")
        dpg.configure_item("add_model", enabled=count < MAX_MODELS)
        self._refresh_default_model_options()
        self._layout_actions()

    def _on_provider_id_changed(self, *_args: Any) -> None:
        self._refresh_default_model_options()

    def _refresh_default_model_options(self) -> None:
        provider_id = dpg.get_value("provider_id").strip()
        current = dpg.get_value("default_model")
        options: list[str] = []
        seen: set[str] = set()
        for row in self.model_rows:
            _name, model_id = self._row_values(row)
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

        dpg.configure_item("default_model", items=options)
        if current not in options:
            dpg.set_value("default_model", "")

    @staticmethod
    def _row_values(row: dict[str, Any]) -> tuple[str, str]:
        return (
            dpg.get_value(row["name"]).strip(),
            dpg.get_value(row["id"]).strip(),
        )

    def collect_models(self) -> list[tuple[str, str]]:
        return [self._row_values(row) for row in self.model_rows if any(self._row_values(row))]

    # ------------------------------------------------------------------ #
    # auth / key
    # ------------------------------------------------------------------ #

    def _on_auth_changed(self, *_args: Any) -> None:
        self._update_auth_state()

    def _update_auth_state(self) -> None:
        is_custom = dpg.get_value("auth_method") == provider_builder.AUTH_CUSTOM
        dpg.configure_item("custom_header", enabled=is_custom)

    def _on_show_key(self, sender: int, app_data: bool, user_data: Any) -> None:
        dpg.configure_item("api_key", password=not app_data)

    # ------------------------------------------------------------------ #
    # validation
    # ------------------------------------------------------------------ #

    def validate_form(self) -> tuple[bool, list[str]]:
        errors: list[str] = []

        for check, value in (
            (validators.validate_provider_id, dpg.get_value("provider_id")),
            (validators.validate_display_name, dpg.get_value("display_name")),
            (validators.validate_url, dpg.get_value("base_url")),
            (validators.validate_api_key, dpg.get_value("api_key")),
        ):
            message = check(value)
            if message:
                errors.append(message)

        if dpg.get_value("auth_method") == provider_builder.AUTH_CUSTOM:
            message = validators.validate_header_name(dpg.get_value("custom_header"))
            if message:
                errors.append(message)

        errors.extend(validators.validate_models(self.collect_models()))

        path_message = validators.validate_config_path(self.config_path())
        if path_message:
            errors.append(path_message)

        return (not errors), errors

    # ------------------------------------------------------------------ #
    # config building
    # ------------------------------------------------------------------ #

    def config_path(self) -> str:
        return dpg.get_value("config_path").strip()

    def build_provider_entry(self) -> dict[str, Any]:
        return provider_builder.build_provider_entry(
            provider_id=dpg.get_value("provider_id"),
            display_name=dpg.get_value("display_name"),
            base_url=dpg.get_value("base_url"),
            api_key=dpg.get_value("api_key"),
            auth_method=dpg.get_value("auth_method"),
            models=self.collect_models(),
            custom_header_name=dpg.get_value("custom_header"),
            api_shape=dpg.get_value("api_shape"),
        )

    def build_merged_config(self) -> tuple[dict[str, Any], Any, str]:
        provider_id = dpg.get_value("provider_id").strip()
        path = self.config_path()
        existing = config_manager.read_config(path)
        entry = self.build_provider_entry()

        default_model = dpg.get_value("default_model").strip() or None
        result = config_manager.merge_provider(
            existing,
            provider_id,
            entry,
            default_model=default_model,
        )
        return result.config, result, path

    # ------------------------------------------------------------------ #
    # actions
    # ------------------------------------------------------------------ #

    def preview_json(self, *_args: Any) -> None:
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
            self._info(APP_TITLE, str(error))
            return

        self._open_preview(config, path, result.provider_id)
        self.set_status("Preview generated (API key masked).")

    def _open_preview(self, config: dict[str, Any], path: str, provider_id: str) -> None:
        tag = "preview_dialog"
        if dpg.does_item_exist(tag):
            dpg.delete_item(tag)

        self._preview_config = config
        width, height = 820, 640
        with dpg.window(
            tag=tag,
            label=f"JSON Preview \u2014 {provider_id}",
            modal=True,
            show=True,
            no_resize=True,
            no_collapse=True,
            no_move=True,
            width=width,
            height=height,
            pos=self._viewport_center(width, height),
            no_saved_settings=True,
        ):
            with dpg.table(
                header_row=False,
                policy=dpg.mvTable_SizingStretchProp,
                borders_innerH=False,
                borders_outerH=False,
                borders_innerV=False,
                borders_outerV=False,
                pad_outerX=False,
            ):
                dpg.add_table_column(init_width_or_weight=1.0)
                dpg.add_table_column(init_width_or_weight=180, width_fixed=True)
                with dpg.table_row():
                    with dpg.group():
                        title = dpg.add_text("Preview of the merged opencode.json")
                        if "heading" in self.fonts:
                            dpg.bind_item_font(title, self.fonts["heading"])
                        self._muted(path)
                    dpg.add_checkbox(
                        label="Reveal API key",
                        tag="preview_reveal",
                        callback=self._refresh_preview,
                    )

            dpg.add_input_text(
                tag="preview_text",
                multiline=True,
                readonly=True,
                width=-1,
                height=-52,
                tab_input=False,
            )
            if "mono" in self.fonts:
                dpg.bind_item_font("preview_text", self.fonts["mono"])

            with dpg.table(
                header_row=False,
                policy=dpg.mvTable_SizingStretchProp,
                borders_innerH=False,
                borders_outerH=False,
                borders_innerV=False,
                borders_outerV=False,
                pad_outerX=False,
            ):
                dpg.add_table_column(init_width_or_weight=1.0)
                dpg.add_table_column(init_width_or_weight=170, width_fixed=True)
                dpg.add_table_column(init_width_or_weight=80, width_fixed=True)
                with dpg.table_row():
                    self._preview_footer_tag = self._muted(
                        "Nothing is written to disk until you click "
                        "'Add / Update Provider'.",
                        wrap=-1,
                    )
                    dpg.add_button(label="Copy to Clipboard", callback=self._copy_preview)
                    dpg.add_button(label="Close", callback=lambda: dpg.delete_item(tag))

        self._refresh_preview()

    def _refresh_preview(self, *_args: Any) -> None:
        if not dpg.does_item_exist("preview_text"):
            return
        masked = not dpg.get_value("preview_reveal")
        dpg.set_value("preview_text", provider_builder.dumps(self._preview_config, mask=masked))

    def _copy_preview(self, *_args: Any) -> None:
        masked = not dpg.get_value("preview_reveal")
        payload = provider_builder.dumps(self._preview_config, mask=masked)
        dpg.set_clipboard_text(payload)
        message = (
            "Masked JSON copied to the clipboard."
            if masked
            else "Copied WITH the API key - paste it carefully."
        )
        if dpg.does_item_exist("preview_footer_tag"):
            dpg.set_value("preview_footer_tag", message)

    def save_provider(self, *_args: Any) -> None:
        ok, errors = self.validate_form()
        if not ok:
            self._show_errors(errors)
            return

        path = self.config_path()
        provider_id = dpg.get_value("provider_id").strip()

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
            self._confirm("Provider already exists", warning, self._save_now)
            return

        self._save_now()

    def _save_now(self) -> None:
        path = self.config_path()
        provider_id = dpg.get_value("provider_id").strip()

        try:
            config, result, _ = self.build_merged_config()
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return
        except ValueError as error:
            self._info(APP_TITLE, str(error))
            return

        try:
            backup = config_manager.save_config(path, config)
        except (OSError, config_manager.ConfigError) as error:
            self._info(
                "Could not save configuration",
                f"The configuration was not written.\n\n{error}",
            )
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
        default_model = dpg.get_value("default_model").strip()
        if default_model:
            lines.append(f"Default model set to: {default_model}")
        else:
            lines.append("Existing default model left unchanged.")

        self._info("Saved", "\n".join(lines))
        self.set_status(f"Provider '{provider_id}' {action}.")

    def validate_configuration(self, *_args: Any) -> None:
        path = self.config_path()
        path_message = validators.validate_config_path(path)
        if path_message:
            self._show_errors([path_message])
            return

        file_path = Path(path)
        if not file_path.exists():
            self._info(
                "File not found",
                f"{path}\n\ndoes not exist yet. It will be created when you save "
                "a provider.",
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

        self._info("Configuration valid", "\n".join(lines))
        self.set_status("Configuration validated.")

    def _handle_config_error(self, error: config_manager.ConfigError) -> None:
        path = error.path or self.config_path()
        self.set_status("Configuration error - nothing was written.")
        buttons: list[tuple[str, Callable[[], None] | None]] = []
        if path and Path(path).exists():
            buttons.append(("Open file", lambda: self._open_path(Path(path))))
        buttons.append(("Close", None))
        self._dialog(
            "Invalid configuration file",
            f"{error}\n\nThe file was NOT modified.",
            buttons,
            width=520,
        )

    def browse_config(self, *_args: Any) -> None:
        current = Path(self.config_path() or config_manager.default_config_path())
        initial_dir = current.parent if current.parent.exists() else Path.home()
        try:
            dpg.configure_item("file_dialog", default_path=str(initial_dir))
        except Exception:  # noqa: BLE001 - older builds only expose set_value
            pass
        dpg.configure_item("file_dialog", show=True)

    def _on_file_selected(self, sender: int, app_data: Any, user_data: Any) -> None:
        path = ""
        if isinstance(app_data, dict):
            path = (
                app_data.get("file_path_name")
                or app_data.get("current_path")
                or ""
            )
        if path:
            dpg.set_value("config_path", path)
            self.settings["last_config_path"] = path
            config_manager.save_settings(self.settings)
            self.set_status(f"Configuration path set to {path}")

    def use_default_config_path(self, *_args: Any) -> None:
        dpg.set_value("config_path", str(config_manager.default_config_path()))
        self.set_status("Using the default OpenCode configuration path.")

    def open_config_folder(self, *_args: Any) -> None:
        path = Path(self.config_path() or config_manager.default_config_path())
        folder = path.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            self._info("Cannot open folder", f"{folder}\n\n{error}")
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

    def clear_form(self, *_args: Any) -> None:
        self._confirm(
            "Clear form", "Clear all provider fields and models?", self._clear_form_now
        )

    def _clear_form_now(self) -> None:
        for tag in ("provider_id", "display_name", "base_url", "api_key", "custom_header"):
            dpg.set_value(tag, "")
        dpg.set_value("auth_method", provider_builder.AUTH_BEARER)
        dpg.set_value("api_shape", provider_builder.API_CHAT)
        dpg.set_value("default_model", "")
        dpg.set_value("show_key", False)
        dpg.configure_item("api_key", password=True)

        for row in list(self.model_rows):
            dpg.delete_item(row["group"])
        self.model_rows.clear()
        self.add_model_row(focus=False)
        self._update_auth_state()
        self.set_status("Form cleared.")

    # ------------------------------------------------------------------ #
    # settings / status
    # ------------------------------------------------------------------ #

    def _load_settings_into_form(self) -> None:
        last_path = self.settings.get("last_config_path")
        if last_path:
            dpg.set_value("config_path", str(last_path))

    def set_status(self, message: str) -> None:
        dpg.set_value(self.status_tag, message)


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #


def _initial_position(width: int, height: int) -> tuple[int, int]:
    try:
        import ctypes

        screen_w = ctypes.windll.user32.GetSystemMetrics(0)  # type: ignore[attr-defined]
        screen_h = ctypes.windll.user32.GetSystemMetrics(1)  # type: ignore[attr-defined]
        return (
            max((screen_w - width) // 2, 0),
            max((screen_h - height) // 2 - 20, 0),
        )
    except Exception:  # noqa: BLE001 - not on Windows
        return 80, 60


def run() -> None:
    dpg.create_context()
    x_pos, y_pos = _initial_position(VIEWPORT_WIDTH, VIEWPORT_HEIGHT)
    dpg.create_viewport(
        title=f"{APP_TITLE} {APP_VERSION}",
        width=VIEWPORT_WIDTH,
        height=VIEWPORT_HEIGHT,
        x_pos=x_pos,
        y_pos=y_pos,
        min_width=900,
        min_height=620,
        resizable=True,
        clear_color=pygui_theme.to_color(pygui_theme.LIGHT["bg"]),
    )

    app = ProviderManagerApp()

    dpg.setup_dearpygui()
    dpg.show_viewport()
    dpg.set_primary_window("primary", True)
    dpg.set_viewport_resize_callback(app._on_viewport_resize)
    dpg.set_frame_callback(3, app._layout_actions)
    dpg.start_dearpygui()
    dpg.destroy_context()
