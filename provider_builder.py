"""Build OpenCode provider configuration blocks.

Targets the configuration schema shipped with OpenCode 2.x:

    {
      "$schema": "https://opencode.ai/config.json",
      "providers": {
        "<providerID>": {
          "name": "...",
          "package": "@ai-sdk/openai-compatible",
          "settings": { "baseURL": "..." },
          "headers": { "Authorization": "Bearer ..." },
          "models": {
            "<modelKey>": { "name": "...", "modelID": "..." }
          }
        }
      }
    }

Notes verified against `opencode debug config` on OpenCode 2.4.0:
  * the modern key is ``providers`` (``provider`` is deprecated),
  * model entries use ``modelID`` - ``id`` is not valid there,
  * credentials may live in ``headers``; that is what the bundled
    openai-compatible adapter forwards to the upstream API.
"""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Iterable

OPENAI_COMPATIBLE_PACKAGE = "@ai-sdk/openai-compatible"
OPENAI_PACKAGE = "@ai-sdk/openai"
SCHEMA_URL = "https://opencode.ai/config.json"

# OpenCode 2.x selects the wire protocol from the provider ``package``.  Only
# packages that map to the OpenAI Responses API will POST to /v1/responses;
# ``@ai-sdk/openai-compatible`` always uses /v1/chat/completions.
# Verified by capturing live requests against a local mock server.
API_CHAT = "Chat Completions (/v1/chat/completions)"
API_RESPONSES = "Responses API (/v1/responses)"

API_SHAPES = {
    API_CHAT: OPENAI_COMPATIBLE_PACKAGE,
    API_RESPONSES: OPENAI_PACKAGE,
}

AUTH_BEARER = "Authorization: Bearer"
AUTH_X_API_KEY = "x-api-key"
AUTH_CUSTOM = "Custom Header"
AUTH_METHODS = (AUTH_BEARER, AUTH_X_API_KEY, AUTH_CUSTOM)

SECRET_KEYS = {
    "authorization",
    "x-api-key",
    "api-key",
    "apikey",
    "api_key",
    "proxy-authorization",
}

_MODEL_KEY_WHITESPACE_RE = re.compile(r"\s+")
_MODEL_KEY_INVALID_RE = re.compile(r"[^A-Za-z0-9._:-]+")


def build_auth_headers(
    api_key: str,
    auth_method: str,
    custom_header_name: str | None = None,
) -> dict[str, str]:
    """Return the header block for the selected authentication method."""
    key = (api_key or "").strip()
    if auth_method == AUTH_X_API_KEY:
        return {"x-api-key": key}
    if auth_method == AUTH_CUSTOM:
        name = (custom_header_name or "").strip()
        if not name:
            raise ValueError("A custom header name is required.")
        return {name: key}
    return {"Authorization": f"Bearer {key}"}


def derive_model_key(model_id: str, provider_id: str = "") -> str:
    """Derive the short model key used inside ``providers.<id>.models``.

    ``manageit/nemotron-3.5-lightning:free`` with provider ``manageit``
    becomes ``nemotron-3.5-lightning:free``.  Characters that would break a
    ``provider/model`` reference are replaced with a hyphen.
    """
    value = (model_id or "").strip()
    if not value:
        return ""
    if provider_id:
        prefix = provider_id.strip() + "/"
        if value.lower().startswith(prefix.lower()):
            value = value[len(prefix):]
    if "/" in value:
        value = value.rsplit("/", 1)[-1]
    value = _MODEL_KEY_WHITESPACE_RE.sub("-", value)
    value = _MODEL_KEY_INVALID_RE.sub("-", value).strip("-")
    return value or "model"


def build_model_entries(
    models: Iterable[tuple[str, str]],
    provider_id: str,
) -> dict[str, dict[str, str]]:
    """Build the ``models`` mapping, keeping keys unique within the provider."""
    entries: dict[str, dict[str, str]] = {}
    used: set[str] = set()

    for display_name, model_id in models:
        display_name = (display_name or "").strip()
        model_id = (model_id or "").strip()
        if not model_id:
            continue

        key = derive_model_key(model_id, provider_id)
        base = key
        suffix = 2
        while key in used:
            key = f"{base}-{suffix}"
            suffix += 1
        used.add(key)

        entry: dict[str, str] = {"name": display_name or model_id}
        entry["modelID"] = model_id
        entries[key] = entry

    return entries


def build_provider_entry(
    *,
    provider_id: str,
    display_name: str,
    base_url: str,
    api_key: str,
    auth_method: str,
    models: Iterable[tuple[str, str]],
    custom_header_name: str | None = None,
    api_shape: str = API_CHAT,
) -> dict[str, Any]:
    """Build one entry for ``providers.<provider_id>``."""
    provider_id = (provider_id or "").strip()
    base_url = (base_url or "").strip().rstrip("/")

    return {
        "name": (display_name or "").strip() or provider_id,
        "package": API_SHAPES.get(api_shape, OPENAI_COMPATIBLE_PACKAGE),
        "settings": {"baseURL": base_url},
        "headers": build_auth_headers(api_key, auth_method, custom_header_name),
        "models": build_model_entries(models, provider_id),
    }


def build_default_model_ref(provider_id: str, model_key: str) -> str:
    return f"{(provider_id or '').strip()}/{(model_key or '').strip()}"


def mask_secret(value: str) -> str:
    value = str(value)
    if len(value) <= 8:
        return "*" * 10
    return value[:4] + "*" * 8 + value[-4:]


def mask_secrets(obj: Any) -> Any:
    """Deep-copy ``obj`` and mask every credential-looking value."""
    result = copy.deepcopy(obj)

    def walk(node: Any, secret_context: bool) -> None:
        if isinstance(node, dict):
            for key, value in list(node.items()):
                key_lower = str(key).lower()
                secret = (
                    secret_context
                    or key_lower == "headers"
                    or key_lower in SECRET_KEYS
                )
                if isinstance(value, (dict, list)):
                    walk(value, secret)
                elif secret and isinstance(value, str):
                    node[key] = mask_secret(value)
        elif isinstance(node, list):
            for item in node:
                walk(item, secret_context)

    walk(result, False)
    return result


def dumps(obj: Any, *, mask: bool = False) -> str:
    """Pretty-print configuration as UTF-8 friendly JSON."""
    payload = mask_secrets(obj) if mask else obj
    return json.dumps(payload, indent=2, ensure_ascii=False)
