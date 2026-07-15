"""
Anime Watcher — entry point.

A minimal PySide6 desktop application that lets the user pick an anime folder,
scans it for .mkv episodes, detects season/episode numbers and matching .srt
subtitles, and displays everything as a clean vertical list of episode cards.

Run with:
    python main.py
"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Anime Watcher")

    window = MainWindow()
    window.show()

    # Prompt for a folder on startup, per the application flow spec.
    # Deferred slightly so the main window is visible behind the dialog.
    from PySide6.QtCore import QTimer

    QTimer.singleShot(0, window.prompt_for_folder)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
