"""Entry point for OpenCode Provider Manager."""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox


def _check_python() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit(
            "OpenCode Provider Manager requires Python 3.10 or newer "
            f"(found {sys.version.split()[0]})."
        )


def main() -> int:
    _check_python()
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print(
            "Tkinter is not available in this Python installation.\n"
            "On Windows, reinstall Python from python.org and keep the "
            "'tcl/tk and IDLE' option checked.",
            file=sys.stderr,
        )
        return 1

    import gui

    try:
        gui.run()
    except tk.TclError as error:
        try:
            messagebox.showerror("OpenCode Provider Manager", str(error))
        except tk.TclError:
            print(f"Cannot start the interface: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
