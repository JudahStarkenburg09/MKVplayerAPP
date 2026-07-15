"""
Main application window.

Hosts the top control row (Autoplay / Autosubtitles checkboxes and a folder
selection button) and a scrollable, full-width list of episode rectangles.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config.config_loader import load_config
from models.episode import Episode
from player.video_player import VideoPlayer
from scanner.folder_scanner import scan_folder
from ui.episode_widget import EpisodeWidget
from ui.styles import WINDOW_STYLE


class MainWindow(QMainWindow):
    """The primary Anime Watcher window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Anime Watcher")
        self.resize(720, 640)
        self.setStyleSheet(WINDOW_STYLE)

        # Stored checkbox state for future features (no functionality yet).
        self.autoplay_enabled = False
        self.autosubtitles_enabled = False

        self._current_directory: str | None = None
        self._current_title: str | None = None
        self._current_episodes: list[Episode] = []

        # Load player configuration once, up front, so it's ready when the
        # user opens an episode. Kept on the window so future features (e.g.
        # settings UI) can read/update it.
        self.config = load_config()

        # Keep a reference to any open player window so it isn't garbage
        # collected while playing.
        self._player_window: VideoPlayer | None = None

        self._build_ui()

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Header.
        header = QLabel("Anime Watcher")
        header.setObjectName("Header")
        layout.addWidget(header)

        # Folder title (shown when a folder is loaded).
        self.folder_title = QLabel("")
        self.folder_title.setObjectName("FolderTitle")
        self.folder_title.hide()
        layout.addWidget(self.folder_title)

        # Top control row.
        layout.addLayout(self._build_top_section())

        # Status / hint line.
        self.status_label = QLabel("No folder selected.")
        self.status_label.setObjectName("SubHeader")
        layout.addWidget(self.status_label)

        # Scrollable episode list.
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(12)
        self.list_layout.addStretch(1)  # keeps items pinned to the top

        self.scroll_area.setWidget(self.list_container)
        layout.addWidget(self.scroll_area, stretch=1)

    def _build_top_section(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(16)

        self.autoplay_checkbox = QCheckBox("Autoplay")
        self.autoplay_checkbox.setChecked(False)
        self.autoplay_checkbox.stateChanged.connect(self._on_autoplay_changed)

        self.autosubtitles_checkbox = QCheckBox("Autosubtitles")
        self.autosubtitles_checkbox.setChecked(False)
        self.autosubtitles_checkbox.stateChanged.connect(
            self._on_autosubtitles_changed
        )

        row.addWidget(self.autoplay_checkbox)
        row.addWidget(self.autosubtitles_checkbox)
        row.addStretch(1)

        select_button = QPushButton("Select Folder")
        select_button.setObjectName("SelectFolderButton")
        select_button.setCursor(Qt.CursorShape.PointingHandCursor)
        select_button.clicked.connect(self.prompt_for_folder)
        row.addWidget(select_button)

        return row

    # --- Checkbox state (stored for future use) ------------------------------

    def _on_autoplay_changed(self, state: int) -> None:
        self.autoplay_enabled = self.autoplay_checkbox.isChecked()

    def _on_autosubtitles_changed(self, state: int) -> None:
        self.autosubtitles_enabled = self.autosubtitles_checkbox.isChecked()

    # --- Folder selection & scanning -----------------------------------------

    def prompt_for_folder(self) -> None:
        """Open a folder picker and, if a folder is chosen, scan it."""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Anime Folder",
            self._current_directory or "",
        )
        if directory:
            self.load_directory(directory)

    def load_directory(self, directory: str) -> None:
        """Scan `directory` and rebuild the episode list."""
        self._current_directory = directory
        episodes, title = scan_folder(directory)
        self._current_title = title
        self._current_episodes = episodes
        self._populate_list(episodes)

        # Show folder title if one was extracted.
        if title:
            self.folder_title.setText(title)
            self.folder_title.show()
        else:
            self.folder_title.hide()

        if not episodes:
            self.status_label.setText(
                f"No .mkv episodes found in: {directory}"
            )
        else:
            count = len(episodes)
            label = "episode" if count == 1 else "episodes"
            self.status_label.setText(f"{count} {label}  —  {directory}")

    def _populate_list(self, episodes) -> None:
        """Clear the current list and add a widget for each episode."""
        # Remove all existing episode widgets (but keep the trailing stretch).
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        # Insert new episode widgets before the stretch item.
        for index, episode in enumerate(episodes):
            widget = EpisodeWidget(episode, self._current_title)
            widget.clicked.connect(self.open_episode)
            self.list_layout.insertWidget(index, widget)

    # --- Playback ------------------------------------------------------------

    def open_episode(self, episode: Episode) -> None:
        """Launch the integrated video player for the clicked episode."""
        self._player_window = VideoPlayer(
            episode,
            self.config,
            episode_list=self._current_episodes,
            on_next_episode=self.open_episode,
        )
        self._player_window.show()
        # winId()-based embedding requires the widget to be shown first, so
        # start playback only after the window is realized.
        self._player_window.start()
