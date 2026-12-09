# OpenCode Provider Manager

A small Windows desktop app (Python + Tkinter) for adding custom OpenAI-compatible
providers to an OpenCode `opencode.json` file without hand-editing JSON.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey)

## Features

- Add or update a provider with a base URL, API key and auth header.
- Choose the API type: Chat Completions or the Responses API.
- Up to 30 models per provider, each with a display name and model ID.
- Live JSON preview with the API key masked by default.
- **Never overwrites your config** - existing providers, agents, permissions,
  plugins and other settings are preserved.
- Timestamped backup before every write, then an atomic replace.
- Malformed JSON is reported and left untouched.
- Light and dark themes; remembers the last config path (never the API key).
- Works with both the current `providers` key and the deprecated `provider` key.

## Configuration schema

This app targets **OpenCode 2.x**. The field names were verified against a live
install with `opencode debug config`, because the public docs differ from what the
binary actually accepts:

| What | Correct field |
| --- | --- |
| Provider block | `providers` (top level) |
| Provider package | `package` - see [API type](#api-type-chat-completions-vs-responses) |
| Base URL | `settings.baseURL` |
| Credentials | `headers` |
| Model identifier | `modelID` |

### API type: Chat Completions vs Responses

OpenCode 2.x decides which endpoint to call from the provider `package`. Some
upstreams have disabled the legacy Chat Completions endpoint and only accept the
Responses API, returning an error like:

> 本站已停用 /v1/chat/completions 接口，请改用 /v1/responses

Pick the matching option in the app's **API type** dropdown:

| App selection | `package` | Endpoint called |
| --- | --- | --- |
| Chat Completions | `@ai-sdk/openai-compatible` | `/v1/chat/completions` |
| Responses API | `@ai-sdk/openai` | `/v1/responses` |

This mapping was confirmed by pointing each package at a local mock HTTP server
and capturing the request path OpenCode actually used.

Generated output looks like this:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "providers": {
    "manageit": {
      "name": "ManageIt API",
      "package": "@ai-sdk/openai-compatible",
      "settings": { "baseURL": "https://ai.manageit.dev/api/v1" },
      "headers": { "Authorization": "Bearer YOUR_API_KEY" },
      "models": {
        "nemotron-3.5-lightning:free": {
          "name": "Nemotron 3.5 Lightning Free",
          "modelID": "manageit/nemotron-3.5-lightning:free"
        }
      }
    }
  }
}
```

## Install

### Option 1: prebuilt executable

Build one with the command in [Build the executable](#build-the-executable),
or grab `OpenCodeProviderManager.exe` from a release. No Python required to run it.

### Option 2: from source

```bash
pip install -r requirements.txt
python main.py
```

> The compiled binary is intentionally not committed to this repo (it is a ~12 MB
> build artifact). Build it locally with the command below.

## Build the executable

```bash
pip install pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed \
  --name OpenCodeProviderManager \
  --hidden-import config_manager --hidden-import provider_builder \
  --hidden-import validators --hidden-import styles \
  main.py
```

The result is `dist/OpenCodeProviderManager.exe`.

## Usage

1. Launch the app. The config path defaults to
   `%USERPROFILE%\.config\opencode\opencode.json`.
2. Fill in **Provider name**, **Display name**, **Base URL** and **API key**.
3. Pick an authentication method:
   - `Authorization: Bearer` - sends `Authorization: Bearer <key>`
   - `x-api-key` - sends `x-api-key: <key>`
   - `Custom Header` - sends `<your header name>: <key>`
4. Choose an **API type**:
   - `Chat Completions` - for most OpenAI-compatible endpoints.
   - `Responses API` - if the provider rejects `/chat/completions` and asks for
     `/v1/responses`.
5. Add models. The display name is shown in OpenCode; the model ID is what the
   API receives.
6. Click **Preview JSON** to review the merged result.
7. Click **Add / Update Provider**. If the provider already exists you are asked
   to confirm first.

## Project layout

```
main.py               entry point and Python version check
gui.py                Tkinter interface and preview window
config_manager.py     read / merge / backup / atomic write
provider_builder.py   builds provider entries and auth headers
validators.py         input validation rules
styles.py             light and dark ttk themes
test_config.py        unit tests
```

## Tests

```bash
python -m unittest -v test_config
```

Covers provider generation, all three auth methods, the 30-model limit,
duplicate model IDs, default-model preservation, malformed JSON handling,
backups, atomic writes, JSONC input and Unicode model names.

## Security notes

- API keys are written only to your local `opencode.json`.
- Keys are masked in the JSON preview unless you explicitly reveal them.
- Nothing is logged or transmitted anywhere; the app makes no network calls.
- **Keys are stored in plain text.** Anyone with read access to the file, or any
  local process running as you, can read them. Treat the file as a secret and
  keep it out of version control - this repo's `.gitignore` already excludes it.

## License

MIT
