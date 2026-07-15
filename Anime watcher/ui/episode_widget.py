"""
Episode widget.

A large, full-width horizontal rectangle that displays a single episode's
filename and a small subtitle/metadata line. The background color reflects
whether subtitles are available, and the widget reacts to mouse hover by
darkening its background.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from models.episode import Episode
from ui.styles import (
    COLOR_NO_SUB_HOVER,
    COLOR_NO_SUB_NORMAL,
    COLOR_SUB_HOVER,
    COLOR_SUB_NORMAL,
    episode_style,
)


class EpisodeWidget(QFrame):
    """A single episode rectangle with hover-driven color changes."""

    # Emitted with this widget's Episode when the card is clicked.
    clicked = Signal(Episode)

    def __init__(
        self,
        episode: Episode,
        common_title: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.episode = episode
        self.common_title = common_title

        # Pick the color pair based on subtitle availability.
        if episode.has_subtitles:
            self._normal_color = COLOR_SUB_NORMAL
            self._hover_color = COLOR_SUB_HOVER
        else:
            self._normal_color = COLOR_NO_SUB_NORMAL
            self._hover_color = COLOR_NO_SUB_HOVER

        self.setObjectName("EpisodeCard")
        self.setMinimumHeight(72)
        # Full width horizontally, fixed-ish height vertically.
        self.setFrameShape(QFrame.Shape.NoFrame)
        # Signal that the whole card is clickable.
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._build_ui()
        self._apply_color(self._normal_color)

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 12)
        outer.setSpacing(12)

        text_column = QVBoxLayout()
        text_column.setSpacing(4)

        # Use the clean display name (removes extension, S##E##, common title).
        display_name = self.episode.display_name(self.common_title)
        title = QLabel(display_name)
        title.setObjectName("EpisodeTitle")
        title.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        text_column.addWidget(title)

        meta = QLabel(self._meta_text())
        meta.setObjectName("EpisodeMeta")
        text_column.addWidget(meta)

        outer.addLayout(text_column)
        outer.addStretch(1)

    def _meta_text(self) -> str:
        """Build the small secondary line describing episode/subtitle status."""
        parts: list[str] = []
        if self.episode.has_episode_number:
            parts.append(
                f"Season {self.episode.season} · Episode {self.episode.episode}"
            )
        else:
            parts.append("No episode number detected")

        if self.episode.has_subtitles:
            count = len(self.episode.subtitle_files)
            label = "subtitle" if count == 1 else "subtitles"
            parts.append(f"{count} {label} found")
        else:
            parts.append("No subtitles")

        return "   |   ".join(parts)

    # --- Color handling ------------------------------------------------------

    def _apply_color(self, background: str) -> None:
        self.setStyleSheet(episode_style(background))

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        self._apply_color(self._hover_color)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        self._apply_color(self._normal_color)
        super().leaveEvent(event)

    # --- Click handling ------------------------------------------------------

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        # Emit only for left-clicks released inside the widget bounds.
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit(self.episode)
        super().mouseReleaseEvent(event)
