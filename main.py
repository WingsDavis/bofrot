"""Bofrot: a desktop buddy for Windows. Run with `python main.py`."""
from __future__ import annotations

import os
import sys

# numpy only does small audio jobs here: one maths thread saves memory.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication

from data.storage import app_dir


def main() -> int:
    if "--check" in sys.argv:              # building a release: is everything in the download?
        import selfcheck
        return selfcheck.run(sys.argv[sys.argv.index("--check") + 1])
    qapp = QApplication(sys.argv)
    qapp.setApplicationName("Bofrot")
    qapp.setQuitOnLastWindowClosed(False)  # hiding Bofrot must not quit

    lock = QLockFile(str(app_dir() / "bofrot.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        print("Bofrot is already running.")
        return 0

    from app import BofrotApp
    bofrot = BofrotApp(qapp)  # noqa: F841  (kept alive for the event loop)
    if "--do" in sys.argv:                 # python main.py --do "walk across the screen" "steal something"
        QTimer.singleShot(4000, lambda: bofrot.show(sys.argv[sys.argv.index("--do") + 1:]))
    code = qapp.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
