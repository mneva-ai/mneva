"""in_use.py — let an upgrade replace files that Windows holds open.

Windows will not overwrite or delete a program that is running or a library
that is loaded, but it does allow renaming one. `mneva upgrade` always meets
this: mneva.exe is running the upgrade. uv then fails to write the new
mneva.exe, and if an AI tool has mneva's MCP server open, it stops halfway
through deleting a loaded library and leaves the install broken.

So files in use are renamed before the tool runs, and renamed back if the tool
did not put a new one in their place. A file that cannot even be renamed stops
the upgrade before anything has changed.
"""

from __future__ import annotations

import contextlib
import os
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

WINDOWS = os.name == "nt"
# Marks a renamed file. It can only be deleted once the program using it has
# ended, so the next upgrade does that.
ASIDE = ".mneva-old-"


class FileInUseError(Exception):
    """A file that cannot even be renamed."""


def _is_in_use(path: Path) -> bool:
    try:
        with path.open("r+b"):
            return False
    except PermissionError:
        return True
    except FileNotFoundError:  # gone since the folder was listed
        return False


def files_in_use(*, libraries: bool) -> list[Path]:
    """mneva's launchers that are running, and with ``libraries`` also the
    loaded libraries of this environment. Empty except on Windows."""
    if not WINDOWS:
        return []
    found: list[Path] = []
    stale: list[Path] = []
    # The generated launchers set argv[0] to their own path without ".exe".
    argv0 = sys.argv[0]
    launcher = Path(argv0 if argv0.lower().endswith(".exe") else f"{argv0}.exe")
    if launcher.exists():
        found += launcher.parent.glob("mneva*.exe")
        stale += launcher.parent.glob(f"*{ASIDE}*")
    if libraries:
        # Not Scripts/: uv needs the environment's python.exe where it is.
        for path in (Path(sys.prefix) / "Lib" / "site-packages").rglob("*"):
            if ASIDE in path.name:
                stale.append(path)
            elif path.suffix in (".pyd", ".dll"):
                found.append(path)
    for path in stale:
        with contextlib.suppress(OSError):  # still in use: next time
            path.unlink()
    return [path for path in found if _is_in_use(path)]


@contextlib.contextmanager
def moved_aside(paths: Iterable[Path]) -> Iterator[None]:
    """Rename ``paths`` for the duration, then restore what was not replaced."""
    moved: list[tuple[Path, Path]] = []
    try:
        for path in paths:
            aside = path.with_name(f"{path.name}{ASIDE}{os.getpid()}")
            try:
                path.rename(aside)
            except OSError as e:
                raise FileInUseError(f"cannot move {path} ({e.strerror})") from e
            moved.append((path, aside))
        yield
    finally:
        for path, aside in moved:
            if not path.exists() and aside.exists():
                aside.rename(path)
