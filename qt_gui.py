"""PySide6 (Qt) user interface for OpenCode Provider Manager.

This is a third front-end next to the Tkinter one (``gui.py``) and the pyFLTK
one (``fltk_gui.py``).  It mirrors the Tkinter layout screen for screen and
reuses ``config_manager.py``, ``provider_builder.py`` and ``validators.py``
unchanged, so validation, merging, backups and atomic writes behave the same.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGuiApplication, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import config_manager
import provider_builder
import qt_theme
import validators

MAX_MODELS = validators.MAX_MODELS
APP_TITLE = "OpenCode Provider Manager"
APP_VERSION = "1.0.0"

# Shared geometry so the model header row lines up with the model rows.
# Height of the non-scrolling chrome: header, outer margins and status bar.
CONTENT_OVERHEAD = 118

INDEX_WIDTH = 22
REMOVE_WIDTH = 34
ROW_SPACING = 8


# --------------------------------------------------------------------------- #
# combo box
# --------------------------------------------------------------------------- #


class ComboBox(QComboBox):
    """Combo box that paints its own chevron.

    Styling a ``QComboBox`` with a style sheet replaces the native drop-down
    rendering, which leaves the arrow invisible.  Drawing it in ``paintEvent``
    keeps the flat look while making the control readable.
    """

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        super().paintEvent(event)
        color = (
            self.palette().color(QPalette.WindowText)
            if self.isEnabled()
            else self.palette().color(QPalette.Disabled, QPalette.WindowText)
        )
        pen = QPen(color)
        pen.setWidthF(1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(pen)
        center_x = self.width() - 18.0
        center_y = self.height() / 2.0
        painter.drawLine(
            QPointF(center_x - 4.0, center_y - 2.0), QPointF(center_x, center_y + 2.5)
        )
        painter.drawLine(
            QPointF(center_x, center_y + 2.5), QPointF(center_x + 4.0, center_y - 2.0)
        )
        painter.end()


# --------------------------------------------------------------------------- #
# small message-box helpers
# --------------------------------------------------------------------------- #


def _info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def _warn(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def _error(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.critical(parent, title, text)


def _hint_label(text: str) -> QLabel:
    """Word-wrapped muted label that never widens its container.

    A plain word-wrapped ``QLabel`` still reports the full unwrapped text
    width as its minimum size, which would push the cards past the window
    edge.  Ignoring the horizontal size hint lets the layout wrap it instead.
    """
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return label


def _confirm(parent: QWidget, title: str, text: str) -> bool:
    answer = QMessageBox.question(
        parent,
        title,
        text,
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    return answer == QMessageBox.Yes


# --------------------------------------------------------------------------- #
# model row
# --------------------------------------------------------------------------- #


class ModelRow(QWidget):
    """One editable model row inside the models list."""

    def __init__(self, app: "ProviderManagerWindow", index: int) -> None:
        super().__init__()
        self.app = app

        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(ROW_SPACING)
        layout.setColumnMinimumWidth(0, INDEX_WIDTH)
        layout.setColumnMinimumWidth(3, REMOVE_WIDTH)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 1)

        self.index_label = QLabel(f"{index}.")
        self.index_label.setObjectName("index")

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Display name (shown in OpenCode)")
        self.name_edit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        self.id_edit = QLineEdit()
        self.id_edit.setPlaceholderText("Model ID (sent to the API)")
        self.id_edit.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

        self.remove_button = QPushButton("\u2715")
        self.remove_button.setObjectName("danger")
        self.remove_button.setFixedWidth(REMOVE_WIDTH)
        self.remove_button.setToolTip("Remove this model")
        self.remove_button.clicked.connect(lambda: self.app.remove_model_row(self))

        layout.addWidget(self.index_label, 0, 0)
        layout.addWidget(self.name_edit, 0, 1)
        layout.addWidget(self.id_edit, 0, 2)
        layout.addWidget(self.remove_button, 0, 3)

        self.name_edit.textChanged.connect(self.app.on_models_changed)
        self.id_edit.textChanged.connect(self.app.on_models_changed)

    def values(self) -> tuple[str, str]:
        return self.name_edit.text().strip(), self.id_edit.text().strip()

    def set_index(self, index: int) -> None:
        self.index_label.setText(f"{index}.")

    def focus(self) -> None:
        self.name_edit.setFocus()


# --------------------------------------------------------------------------- #
# main window
# --------------------------------------------------------------------------- #


class ProviderManagerWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.theme = "light"
        self.colors = qt_theme.palette(self.theme)
        self.model_rows: list[ModelRow] = []
        self.settings = config_manager.load_settings()

        self.setWindowTitle(f"{APP_TITLE} {APP_VERSION}")
        self.setMinimumSize(880, 620)

        self._build_ui()
        self._apply_theme(self.settings.get("theme", "light"))
        self._load_settings_into_form()
        self.add_model_row(focus=False)
        self.on_models_changed()
        self._update_auth_state()
        self._center()

    # ------------------------------------------------------------------ #
    # construction
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(16, 12, 16, 6)
        outer.setSpacing(0)

        # ---- header ----
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 10)
        header.setSpacing(8)

        title_box = QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(2)
        title_label = QLabel(APP_TITLE)
        title_label.setObjectName("title")
        subtitle_label = QLabel(
            "Add custom OpenAI-compatible providers to your OpenCode configuration."
        )
        subtitle_label.setObjectName("subtitle")
        title_box.addWidget(title_label)
        title_box.addWidget(subtitle_label)

        header.addLayout(title_box)
        header.addStretch(1)

        theme_label = QLabel("Theme:")
        theme_label.setObjectName("muted")
        self.theme_button = QPushButton("Dark mode")
        self.theme_button.clicked.connect(self.toggle_theme)
        header.addWidget(theme_label, 0, Qt.AlignVCenter)
        header.addWidget(self.theme_button, 0, Qt.AlignVCenter)

        outer.addLayout(header)

        # ---- scrollable body ----
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 4, 0)
        self.body_layout.setSpacing(10)

        self._build_provider_section()
        self._build_models_section()
        self._build_config_section()
        self._build_actions_section()
        self.body_layout.addStretch(1)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.body)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer.addWidget(self.scroll, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready.")

    def _make_card(self, title: str, subtitle: str | None = None) -> QGridLayout:
        card = QFrame()
        card.setObjectName("card")

        grid = QGridLayout(card)
        grid.setContentsMargins(16, 14, 16, 14)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 2)
        header_layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        header_layout.addWidget(title_label)
        if subtitle:
            header_layout.addWidget(_hint_label(subtitle))
        grid.addWidget(header, 0, 0, 1, 2)

        self.body_layout.addWidget(card)
        return grid

    def _add_field(
        self,
        grid: QGridLayout,
        row: int,
        label_text: str,
        field: QWidget,
        hint: str | None = None,
    ) -> int:
        label = QLabel(label_text)
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        grid.addWidget(label, row, 0)

        if hint:
            box = QWidget()
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(0, 0, 0, 0)
            box_layout.setSpacing(2)
            box_layout.addWidget(field)
            box_layout.addWidget(_hint_label(hint))
            grid.addWidget(box, row, 1)
        else:
            grid.addWidget(field, row, 1)
        return row + 1

    # ---- Section A ----
    def _build_provider_section(self) -> None:
        grid = self._make_card(
            "Provider",
            "Fields marked * are required. The provider name becomes the provider ID.",
        )

        self.provider_id_edit = QLineEdit()
        self.provider_id_edit.setPlaceholderText("e.g. manageit")
        self.provider_id_edit.textChanged.connect(self._refresh_default_model_options)

        self.display_name_edit = QLineEdit()
        self.display_name_edit.setPlaceholderText(
            "e.g. ManageIt API (defaults to provider name)"
        )

        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("e.g. https://ai.manageit.dev/api/v1")

        row = 1
        row = self._add_field(grid, row, "Provider name *", self.provider_id_edit)
        row = self._add_field(grid, row, "Display name", self.display_name_edit)
        row = self._add_field(grid, row, "Base URL *", self.base_url_edit)

        # API key with show/hide
        key_box = QWidget()
        key_layout = QVBoxLayout(key_box)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_layout.setSpacing(2)
        key_row = QHBoxLayout()
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.setSpacing(8)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("Paste the API key")
        self.show_key_check = QCheckBox("Show")
        self.show_key_check.toggled.connect(self._toggle_key_visibility)
        key_row.addWidget(self.api_key_edit, 1)
        key_row.addWidget(self.show_key_check)
        key_layout.addLayout(key_row)
        key_layout.addWidget(
            _hint_label("Stored only in your local opencode.json (plain text).")
        )
        row = self._add_field(grid, row, "API key *", key_box)

        self.auth_combo = ComboBox()
        self.auth_combo.addItems(list(provider_builder.AUTH_METHODS))
        self.auth_combo.currentTextChanged.connect(self._update_auth_state)
        row = self._add_field(grid, row, "Authentication *", self.auth_combo)

        self.custom_header_edit = QLineEdit()
        self.custom_header_edit.setPlaceholderText("e.g. X-API-Key")
        row = self._add_field(grid, row, "Custom header name", self.custom_header_edit)

        self.api_shape_combo = ComboBox()
        self.api_shape_combo.addItems(list(provider_builder.API_SHAPES))
        self._add_field(
            grid,
            row,
            "API type *",
            self.api_shape_combo,
            "Use Responses API if the provider rejects /chat/completions "
            "(error mentioning /v1/responses).",
        )

    # ---- Section B ----
    def _build_models_section(self) -> None:
        grid = self._make_card(
            "Models",
            "Display name is shown in OpenCode; model ID is sent to the API. "
            f"Maximum {MAX_MODELS}.",
        )

        toolbar = QWidget()
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(8)
        self.add_model_button = QPushButton("+  Add Model")
        self.add_model_button.setObjectName("accent")
        self.add_model_button.clicked.connect(lambda: self.add_model_row(focus=True))
        self.model_counter_label = QLabel(f"0/{MAX_MODELS} Models")
        self.model_counter_label.setObjectName("counter")
        toolbar_layout.addWidget(self.add_model_button)
        toolbar_layout.addStretch(1)
        toolbar_layout.addWidget(self.model_counter_label)
        grid.addWidget(toolbar, 1, 0, 1, 2)

        columns = QWidget()
        column_layout = QGridLayout(columns)
        column_layout.setContentsMargins(0, 0, 0, 2)
        column_layout.setHorizontalSpacing(ROW_SPACING)
        column_layout.setColumnMinimumWidth(0, INDEX_WIDTH)
        column_layout.setColumnMinimumWidth(3, REMOVE_WIDTH)
        column_layout.setColumnStretch(1, 1)
        column_layout.setColumnStretch(2, 1)
        name_head = QLabel("Display name")
        name_head.setObjectName("muted")
        id_head = QLabel("Model ID")
        id_head.setObjectName("muted")
        column_layout.addWidget(name_head, 0, 1)
        column_layout.addWidget(id_head, 0, 2)
        grid.addWidget(columns, 2, 0, 1, 2)

        holder = QWidget()
        self.models_layout = QVBoxLayout(holder)
        self.models_layout.setContentsMargins(0, 0, 0, 0)
        self.models_layout.setSpacing(6)
        grid.addWidget(holder, 3, 0, 1, 2)

    # ---- Section C ----
    def _build_config_section(self) -> None:
        grid = self._make_card(
            "OpenCode configuration",
            "Existing settings, providers and agents are always preserved.",
        )

        path_box = QWidget()
        path_layout = QVBoxLayout(path_box)
        path_layout.setContentsMargins(0, 0, 0, 0)
        path_layout.setSpacing(2)
        path_row = QHBoxLayout()
        path_row.setContentsMargins(0, 0, 0, 0)
        path_row.setSpacing(8)
        self.config_path_edit = QLineEdit(str(config_manager.default_config_path()))
        browse_button = QPushButton("Browse\u2026")
        browse_button.clicked.connect(self.browse_config)
        default_button = QPushButton("Use default")
        default_button.clicked.connect(self.use_default_config_path)
        path_row.addWidget(self.config_path_edit, 1)
        path_row.addWidget(browse_button)
        path_row.addWidget(default_button)
        path_layout.addLayout(path_row)
        path_layout.addWidget(
            _hint_label("A timestamped backup is created before every write.")
        )
        row = self._add_field(grid, row=1, label_text="Configuration file", field=path_box)

        default_box = QWidget()
        default_layout = QVBoxLayout(default_box)
        default_layout.setContentsMargins(0, 0, 0, 0)
        default_layout.setSpacing(2)
        default_row = QHBoxLayout()
        default_row.setContentsMargins(0, 0, 0, 0)
        default_row.setSpacing(8)
        self.default_model_combo = ComboBox()
        self.default_model_combo.setEditable(True)
        self.default_model_combo.setInsertPolicy(QComboBox.NoInsert)
        self.default_model_combo.lineEdit().setReadOnly(True)
        self.default_model_combo.lineEdit().setPlaceholderText(
            "(leave empty to keep the current default)"
        )
        clear_default_button = QPushButton("Clear")
        clear_default_button.clicked.connect(
            lambda: self.default_model_combo.setCurrentText("")
        )
        default_row.addWidget(self.default_model_combo, 1)
        default_row.addWidget(clear_default_button)
        default_layout.addLayout(default_row)
        default_layout.addWidget(
            _hint_label("Optional. Leave empty to keep the current default model unchanged.")
        )
        self._add_field(
            grid, row, "Default model", default_box
        )

    # ---- Section D ----
    def _build_actions_section(self) -> None:
        grid = self._make_card("Actions")

        buttons = QWidget()
        button_layout = QHBoxLayout(buttons)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(8)

        self.preview_button = QPushButton("Preview JSON")
        self.preview_button.clicked.connect(self.preview_json)
        self.save_button = QPushButton("Add / Update Provider")
        self.save_button.setObjectName("accent")
        self.save_button.clicked.connect(self.save_provider)
        self.validate_button = QPushButton("Validate Configuration")
        self.validate_button.clicked.connect(self.validate_configuration)
        self.folder_button = QPushButton("Open Configuration Folder")
        self.folder_button.clicked.connect(self.open_config_folder)
        self.clear_button = QPushButton("Clear Form")
        self.clear_button.clicked.connect(self.clear_form)

        button_layout.addWidget(self.preview_button)
        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.validate_button)
        button_layout.addWidget(self.folder_button)
        button_layout.addStretch(1)
        button_layout.addWidget(self.clear_button)

        grid.addWidget(buttons, 1, 0, 1, 2)

    # ------------------------------------------------------------------ #
    # theme / geometry
    # ------------------------------------------------------------------ #

    def _apply_theme(self, theme: str) -> None:
        self.theme = "dark" if theme == "dark" else "light"
        self.colors = qt_theme.palette(self.theme)
        app = QApplication.instance()
        if app is not None:
            app.setPalette(qt_theme.build_palette(self.colors))
            app.setStyleSheet(qt_theme.stylesheet(self.colors))
        self.theme_button.setText(
            "Light mode" if self.theme == "dark" else "Dark mode"
        )

    def toggle_theme(self) -> None:
        new_theme = "light" if self.theme == "dark" else "dark"
        self._apply_theme(new_theme)
        self.settings["theme"] = new_theme
        config_manager.save_settings(self.settings)

    def _center(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            self.resize(1020, 820)
            return
        area = screen.availableGeometry()
        width = min(1040, max(880, area.width() - 120))

        # The layout must be resolved before sizeHint() reports the real
        # content height (a freshly built widget still returns a guess).
        central = self.centralWidget()
        if central is not None and central.layout() is not None:
            central.layout().activate()
        self.body_layout.activate()

        # Prefer a window tall enough to show every card without scrolling,
        # but never taller than the usable screen area.
        content_height = self.body.sizeHint().height() + CONTENT_OVERHEAD
        height = min(max(620, content_height), area.height() - 40)
        self.resize(width, height)

        frame = self.frameGeometry()
        frame.moveCenter(area.center())
        self.move(frame.topLeft())

    def fit_to_content(self) -> None:
        """Grow the window to the content height once the layout is live.

        ``sizeHint()`` is only trustworthy after the first show, so the exact
        fit happens here rather than in :meth:`_center`.
        """
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        needed = self.body.sizeHint().height() + CONTENT_OVERHEAD
        target = min(max(620, needed), area.height() - 40)
        if target > self.height():
            self.resize(self.width(), target)
            frame = self.frameGeometry()
            frame.moveCenter(area.center())
            self.move(frame.topLeft())

    # ------------------------------------------------------------------ #
    # models
    # ------------------------------------------------------------------ #

    def add_model_row(self, focus: bool = True) -> None:
        if len(self.model_rows) >= MAX_MODELS:
            _info(
                self,
                APP_TITLE,
                f"You can add at most {MAX_MODELS} models per provider.",
            )
            return
        row = ModelRow(self, len(self.model_rows) + 1)
        self.models_layout.addWidget(row)
        self.model_rows.append(row)
        if focus:
            row.focus()
        self.on_models_changed()

    def remove_model_row(self, row: ModelRow) -> None:
        if row not in self.model_rows:
            return
        if len(self.model_rows) == 1:
            if not _confirm(
                self,
                APP_TITLE,
                "This is the last model row. Clear it instead of removing it?",
            ):
                return
            row.name_edit.clear()
            row.id_edit.clear()
            return
        self.model_rows.remove(row)
        self.models_layout.removeWidget(row)
        row.setParent(None)
        row.deleteLater()
        self._renumber_rows()
        self.on_models_changed()

    def _renumber_rows(self) -> None:
        for index, row in enumerate(self.model_rows, start=1):
            row.set_index(index)

    def on_models_changed(self) -> None:
        count = len(self.model_rows)
        self.model_counter_label.setText(f"{count}/{MAX_MODELS} Models")
        self.add_model_button.setEnabled(count < MAX_MODELS)
        self._refresh_default_model_options()

    def _refresh_default_model_options(self, *_args) -> None:
        provider_id = self.provider_id_edit.text().strip()
        current = self.default_model_combo.currentText().strip()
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

        combo = self.default_model_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(options)
        combo.setCurrentText(current if current in options else "")
        combo.blockSignals(False)

    def collect_models(self) -> list[tuple[str, str]]:
        return [row.values() for row in self.model_rows if any(row.values())]

    # ------------------------------------------------------------------ #
    # auth / key
    # ------------------------------------------------------------------ #

    def _update_auth_state(self, *_args) -> None:
        is_custom = self.auth_combo.currentText() == provider_builder.AUTH_CUSTOM
        self.custom_header_edit.setEnabled(is_custom)

    def _toggle_key_visibility(self, visible: bool) -> None:
        self.api_key_edit.setEchoMode(
            QLineEdit.Normal if visible else QLineEdit.Password
        )

    # ------------------------------------------------------------------ #
    # validation
    # ------------------------------------------------------------------ #

    def validate_form(self) -> tuple[bool, list[str]]:
        errors: list[str] = []

        for check, value in (
            (validators.validate_provider_id, self.provider_id_edit.text()),
            (validators.validate_display_name, self.display_name_edit.text()),
            (validators.validate_url, self.base_url_edit.text()),
            (validators.validate_api_key, self.api_key_edit.text()),
        ):
            message = check(value)
            if message:
                errors.append(message)

        if self.auth_combo.currentText() == provider_builder.AUTH_CUSTOM:
            message = validators.validate_header_name(self.custom_header_edit.text())
            if message:
                errors.append(message)

        errors.extend(validators.validate_models(self.collect_models()))

        path_message = validators.validate_config_path(self.config_path_edit.text())
        if path_message:
            errors.append(path_message)

        return (not errors), errors

    def _show_errors(self, errors: list[str]) -> None:
        _error(
            self,
            "Please fix the following",
            "\n".join(f"\u2022 {error}" for error in errors),
        )

    # ------------------------------------------------------------------ #
    # build config
    # ------------------------------------------------------------------ #

    def build_provider_entry(self) -> dict[str, Any]:
        return provider_builder.build_provider_entry(
            provider_id=self.provider_id_edit.text(),
            display_name=self.display_name_edit.text(),
            base_url=self.base_url_edit.text(),
            api_key=self.api_key_edit.text(),
            auth_method=self.auth_combo.currentText(),
            models=self.collect_models(),
            custom_header_name=self.custom_header_edit.text(),
            api_shape=self.api_shape_combo.currentText(),
        )

    def build_merged_config(self) -> tuple[dict[str, Any], Any, str]:
        provider_id = self.provider_id_edit.text().strip()
        path = self.config_path_edit.text().strip()
        existing = config_manager.read_config(path)
        entry = self.build_provider_entry()

        default_model = self.default_model_combo.currentText().strip() or None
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
            _error(self, APP_TITLE, str(error))
            return

        dialog = JsonPreviewDialog(
            self,
            config=config,
            path=path,
            provider_id=result.provider_id,
        )
        dialog.exec()
        self.set_status("Preview generated (API key masked).")

    def save_provider(self) -> None:
        ok, errors = self.validate_form()
        if not ok:
            self._show_errors(errors)
            return

        path = self.config_path_edit.text().strip()
        provider_id = self.provider_id_edit.text().strip()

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
            if not _confirm(self, "Provider already exists", warning):
                self.set_status("Update cancelled.")
                return

        try:
            config, result, _ = self.build_merged_config()
        except config_manager.ConfigError as error:
            self._handle_config_error(error)
            return
        except ValueError as error:
            _error(self, APP_TITLE, str(error))
            return

        try:
            backup = config_manager.save_config(path, config)
        except (OSError, config_manager.ConfigError) as error:
            _error(
                self,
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
        if self.default_model_combo.currentText().strip():
            lines.append(
                f"Default model set to: {self.default_model_combo.currentText().strip()}"
            )
        else:
            lines.append("Existing default model left unchanged.")

        _info(self, "Saved", "\n".join(lines))
        self.set_status(f"Provider '{provider_id}' {action}.")

    def validate_configuration(self) -> None:
        path = self.config_path_edit.text().strip()
        path_message = validators.validate_config_path(path)
        if path_message:
            self._show_errors([path_message])
            return

        file_path = Path(path)
        if not file_path.exists():
            _warn(
                self,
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

        _info(self, "Configuration valid", "\n".join(lines))
        self.set_status("Configuration validated.")

    def _handle_config_error(self, error: config_manager.ConfigError) -> None:
        path = error.path or self.config_path_edit.text().strip()
        _error(
            self,
            "Invalid configuration file",
            f"{error}\n\nThe file was NOT modified.",
        )
        self.set_status("Configuration error - nothing was written.")
        if path and Path(path).exists():
            if _confirm(
                self,
                "Open for repair?",
                "Open the file in your default editor to repair it manually?",
            ):
                self._open_path(Path(path))

    def browse_config(self) -> None:
        current = Path(
            self.config_path_edit.text().strip() or config_manager.default_config_path()
        )
        initial_dir = current.parent if current.parent.exists() else Path.home()
        chosen, _filter = QFileDialog.getSaveFileName(
            self,
            "Select or create opencode.json",
            str(initial_dir / current.name),
            "OpenCode configuration (*.json *.jsonc);;All files (*)",
        )
        if chosen:
            self.config_path_edit.setText(chosen)
            self.settings["last_config_path"] = chosen
            config_manager.save_settings(self.settings)
            self.set_status(f"Configuration path set to {chosen}")

    def use_default_config_path(self) -> None:
        self.config_path_edit.setText(str(config_manager.default_config_path()))
        self.set_status("Using the default OpenCode configuration path.")

    def open_config_folder(self) -> None:
        path = Path(
            self.config_path_edit.text().strip() or config_manager.default_config_path()
        )
        folder = path.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            _error(self, "Cannot open folder", f"{folder}\n\n{error}")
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
        if not _confirm(self, "Clear form", "Clear all provider fields and models?"):
            return
        self.provider_id_edit.clear()
        self.display_name_edit.clear()
        self.base_url_edit.clear()
        self.api_key_edit.clear()
        self.custom_header_edit.clear()
        self.auth_combo.setCurrentText(provider_builder.AUTH_BEARER)
        self.api_shape_combo.setCurrentText(provider_builder.API_CHAT)
        self.default_model_combo.setCurrentText("")
        self.show_key_check.setChecked(False)
        self.api_key_edit.setEchoMode(QLineEdit.Password)

        for row in self.model_rows:
            self.models_layout.removeWidget(row)
            row.setParent(None)
            row.deleteLater()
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
            self.config_path_edit.setText(str(last_path))

    def set_status(self, message: str) -> None:
        self.statusBar().showMessage(message)


# --------------------------------------------------------------------------- #
# JSON preview
# --------------------------------------------------------------------------- #


class JsonPreviewDialog(QDialog):
    """Preview of the merged configuration with masked secrets."""

    def __init__(
        self,
        parent: QWidget,
        *,
        config: dict[str, Any],
        path: str,
        provider_id: str,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.masked = True

        self.setWindowTitle(f"JSON Preview \u2014 {provider_id}")
        self.resize(820, 640)
        self.setMinimumSize(560, 400)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)
        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 0, 0, 0)
        text_box.setSpacing(2)
        title_label = QLabel("Preview of the merged opencode.json")
        title_label.setObjectName("title")
        path_label = QLabel(path)
        path_label.setObjectName("muted")
        path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text_box.addWidget(title_label)
        text_box.addWidget(path_label)
        header.addLayout(text_box)
        header.addStretch(1)
        self.reveal_check = QCheckBox("Reveal API key")
        self.reveal_check.toggled.connect(self.refresh)
        header.addWidget(self.reveal_check, 0, Qt.AlignTop)
        layout.addLayout(header)

        self.text = QPlainTextEdit()
        self.text.setObjectName("json")
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.setTabStopDistance(28)
        layout.addWidget(self.text, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(8)
        hint = QLabel(
            "Nothing is written to disk until you click 'Add / Update Provider'."
        )
        hint.setObjectName("muted")
        footer.addWidget(hint)
        footer.addStretch(1)
        copy_button = QPushButton("Copy to Clipboard")
        copy_button.clicked.connect(self.copy)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        footer.addWidget(copy_button)
        footer.addWidget(close_button)
        layout.addLayout(footer)

        self.refresh()

    def refresh(self, *_args) -> None:
        self.masked = not self.reveal_check.isChecked()
        self.text.setPlainText(provider_builder.dumps(self.config, mask=self.masked))

    def copy(self) -> None:
        payload = provider_builder.dumps(self.config, mask=self.masked)
        QApplication.clipboard().setText(payload)
        if not self.masked:
            _warn(
                self,
                "Copied with secret",
                "The JSON (including your API key) was copied to the clipboard. "
                "Paste it carefully.",
            )
        else:
            _info(self, "Copied", "Masked JSON copied to the clipboard.")


# --------------------------------------------------------------------------- #
# entry point
# --------------------------------------------------------------------------- #


def run() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setApplicationDisplayName(APP_TITLE)
    app.setStyle("Fusion")
    window = ProviderManagerWindow()
    window.show()
    window.fit_to_content()
    app.exec()
