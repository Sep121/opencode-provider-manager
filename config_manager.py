"""Reading, merging and safely writing ``opencode.json``.

The rules implemented here are deliberately conservative:

* the existing document is parsed and mutated in place - never regenerated,
* unknown keys (agents, permissions, plugins, other providers, ...) survive,
* a timestamped backup is taken before any write,
* writes go through a temporary file in the same directory + ``os.replace``,
* malformed input is reported, never overwritten.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

APP_NAME = "OpenCodeProviderManager"
SCHEMA_URL = "https://opencode.ai/config.json"

# Keys that hold providers, newest first.  ``provider`` is deprecated in
# OpenCode 2.x but is still read, so it must be checked for conflicts.
PROVIDER_KEYS = ("providers", "provider")


class ConfigError(Exception):
    """Raised when a configuration file cannot be read or parsed."""

    def __init__(self, message: str, *, path: str | None = None, line: int | None = None):
        super().__init__(message)
        self.message = message
        self.path = path
        self.line = line

    def __str__(self) -> str:
        base = self.message
        if self.line:
            base = f"{base} (line {self.line}, column 0)"
        if self.path:
            base = f"{base}\n\nFile: {self.path}"
        return base


def default_config_path() -> Path:
    """``%USERPROFILE%\\.config\\opencode\\opencode.json`` on Windows."""
    home = Path.home()
    return home / ".config" / "opencode" / "opencode.json"


def settings_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / APP_NAME / "settings.json"


# --------------------------------------------------------------------------- #
# settings (never contains secrets)
# --------------------------------------------------------------------------- #


def load_settings() -> dict[str, Any]:
    path = settings_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict[str, Any]) -> None:
    path = settings_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(path, json.dumps(settings, indent=2, ensure_ascii=False))
    except OSError:
        # Settings are a convenience; failing to persist them must not break
        # the application.
        pass


# --------------------------------------------------------------------------- #
# JSON / JSONC parsing
# --------------------------------------------------------------------------- #

_COMMENT_OR_STRING_RE = re.compile(
    r'"(?:\\.|[^"\\])*"'      # double-quoted string
    r"|//[^\n]*"              # line comment
    r"|/\*.*?\*/",            # block comment
    re.DOTALL,
)
_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")


def strip_jsonc(text: str) -> str:
    """Remove comments and trailing commas so ``json`` can parse the file."""

    def replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token.startswith('"'):
            return token
        # Preserve line breaks so reported line numbers stay accurate.
        return "\n" * token.count("\n")

    without_comments = _COMMENT_OR_STRING_RE.sub(replace, text)
    return _TRAILING_COMMA_RE.sub(r"\1", without_comments)


def parse_json_text(text: str, *, path: str | None = None) -> Any:
    stripped = text.lstrip("\ufeff")
    if not stripped.strip():
        return {}
    try:
        return json.loads(stripped)
    except json.JSONDecodeError as first_error:
        try:
            return json.loads(strip_jsonc(stripped))
        except json.JSONDecodeError as error:
            raise ConfigError(
                "The file is not valid JSON: " + error.msg,
                path=path,
                line=error.lineno,
            ) from None


def read_config(path: str | Path) -> dict[str, Any]:
    """Read and parse a configuration file, returning a dict."""
    file_path = Path(path)
    if not file_path.exists():
        return {"$schema": SCHEMA_URL}
    try:
        text = file_path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise ConfigError(f"Cannot read the file: {error.strerror or error}", path=str(file_path))
    except UnicodeDecodeError:
        raise ConfigError("The file is not valid UTF-8 text.", path=str(file_path)) from None

    data = parse_json_text(text, path=str(file_path))
    if not isinstance(data, dict):
        raise ConfigError(
            "The configuration root must be a JSON object ({ ... }).",
            path=str(file_path),
        )
    return data


def validate_json_text(text: str, *, path: str | None = None) -> dict[str, Any]:
    data = parse_json_text(text, path=path)
    if not isinstance(data, dict):
        raise ConfigError("The configuration root must be a JSON object.", path=path)
    return data


# --------------------------------------------------------------------------- #
# Provider merging
# --------------------------------------------------------------------------- #


@dataclass
class MergeResult:
    config: dict[str, Any]
    provider_id: str
    replaced_existing: bool
    previous_entry: dict[str, Any] | None
    deprecated_hit: bool


def find_provider(config: dict[str, Any], provider_id: str) -> tuple[str, dict[str, Any]] | None:
    """Return ``(section_key, entry)`` for an existing provider, if any."""
    for section in PROVIDER_KEYS:
        block = config.get(section)
        if isinstance(block, dict):
            for key, value in block.items():
                if key == provider_id and isinstance(value, dict):
                    return section, value
    return None


def merge_provider(
    config: dict[str, Any],
    provider_id: str,
    entry: dict[str, Any],
    *,
    default_model: str | None = None,
    force_section: str = "providers",
) -> MergeResult:
    """Insert or update one provider without touching anything else.

    ``default_model`` - when given - sets the top-level ``model`` key.  When
    ``None`` the existing default model is preserved verbatim.
    """
    updated = copy.deepcopy(config)

    section = force_section
    existing = find_provider(updated, provider_id)
    previous_entry: dict[str, Any] | None = None
    deprecated_hit = False
    replaced_existing = False

    if existing is not None:
        existing_section, previous_entry = existing
        replaced_existing = True
        if existing_section == "provider":
            deprecated_hit = True
            section = "provider"

    block = updated.get(section)
    if not isinstance(block, dict):
        block = {}
        updated[section] = block

    if provider_id in block and isinstance(block[provider_id], dict):
        merged = dict(block[provider_id])
        merged.update(entry)
        block[provider_id] = merged
    else:
        block[provider_id] = entry

    if default_model:
        updated["model"] = default_model

    if "$schema" not in updated:
        updated["$schema"] = SCHEMA_URL

    return MergeResult(
        config=updated,
        provider_id=provider_id,
        replaced_existing=replaced_existing,
        previous_entry=previous_entry,
        deprecated_hit=deprecated_hit,
    )


def remove_provider(config: dict[str, Any], provider_id: str) -> dict[str, Any]:
    updated = copy.deepcopy(config)
    for section in PROVIDER_KEYS:
        block = updated.get(section)
        if isinstance(block, dict) and provider_id in block:
            del block[provider_id]
    return updated


# --------------------------------------------------------------------------- #
# Writing
# --------------------------------------------------------------------------- #


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def backup_file(path: str | Path) -> Path | None:
    """Copy ``path`` to a timestamped sibling. Returns the backup path."""
    file_path = Path(path)
    if not file_path.exists():
        return None
    candidate = file_path.with_name(f"{file_path.name}.bak-{timestamp()}")
    counter = 1
    while candidate.exists():
        candidate = file_path.with_name(
            f"{file_path.name}.bak-{timestamp()}-{counter}"
        )
        counter += 1
    shutil.copy2(file_path, candidate)
    return candidate


def atomic_write(path: str | Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically (temp file + ``os.replace``)."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    fd, temp_name = tempfile.mkstemp(
        prefix=f".{file_path.name}.", suffix=".tmp", dir=str(file_path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, file_path)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def save_config(
    path: str | Path,
    config: dict[str, Any],
    *,
    create_backup: bool = True,
) -> Path | None:
    """Validate, back up and atomically write ``config``.

    Returns the backup path (``None`` when the file did not exist yet).
    """
    text = json.dumps(config, indent=2, ensure_ascii=False) + "\n"

    # Round-trip validation before anything touches the disk.
    reparsed = json.loads(text)
    if not isinstance(reparsed, dict):
        raise ConfigError("Refusing to write: generated configuration is not an object.")

    file_path = Path(path)
    backup: Path | None = None
    if create_backup and file_path.exists():
        backup = backup_file(file_path)

    atomic_write(file_path, text)
    return backup
