"""Input validation helpers for OpenCode Provider Manager.

Every validator returns ``None`` when the value is acceptable, or a short
human readable error string.  Keeping validation free of Tkinter makes the
rules easy to unit test.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

MAX_MODELS = 30

# OpenCode provider IDs end up in ``provider/model`` references and in the
# JSON schema's ``Provider.ID``.  Slashes and '#' would make the reference
# ambiguous, so they are rejected.
PROVIDER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# RFC 7230 token characters, used for custom HTTP header names.
HEADER_NAME_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def validate_provider_id(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return "Provider name is required - it becomes the provider ID in opencode.json."
    if "/" in value or "#" in value:
        return "Provider name must not contain '/' or '#'."
    if not PROVIDER_ID_RE.match(value):
        return (
            "Provider name may only contain letters, digits, dot, underscore and "
            "hyphen, and must start with a letter or digit (max 64 characters)."
        )
    return None


def validate_display_name(value: str) -> str | None:
    value = (value or "").strip()
    if _CONTROL_CHARS_RE.search(value):
        return "Display name contains control characters."
    if len(value) > 120:
        return "Display name is too long (maximum 120 characters)."
    return None


def validate_url(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return "Base URL is required (for example https://api.example.com/v1)."
    if any(ch.isspace() for ch in value):
        return "Base URL must not contain spaces."
    try:
        parsed = urlparse(value)
    except ValueError:
        return "Base URL is not a valid URL."
    if parsed.scheme not in ("http", "https"):
        return "Base URL must start with http:// or https://."
    if not parsed.netloc:
        return "Base URL must include a host name."
    if parsed.fragment:
        return "Base URL must not contain a fragment (#...)."
    return None


def validate_api_key(value: str) -> str | None:
    value = value or ""
    if not value.strip():
        return "API key is required."
    if any(ch in value for ch in ("\r", "\n")):
        return "API key must be a single line."
    return None


def validate_header_name(value: str) -> str | None:
    value = (value or "").strip()
    if not value:
        return "Custom header name is required when 'Custom Header' is selected."
    if not HEADER_NAME_RE.match(value):
        return "Custom header name contains invalid characters."
    return None


def validate_models(models: list[tuple[str, str]]) -> list[str]:
    """Validate model rows given as ``(display_name, model_id)`` tuples."""
    errors: list[str] = []
    if not models:
        return ["Add at least one model."]
    if len(models) > MAX_MODELS:
        errors.append(
            f"Too many models ({len(models)}). The maximum is {MAX_MODELS} per provider."
        )

    seen_ids: dict[str, int] = {}
    for index, (name, model_id) in enumerate(models, start=1):
        name = (name or "").strip()
        model_id = (model_id or "").strip()

        if not name:
            errors.append(f"Model row {index}: display name is required.")
        elif _CONTROL_CHARS_RE.search(name):
            errors.append(f"Model row {index}: display name contains control characters.")

        if not model_id:
            errors.append(f"Model row {index}: model ID is required.")
            continue
        if any(ch.isspace() for ch in model_id):
            errors.append(f"Model row {index}: model ID must not contain spaces.")
        if "#" in model_id:
            errors.append(f"Model row {index}: model ID must not contain '#'.")

        if model_id in seen_ids:
            errors.append(
                f"Duplicate model ID '{model_id}' in rows "
                f"{seen_ids[model_id]} and {index}."
            )
        else:
            seen_ids[model_id] = index

    return errors


def validate_config_path(value: str) -> str | None:
    from pathlib import Path

    raw = (value or "").strip()
    if not raw:
        return "OpenCode configuration file path is required."
    path = Path(raw)
    if path.exists() and path.is_dir():
        return "The configuration path points to a folder, not a file."
    if path.suffix.lower() not in (".json", ".jsonc"):
        return "The configuration file must have a .json or .jsonc extension."
    return None
