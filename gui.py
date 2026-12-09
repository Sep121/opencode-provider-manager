"""Tkinter user interface for OpenCode Provider Manager."""

from __future__ import annotations

import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

import config_manager
import provider_builder
import styles
import validators

MAX_MODELS = validators.MAX_MODELS
APP_TITLE = "OpenCode Provider Manager"
APP_VERSION = "1.0.0"


class ModelRow:
    """One editable model row inside the models list."""

    def __init__(self, parent: ttk.Frame, app: "ProviderManagerApp", index: int) -> None:
        self.app = app
        self.frame = ttk.Frame(parent, style="Card.TFrame")

        self.name_var = tk.StringVar()
        self.id_var = tk.StringVar()

        self.index_label = ttk.Label(
            self.frame, text=f"{index}.", width=3, style="Muted.TLabel"
        )
        self.index_label.grid(row=0, column=0, padx=(2, 4), sticky="w")

        self.name_entry = ttk.Entry(self.frame, textvariable=self.name_var)
        self.name_entry.grid(row=0, column=1, sticky="ew", padx=(0, 6))

        self.id_entry = ttk.Entry(self.frame, textvariable=self.id_var)
        self.id_entry.grid(row=0, column=2, sticky="ew", padx=(0, 6))

        self.remove_button = ttk.Button(
            self.frame,
            text="\u2715",
            width=3,
            style="Danger.TButton",
            command=lambda: self.app.remove_model_row(self),
        )
        self.remove_button.grid(row=0, column=3, sticky="e")

        self.frame.columnconfigure(1, weight=1)
        self.frame.columnconfigure(2, weight=1)

        self.name_var.trace_add("write", lambda *_: self.app.on_models_changed())
        self.id_var.trace_add("write", lambda *_: self.app.on_models_changed())

    def values(self) -> tuple[str, str]:
        return self.name_var.get().strip(), self.id_var.get().strip()

    def set_index(self, index: int) -> None:
        self.index_label.configure(text=f"{index}.")

    def focus(self) -> None:
        self.name_entry.focus_set()

    def destroy(self) -> None:
        self.frame.destroy()


class ProviderManagerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.theme = "light"
        self.colors = styles.palette(self.theme)
        self.model_rows: list[ModelRow] = []
        self.settings = config_manager.load_settings()
        self._suppress_traces = False

        self.root.title(f"{APP_TITLE} {APP_VERSION}")
        self.root.minsize(880, 720)
        self.root.geometry("1020x820")

        self._build_variables()
        self.apply_theme(self.settings.get("theme", "light"))
        self._build_layout()
        self._load_settings_into_form()
        self.add_model_row(focus=False)
        self.on_models_changed()
        self._update_auth_state()
        self._center_window()

    # ------------------------------------------------------------------ #
    # construction
    # ------------------------------------------------------------------ #

    def _build_variables(self) -> None:
        self.provider_id_var = tk.StringVar()
        self.display_name_var = tk.StringVar()
        self.base_url_var = tk.StringVar()
        self.api_key_var = tk.StringVar()
        self.show_key_var = tk.BooleanVar(value=False)
        self.auth_method_var = tk.StringVar(value=provider_builder.AUTH_BEARER)
        self.custom_header_var = tk.StringVar()
        self.api_shape_var = tk.StringVar(value=provider_builder.API_CHAT)
        self.config_path_var = tk.StringVar(value=str(config_manager.default_config_path()))
        self.default_model_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready.")
        self.model_counter_var = tk.StringVar(value="0/30 Models")

        self.api_key_var.trace_add("write", lambda *_: self._on_api_key_changed())

    def _build_layout(self) -> None:
        outer = ttk.Frame(self.root, padding=(14, 12, 14, 10))
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(1, weight=1)

        # ---- header ----
        header = ttk.Frame(outer)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text=APP_TITLE, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="Add custom OpenAI-compatible providers to your OpenCode configuration.",
            style="MutedBg.TLabel",
        ).grid(row=1, column=0, sticky="w")

        theme_box = ttk.Frame(header)
        theme_box.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Label(theme_box, text="Theme:", style="MutedBg.TLabel").pack(side="left", padx=(0, 6))
        self.theme_button = ttk.Button(
            theme_box, text="Dark mode", width=12, command=self.toggle_theme
        )
        self.theme_button.pack(side="left")

        # ---- scrollable body ----
        body_container = ttk.Frame(outer)
        body_container.grid(row=1, column=0, sticky="nsew")
        body_container.columnconfigure(0, weight=1)
        body_container.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            body_container, highlightthickness=0, borderwidth=0, background=self.colors["bg"]
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(body_container, orient="vertical", command=self.canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scrollbar.set)

        self.body = ttk.Frame(self.canvas)
        self.body_window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind(
            "<Configure>",
            lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(self.body_window, width=event.width),
        )
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)

        self.body.columnconfigure(0, weight=1)
        self._card_row = 0
        self._build_provider_section()
        self._build_models_section()
        self._build_config_section()
        self._build_actions_section()

        # ---- status bar ----
        status_bar = ttk.Frame(outer)
        status_bar.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        status_bar.columnconfigure(0, weight=1)
        self.status_label = ttk.Label(status_bar, textvariable=self.status_var, style="Muted.TLabel")
        self.status_label.grid(row=0, column=0, sticky="w")

    def _make_card(self, title: str, subtitle: str | None = None) -> ttk.Frame:
        card = ttk.Frame(self.body, style="Card.TFrame", padding=(14, 12))
        card.grid(
            row=self._card_row, column=0, sticky="ew", pady=(0, 10)
        )
        self._card_row += 1
        card.columnconfigure(1, weight=1)
        header = ttk.Frame(card, style="Card.TFrame")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(header, text=title, style="Header.TLabel").pack(anchor="w")
        if subtitle:
            ttk.Label(header, text=subtitle, style="Muted.TLabel").pack(anchor="w", pady=(2, 0))
        return card

    # ---- Section A ----
    def _build_provider_section(self) -> None:
        card = self._make_card(
            "Provider",
            "Fields marked * are required. The provider name becomes the provider ID.",
        )

        row = 1
        row = self._add_field(
            card, row, "Provider name *", self.provider_id_var,
            hint="e.g. manageit",
        )
        row = self._add_field(
            card, row, "Display name", self.display_name_var,
            hint="e.g. ManageIt API (defaults to provider name)",
        )
        row = self._add_field(
            card, row, "Base URL *", self.base_url_var,
            hint="e.g. https://ai.manageit.dev/api/v1",
        )

        # API key row with show/hide
        ttk.Label(card, text="API key *", style="Card.TLabel").grid(
            row=row, column=0, sticky="nw", pady=(6, 0), padx=(0, 10)
        )
        key_box = ttk.Frame(card, style="Card.TFrame")
        key_box.grid(row=row, column=1, sticky="ew", pady=(6, 0))
        key_box.columnconfigure(0, weight=1)

        self.api_key_entry = ttk.Entry(
            key_box, textvariable=self.api_key_var, show="\u2022"
        )
        self.api_key_entry.grid(row=0, column=0, sticky="ew")
        self.show_key_check = ttk.Checkbutton(
            key_box,
            text="Show",
            variable=self.show_key_var,
            command=self._toggle_key_visibility,
        )
        self.show_key_check.grid(row=0, column=1, padx=(8, 0))

        ttk.Label(
            key_box,
            text="Stored only in your local opencode.json (plain text).",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))
        row += 1

        # auth method
        ttk.Label(card, text="Authentication *", style="Card.TLabel").grid(
            row=row, column=0, sticky="w", pady=(10, 0), padx=(0, 10)
        )
        self.auth_combo = ttk.Combobox(
            card,
            textvariable=self.auth_method_var,
            values=list(provider_builder.AUTH_METHODS),
            state="readonly",
            width=28,
        )
        self.auth_combo.grid(row=row, column=1, sticky="w", pady=(10, 0))
        self.auth_combo.bind("<<ComboboxSelected>>", lambda _e: self._update_auth_state())
        row += 1

        ttk.Label(card, text="Custom header name", style="Card.TLabel").grid(
            row=row, column=0, sticky="w", pady=(8, 0), padx=(0, 10)
        )
        self.custom_header_entry = ttk.Entry(card, textvariable=self.custom_header_var)
        self.custom_header_entry.grid(row=row, column=1, sticky="ew", pady=(8, 0))
        row += 1

        # API type: determines which endpoint OpenCode calls.
        ttk.Label(card, text="API type *", style="Card.TLabel").grid(
            row=row, column=0, sticky="nw", pady=(10, 0), padx=(0, 10)
        )
        shape_box = ttk.Frame(card, style="Card.TFrame")
        shape_box.grid(row=row, column=1, sticky="ew", pady=(10, 0))
        shape_box.columnconfigure(0, weight=1)
        self.api_shape_combo = ttk.Combobox(
            shape_box,
            textvariable=self.api_shape_var,
            values=list(provider_builder.API_SHAPES),
            state="readonly",
        )
        self.api_shape_combo.grid(row=0, column=0, sticky="ew")
        ttk.Label(
            shape_box,
            text=(
                "Use Responses API if the provider rejects /chat/completions "
                "(error mentioning /v1/responses)."
            ),
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    # ---- Section B ----
    def _build_models_section(self) -> None:
        card = self._make_card(
            "Models",
            "Display name is shown in OpenCode; model ID is sent to the API. Maximum 30.",
        )

        toolbar = ttk.Frame(card, style="Card.TFrame")
        toolbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        toolbar.columnconfigure(1, weight=1)

        self.add_model_button = ttk.Button(
            toolbar, text="+  Add Model", style="Accent.TButton", command=self.add_model_row
        )
        self.add_model_button.grid(row=0, column=0, sticky="w")

        self.model_counter_label = ttk.Label(
            toolbar, textvariable=self.model_counter_var, style="Counter.TLabel"
        )
        self.model_counter_label.grid(row=0, column=1, sticky="e")

        columns = ttk.Frame(card, style="Card.TFrame")
        columns.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 2))
        columns.columnconfigure(1, weight=1)
        columns.columnconfigure(2, weight=1)
        ttk.Label(columns, text="   Display name", style="Muted.TLabel").grid(
            row=0, column=1, sticky="w", padx=(0, 6)
        )
        ttk.Label(columns, text="Model ID", style="Muted.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, 6)
        )

        self.models_holder = ttk.Frame(card, style="Card.TFrame")
        self.models_holder.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.models_holder.columnconfigure(0, weight=1)

    # ---- Section C ----
    def _build_config_section(self) -> None:
        card = self._make_card(
            "OpenCode configuration",
            "Existing settings, providers and agents are always preserved.",
        )

        ttk.Label(card, text="Configuration file", style="Card.TLabel").grid(
            row=1, column=0, sticky="w", padx=(0, 10)
        )
        path_box = ttk.Frame(card, style="Card.TFrame")
        path_box.grid(row=1, column=1, sticky="ew")
        path_box.columnconfigure(0, weight=1)
        ttk.Entry(path_box, textvariable=self.config_path_var).grid(
            row=0, column=0, sticky="ew"
        )
        ttk.Button(path_box, text="Browse\u2026", width=10, command=self.browse_config).grid(
            row=0, column=1, padx=(6, 0)
        )
        ttk.Button(
            path_box, text="Use default", width=11, command=self.use_default_config_path
        ).grid(row=0, column=2, padx=(6, 0))

        ttk.Label(
            card,
            text="A timestamped backup is created before every write.",
            style="Muted.TLabel",
        ).grid(row=2, column=1, sticky="w", pady=(3, 0))

        ttk.Label(card, text="Default model", style="Card.TLabel").grid(
            row=3, column=0, sticky="w", padx=(0, 10), pady=(10, 0)
        )
        default_box = ttk.Frame(card, style="Card.TFrame")
        default_box.grid(row=3, column=1, sticky="ew", pady=(10, 0))
        default_box.columnconfigure(0, weight=1)
        self.default_model_combo = ttk.Combobox(
            default_box,
            textvariable=self.default_model_var,
            state="readonly",
            values=[],
        )
        self.default_model_combo.grid(row=0, column=0, sticky="ew")
        ttk.Button(
            default_box, text="Clear", width=8, command=lambda: self.default_model_var.set("")
        ).grid(row=0, column=1, padx=(6, 0))
        ttk.Label(
            default_box,
            text="Optional. Leave empty to keep the current default model unchanged.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(3, 0))

    # ---- Section D ----
    def _build_actions_section(self) -> None:
        card = self._make_card("Actions")

        buttons = ttk.Frame(card, style="Card.TFrame")
        buttons.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.preview_button = ttk.Button(buttons, text="Preview JSON", command=self.preview_json)
        self.preview_button.pack(side="left", padx=(0, 8))

        self.save_button = ttk.Button(
            buttons,
            text="Add / Update Provider",
            style="Accent.TButton",
            command=self.save_provider,
        )
        self.save_button.pack(side="left", padx=(0, 8))

        self.validate_button = ttk.Button(
            buttons, text="Validate Configuration", command=self.validate_configuration
        )
        self.validate_button.pack(side="left", padx=(0, 8))

        self.folder_button = ttk.Button(
            buttons, text="Open Configuration Folder", command=self.open_config_folder
        )
        self.folder_button.pack(side="left", padx=(0, 8))

        self.clear_button = ttk.Button(buttons, text="Clear Form", command=self.clear_form)
        self.clear_button.pack(side="right")

    def _add_field(
        self,
        card: ttk.Frame,
        row: int,
        label: str,
        variable: tk.StringVar,
        hint: str | None = None,
    ) -> int:
        ttk.Label(card, text=label, style="Card.TLabel").grid(
            row=row, column=0, sticky="nw", padx=(0, 10), pady=(6, 0)
        )
        box = ttk.Frame(card, style="Card.TFrame")
        box.grid(row=row, column=1, sticky="ew", pady=(6, 0))
        box.columnconfigure(0, weight=1)
        ttk.Entry(box, textvariable=variable).grid(row=0, column=0, sticky="ew")
        if hint:
            ttk.Label(box, text=hint, style="Muted.TLabel").grid(
                row=1, column=0, sticky="w", pady=(2, 0)
            )
        return row + 1

    # ------------------------------------------------------------------ #
    # theme
    # ------------------------------------------------------------------ #

    def apply_theme(self, theme: str) -> None:
        self.theme = "dark" if theme == "dark" else "light"
        self.colors = styles.apply_theme(self.root, self.theme)
        # These widgets may not exist yet during initial construction.
        canvas = getattr(self, "canvas", None)
        if canvas is not None:
            canvas.configure(background=self.colors["bg"])
        button = getattr(self, "theme_button", None)
        if button is not None:
            button.configure(text="Light mode" if self.theme == "dark" else "Dark mode")

    def toggle_theme(self) -> None:
        new_theme = "light" if self.theme == "dark" else "dark"
        self.apply_theme(new_theme)
        self.settings["theme"] = new_theme
        config_manager.save_settings(self.settings)

    def _center_window(self) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        # Prefer a window tall enough to show every card without scrolling,
        # but never taller than the usable screen area.
        content_h = self.body.winfo_reqheight() + 210  # header + status + padding
        width = min(1040, max(880, screen_w - 120))
        height = min(content_h, screen_h - 100)
        self.root.geometry(f"{width}x{height}")

        self.root.update_idletasks()
        width = self.root.winfo_width() or width
        height = self.root.winfo_height() or height
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2 - 20, 0)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.minsize(min(880, width), min(620, height))

    # ------------------------------------------------------------------ #
    # scrolling
    # ------------------------------------------------------------------ #

    def _bind_mousewheel(self, _event: tk.Event) -> None:
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_mousewheel(self, _event: tk.Event) -> None:
        self.root.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self._widget_scrolls_itself(event.widget):
            return
        delta = -1 * int(event.delta / 120) if event.delta else 0
        self.canvas.yview_scroll(delta, "units")

    @staticmethod
    def _widget_scrolls_itself(widget: tk.Misc) -> bool:
        current: tk.Misc | None = widget
        while current is not None:
            if isinstance(current, tk.Text):
                return True
            if isinstance(current, ttk.Combobox):
                return True
            current = getattr(current, "master", None)
        return False

    # ------------------------------------------------------------------ #
    # models
    # ------------------------------------------------------------------ #

    def add_model_row(self, focus: bool = True) -> None:
        if len(self.model_rows) >= MAX_MODELS:
            messagebox.showinfo(
                APP_TITLE,
                f"You can add at most {MAX_MODELS} models per provider.",
                parent=self.root,
            )
            return
        row = ModelRow(self.models_holder, self, len(self.model_rows) + 1)
        row.frame.grid(row=len(self.model_rows), column=0, sticky="ew", pady=1)
        self.model_rows.append(row)
        if focus:
            row.focus()
        self.on_models_changed()

    def remove_model_row(self, row: ModelRow) -> None:
        if row not in self.model_rows:
            return
        if len(self.model_rows) == 1:
            if not messagebox.askyesno(
                APP_TITLE,
                "This is the last model row. Clear it instead of removing it?",
                parent=self.root,
            ):
                return
            row.name_var.set("")
            row.id_var.set("")
            return
        index = self.model_rows.index(row)
        self.model_rows.pop(index)
        row.destroy()
        for offset, remaining in enumerate(self.model_rows[index:], start=index):
            remaining.frame.grid_configure(row=offset)
        self._renumber_rows()
        self.on_models_changed()

    def _renumber_rows(self) -> None:
        for index, row in enumerate(self.model_rows, start=1):
            row.set_index(index)

    def on_models_changed(self) -> None:
        count = len(self.model_rows)
        self.model_counter_var.set(f"{count}/{MAX_MODELS} Models")
        state = "disabled" if count >= MAX_MODELS else "normal"
        try:
            self.add_model_button.configure(state=state)
        except (AttributeError, tk.TclError):
            pass
        self._refresh_default_model_options()

    def _refresh_default_model_options(self) -> None:
        provider_id = self.provider_id_var.get().strip()
        current = self.default_model_var.get()
        options: list[str] = []
        seen: set[str] = set()
        for row in self.model_rows:
            name, model_id = row.values()
            if not model_id:
                continue
            key = provider_builder.derive_model_key(model_id, provider_id)
            if not key:
                continue
            ref = provider_builder.build_default_model_ref(provider_id, key) if provider_id else key
            if ref in seen:
                continue
            seen.add(ref)
            options.append(ref)

        self.default_model_combo.configure(values=options)
        if current and current not in options:
            self.default_model_var.set("")

    def collect_models(self) -> list[tuple[str, str]]:
        return [row.values() for row in self.model_rows if any(row.values())]

    # ------------------------------------------------------------------ #
    # auth / key
    # ------------------------------------------------------------------ #

    def _update_auth_state(self) -> None:
        is_custom = self.auth_method_var.get() == provider_builder.AUTH_CUSTOM
        self.custom_header_entry.configure(state="normal" if is_custom else "disabled")

    def _toggle_key_visibility(self) -> None:
        self.api_key_entry.configure(show="" if self.show_key_var.get() else "\u2022")

    def _on_api_key_changed(self) -> None:
        pass  # intentionally no logging of key material

    # ------------------------------------------------------------------ #
    # validation
    # ------------------------------------------------------------------ #

    def validate_form(self) -> tuple[bool, list[str]]:
        errors: list[str] = []

        for check, value in (
            (validators.validate_provider_id, self.provider_id_var.get()),
            (validators.validate_display_name, self.display_name_var.get()),
            (validators.validate_url, self.base_url_var.get()),
            (validators.validate_api_key, self.api_key_var.get()),
        ):
            message = check(value)
            if message:
                errors.append(message)

        if self.auth_method_var.get() == provider_builder.AUTH_CUSTOM:
            message = validators.validate_header_name(self.custom_header_var.get())
            if message:
                errors.append(message)

        errors.extend(validators.validate_models(self.collect_models()))

        path_message = validators.validate_config_path(self.config_path_var.get())
        if path_message:
            errors.append(path_message)

        return (not errors), errors

    def _show_errors(self, errors: list[str]) -> None:
        messagebox.showerror(
            "Please fix the following",
            "\n".join(f"\u2022 {error}" for error in errors),
            parent=self.root,
        )

    # ------------------------------------------------------------------ #
    # build config
    # ------------------------------------------------------------------ #

    def build_provider_entry(self) -> dict[str, Any]:
        return provider_builder.build_provider_entry(
            provider_id=self.provider_id_var.get(),
            display_name=self.display_name_var.get(),
            base_url=self.base_url_var.get(),
            api_key=self.api_key_var.get(),
            auth_method=self.auth_method_var.get(),
            models=self.collect_models(),
            custom_header_name=self.custom_header_var.get(),
            api_shape=self.api_shape_var.get(),
        )

    def build_merged_config(self) -> tuple[dict[str, Any], Any, str]:
        provider_id = self.provider_id_var.get().strip()
        path = self.config_path_var.get().strip()
        existing = config_manager.read_config(path)
        entry = self.build_provider_entry()

        default_model = self.default_model_var.get().strip() or None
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

    def preview_json(self) -> None:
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
            messagebox.showerror(APP_TITLE, str(error), parent=self.root)
            return

        JsonPreviewWindow(
            self.root,
            config=config,
            path=path,
            colors=self.colors,
            provider_id=result.provider_id,
        )
        self.set_status("Preview generated (API key masked).")

    def save_provider(self) -> None:
        ok, errors = self.validate_form()
        if not ok:
            self._show_errors(errors)
            return

        path = self.config_path_var.get().strip()
        provider_id = self.provider_id_var.get().strip()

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
            if not messagebox.askyesno("Provider already exists", warning, parent=self.root):
                self.set_status("Update cancelled.")
                return

        try:
            config, result, _ = self.build_merged_config()
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return
        except ValueError as error:
            messagebox.showerror(APP_TITLE, str(error), parent=self.root)
            return

        try:
            backup = config_manager.save_config(path, config)
        except (OSError, config_manager.ConfigError) as error:
            messagebox.showerror(
                "Could not save configuration",
                f"The configuration was not written.\n\n{error}",
                parent=self.root,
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
        if self.default_model_var.get().strip():
            lines.append(f"Default model set to: {self.default_model_var.get().strip()}")
        else:
            lines.append("Existing default model left unchanged.")

        messagebox.showinfo("Saved", "\n".join(lines), parent=self.root)
        self.set_status(f"Provider '{provider_id}' {action}.")

    def validate_configuration(self) -> None:
        path = self.config_path_var.get().strip()
        path_message = validators.validate_config_path(path)
        if path_message:
            self._show_errors([path_message])
            return

        file_path = Path(path)
        if not file_path.exists():
            messagebox.showwarning(
                "File not found",
                f"{path}\n\ndoes not exist yet. It will be created when you save a provider.",
                parent=self.root,
            )
            return

        try:
            config = config_manager.read_config(path)
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return

        providers_modern = config.get("providers") if isinstance(config.get("providers"), dict) else {}
        providers_legacy = config.get("provider") if isinstance(config.get("provider"), dict) else {}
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

        messagebox.showinfo("Configuration valid", "\n".join(lines), parent=self.root)
        self.set_status("Configuration validated.")

    def _handle_config_error(self, error: config_manager.ConfigError) -> None:
        path = error.path or self.config_path_var.get().strip()
        messagebox.showerror(
            "Invalid configuration file",
            f"{error}\n\nThe file was NOT modified.",
            parent=self.root,
        )
        self.set_status("Configuration error - nothing was written.")
        if path and Path(path).exists():
            if messagebox.askyesno(
                "Open for repair?",
                "Open the file in your default editor to repair it manually?",
                parent=self.root,
            ):
                self._open_path(Path(path))

    def browse_config(self) -> None:
        current = Path(self.config_path_var.get().strip() or config_manager.default_config_path())
        initial_dir = current.parent if current.parent.exists() else Path.home()
        chosen = filedialog.asksaveasfilename(
            parent=self.root,
            title="Select or create opencode.json",
            initialdir=str(initial_dir),
            initialfile=current.name,
            defaultextension=".json",
            filetypes=[("OpenCode configuration", "*.json *.jsonc"), ("All files", "*.*")],
        )
        if chosen:
            self.config_path_var.set(chosen)
            self.settings["last_config_path"] = chosen
            config_manager.save_settings(self.settings)
            self.set_status(f"Configuration path set to {chosen}")

    def use_default_config_path(self) -> None:
        self.config_path_var.set(str(config_manager.default_config_path()))
        self.set_status("Using the default OpenCode configuration path.")

    def open_config_folder(self) -> None:
        path = Path(self.config_path_var.get().strip() or config_manager.default_config_path())
        folder = path.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            messagebox.showerror(
                "Cannot open folder", f"{folder}\n\n{error}", parent=self.root
            )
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

    def clear_form(self) -> None:
        if not messagebox.askyesno(
            "Clear form", "Clear all provider fields and models?", parent=self.root
        ):
            return
        self.provider_id_var.set("")
        self.display_name_var.set("")
        self.base_url_var.set("")
        self.api_key_var.set("")
        self.custom_header_var.set("")
        self.auth_method_var.set(provider_builder.AUTH_BEARER)
        self.api_shape_var.set(provider_builder.API_CHAT)
        self.default_model_var.set("")
        self.show_key_var.set(False)
        self.api_key_entry.configure(show="\u2022")

        for row in self.model_rows:
            row.destroy()
        self.model_rows.clear()
        self.add_model_row(focus=False)
        self._update_auth_state()
        self.set_status("Form cleared.")

    # ------------------------------------------------------------------ #
    # settings
    # ------------------------------------------------------------------ #

    def _load_settings_into_form(self) -> None:
        last_path = self.settings.get("last_config_path")
        if last_path:
            self.config_path_var.set(str(last_path))
        self.provider_id_var.trace_add("write", lambda *_: self._refresh_default_model_options())

    def set_status(self, message: str) -> None:
        self.status_var.set(message)


class JsonPreviewWindow:
    """Modal-ish preview window with masked secrets and clipboard support."""

    def __init__(
        self,
        parent: tk.Misc,
        *,
        config: dict[str, Any],
        path: str,
        colors: dict[str, str],
        provider_id: str,
    ) -> None:
        self.parent = parent
        self.config = config
        self.path = path
        self.colors = colors
        self.provider_id = provider_id
        self.masked = True

        self.window = tk.Toplevel(parent)
        self.window.title(f"JSON Preview \u2014 {provider_id}")
        self.window.geometry("820x640")
        self.window.minsize(560, 400)
        self.window.configure(background=colors["bg"])
        self.window.transient(parent)

        container = ttk.Frame(self.window, padding=12)
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=1)
        container.rowconfigure(1, weight=1)

        header = ttk.Frame(container)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="Preview of the merged opencode.json", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(header, text=path, style="Muted.TLabel").grid(row=1, column=0, sticky="w")

        self.reveal_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            header,
            text="Reveal API key",
            variable=self.reveal_var,
            command=self.refresh,
        ).grid(row=0, column=1, rowspan=2, sticky="e")

        text_frame = ttk.Frame(container)
        text_frame.grid(row=1, column=0, sticky="nsew")
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)

        self.text = tk.Text(text_frame, wrap="none")
        styles.configure_text(self.text, colors)
        self.text.grid(row=0, column=0, sticky="nsew")

        v_scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.text.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll = ttk.Scrollbar(text_frame, orient="horizontal", command=self.text.xview)
        h_scroll.grid(row=1, column=0, sticky="ew")
        self.text.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)

        footer = ttk.Frame(container)
        footer.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        footer.columnconfigure(0, weight=1)
        ttk.Label(
            footer,
            text="Nothing is written to disk until you click 'Add / Update Provider'.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(footer, text="Copy to Clipboard", command=self.copy).grid(row=0, column=1)
        ttk.Button(footer, text="Close", command=self.window.destroy).grid(
            row=0, column=2, padx=(8, 0)
        )

        self.refresh()
        self.window.bind("<Escape>", lambda _e: self.window.destroy())

    def refresh(self) -> None:
        self.masked = not self.reveal_var.get()
        text = provider_builder.dumps(self.config, mask=self.masked)
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.configure(state="disabled")

    def copy(self) -> None:
        payload = provider_builder.dumps(self.config, mask=self.masked)
        self.window.clipboard_clear()
        self.window.clipboard_append(payload)
        self.window.update_idletasks()
        if not self.masked:
            messagebox.showwarning(
                "Copied with secret",
                "The JSON (including your API key) was copied to the clipboard. "
                "Paste it carefully.",
                parent=self.window,
            )
        else:
            messagebox.showinfo("Copied", "Masked JSON copied to the clipboard.", parent=self.window)


def run() -> None:
    root = tk.Tk()
    try:
        root.iconbitmap(default="")
    except tk.TclError:
        pass
    ProviderManagerApp(root)
    root.mainloop()
