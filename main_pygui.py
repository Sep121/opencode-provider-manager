"""Entry point for the Dear PyGui build of OpenCode Provider Manager."""

from __future__ import annotations

import sys


def _check_python() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit(
            "OpenCode Provider Manager (Dear PyGui) requires Python 3.10 or newer "
            f"(found {sys.version.split()[0]})."
        )


def main() -> int:
    _check_python()
    try:
        import dearpygui.dearpygui  # noqa: F401
    except ImportError:
        print(
            "Dear PyGui is not installed in this Python installation.\n"
            "Install it with:  python -m pip install dearpygui",
            file=sys.stderr,
        )
        return 1

    import pygui_gui

    try:
        pygui_gui.run()
    except Exception as error:  # noqa: BLE001 - report startup failures to the user
        print(f"Cannot start the interface: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
