"""
Custom overlay control bar.

A self-contained widget holding the three controls the spec asks for:
    - Pause / Play toggle
    - Seekable progress bar
    - Fullscreen toggle

The bar fades itself in and out (via a QGraphicsOpacityEffect + animation) and
exposes simple signals/callbacks so the player window stays in charge of the
actual playback behavior.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QPushButton,
    QSlider,
    QWidget,
)

from ui.styles import PLAYER_CONTROL_STYLE


class ControlBar(QWidget):
    """Bottom overlay bar with pause, progress, and fullscreen controls."""

    # Emitted with a 0.0 - 1.0 fraction when the user seeks via the slider.
    seek_requested = Signal(float)
    pause_toggled = Signal()
    fullscreen_toggled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ControlBar")
        self.setStyleSheet(PLAYER_CONTROL_STYLE)

        # Track whether the user is actively dragging the slider so periodic
        # position updates don't fight the drag.
        self._user_scrubbing = False

        self._build_ui()
        self._setup_fade()

    # --- UI ------------------------------------------------------------------

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(14)

        self.pause_button = QPushButton("Pause")
        self.pause_button.setObjectName("PlayerButton")
        self.pause_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_button.clicked.connect(self.pause_toggled.emit)
        layout.addWidget(self.pause_button)

        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setObjectName("ProgressSlider")
        self.progress.setRange(0, 1000)  # fine-grained fractional seeking
        self.progress.setValue(0)
        self.progress.sliderPressed.connect(self._on_scrub_start)
        self.progress.sliderReleased.connect(self._on_scrub_end)
        # Allow click-to-seek anywhere on the groove.
        self.progress.sliderMoved.connect(self._on_slider_moved)
        layout.addWidget(self.progress, stretch=1)

        self.fullscreen_button = QPushButton("Fullscreen")
        self.fullscreen_button.setObjectName("PlayerButton")
        self.fullscreen_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.fullscreen_button.clicked.connect(self.fullscreen_toggled.emit)
        layout.addWidget(self.fullscreen_button)

    def _setup_fade(self) -> None:
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity)

        # 500ms fade for smoother transitions (was 350ms).
        self._fade = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade.setDuration(500)
        self._fade.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._fade.finished.connect(self._on_fade_finished)
        self._target_opacity = 1.0

    # --- Public API used by the player ---------------------------------------

    def set_paused_label(self, paused: bool) -> None:
        """Reflect the current play/pause state on the button."""
        self.pause_button.setText("Play" if paused else "Pause")

    def set_progress(self, fraction: float, current: int, duration: int) -> None:
        """Update the progress bar with fraction (0.0-1.0) and time labels."""
        self.set_progress_fraction(fraction)

    def set_progress_fraction(self, fraction: float) -> None:
        """Move the slider to `fraction` (0.0-1.0) unless the user is scrubbing."""
        if self._user_scrubbing:
            return
        self.progress.blockSignals(True)
        self.progress.setValue(int(fraction * 1000))
        self.progress.blockSignals(False)

    def fade_in(self) -> None:
        """Fade in the entire control bar (including background)."""
        print("[Controls] fade_in() called")
        self._animate_to(1.0)

    def fade_out(self) -> None:
        """Fade out the entire control bar (including background)."""
        print("[Controls] fade_out() called")
        self._animate_to(0.0)

    # --- Internal ------------------------------------------------------------

    def _animate_to(self, target: float) -> None:
        current_opacity = self._opacity.opacity()
        print(f"[Controls] _animate_to({target}) - current opacity: {current_opacity}")
        self._fade.stop()
        self._fade.setStartValue(current_opacity)
        self._fade.setEndValue(target)
        self._target_opacity = target
        
        # Before animating in, ensure widget is visible and on top
        print(f"[Controls] Pre-animation state: visible={self.isVisible()}, opacity={self._opacity.opacity()}")
        self.show()  # Ensure widget is shown
        self.raise_()  # Bring above any overlapping widgets (e.g., VLC video)
        print(f"[Controls] Post-raise state: visible={self.isVisible()}")
        
        self._fade.start()
        print(f"[Controls] Animation started (target: {target})")
    
    def _on_fade_finished(self) -> None:
        """Hide the widget when fade-out completes."""
        print(f"[Controls] _on_fade_finished() - target opacity was: {self._target_opacity}")
        if self._target_opacity == 0.0:
            print("[Controls] Hiding widget")
            self.hide()

    def _on_scrub_start(self) -> None:
        self._user_scrubbing = True

    def _on_scrub_end(self) -> None:
        self._user_scrubbing = False
        self.seek_requested.emit(self.progress.value() / 1000.0)

    def _on_slider_moved(self, value: int) -> None:
        # Live seek while dragging for responsive feedback.
        self.seek_requested.emit(value / 1000.0)
