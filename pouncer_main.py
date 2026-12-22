"""Top-level launcher used as the PyInstaller entry point.

PyInstaller executes the entry script as a bare ``__main__`` module, so the
package-relative imports inside ``pouncer/__main__.py`` fail when that file is
used directly as the entry point. Importing it here (as ``pouncer.__main__``)
keeps the package context intact for frozen builds.
"""

from __future__ import annotations

import sys


def native_check():
    import os
    os.environ["POUNCER_ENGINE"] = "rust"
    try:
        from pouncer.native import NativeProcessor
        engine = NativeProcessor()
        wire = b"DX de S53M: 14020 TK0C CW"
        return 0 if (engine.process("smoke", "cluster", wire) == [wire]
                     and engine.snapshot()["parsed_spots"] == 1) else 1
    except Exception:
        return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-check"]:
        sys.exit(native_check())
    from pouncer.__main__ import main
    sys.exit(main())
