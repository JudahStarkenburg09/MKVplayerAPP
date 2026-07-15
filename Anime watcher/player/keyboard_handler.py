"""
Keyboard handler.

Centralizes all keyboard logic for the player and, crucially, intercepts keys
*before* VLC can act on them so we fully own the shortcut behavior.

Modifier "modes" are driven by physically holding a letter key:

    (none) : normal mode  -> arrows seek / change volume
    S held : subtitle-delay mode
    A held : audio-delay mode
    Ctrl held : episode navigation mode

While a mode key is held, the arrow keys are re-routed to that mode and must NOT
seek or change volume. Mode priority (if several are held) is Ctrl > S > A.
"""

from __future__ import annotations

from enum import Enum, auto

from PySide6.QtCore import Qt


class Mode(Enum):
    NORMAL = auto()
    SUBTITLE_DELAY = auto()
    AUDIO_DELAY = auto()
    EPISODE_NAVIGATION = auto()


class KeyboardHandler:
    """Translates raw Qt key events into player actions.

    The handler is intentionally free of Qt widget code beyond reading the
    events; it calls back into the owning player through a small, explicit
    interface (the methods invoked below), keeping it testable and modular.
    
    Uses a set of currently held keys to properly handle modal behaviors.
    """

    def __init__(self, player) -> None:
        # `player` is the VideoPlayer window; we call its high-level actions.
        self._player = player
        # Track all keys currently being held down.
        self._held_keys = set()

    # --- Mode resolution -----------------------------------------------------

    @property
    def mode(self) -> Mode:
        """Current active mode, honoring priority: Ctrl > S > A > Normal."""
        if Qt.Key.Key_Control in self._held_keys:
            return Mode.EPISODE_NAVIGATION
        if Qt.Key.Key_S in self._held_keys:
            return Mode.SUBTITLE_DELAY
        if Qt.Key.Key_A in self._held_keys:
            return Mode.AUDIO_DELAY
        return Mode.NORMAL

    # --- Event entry points --------------------------------------------------

    def handle_key_press(self, event) -> bool:
        """Process a key press, updating held keys and dispatching action."""
        if event.isAutoRepeat():
            return False

        key = event.key()
        
        # Global toggles (work in any mode, don't add to held_keys).
        if key == Qt.Key.Key_Space:
            self._player.toggle_pause()
            return True
        if key == Qt.Key.Key_C:
            self._player.toggle_subtitles()
            return True
        if key == Qt.Key.Key_F:
            self._player.toggle_fullscreen()
            return True
        if key == Qt.Key.Key_Escape:
            self._player.exit_fullscreen()
            return True

        # Add to held keys before processing modes.
        self._held_keys.add(key)

        # Mode keys (hold to enter adjustment mode).
        if key == Qt.Key.Key_S:
            self._player.show_mode_overlay("Adjusting Subtitle Delay\n\n+0 ms")
            return True
        if key == Qt.Key.Key_A:
            self._player.show_mode_overlay("Adjusting Audio Delay\n\n+0 ms")
            return True
        if key == Qt.Key.Key_Control:
            # Ctrl is a mode key but doesn't show initial overlay; overlay shows on arrow press.
            return True

        # Arrow keys are routed based on current mode.
        if key in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
        ):
            return self._handle_arrow(key)

        return False

    def handle_key_release(self, event) -> bool:
        """Process a key release, updating held keys and clearing mode state."""
        if event.isAutoRepeat():
            return False

        key = event.key()
        self._held_keys.discard(key)

        # When a mode key is released, hide the overlay and mode state changes.
        if key in (Qt.Key.Key_S, Qt.Key.Key_A, Qt.Key.Key_Control):
            self._player.hide_mode_overlay()
            return True
        
        return False

    # --- Arrow dispatch ------------------------------------------------------

    def _handle_arrow(self, key) -> bool:
        mode = self.mode

        if mode is Mode.SUBTITLE_DELAY:
            # Right = advance subtitles (+), Left = delay subtitles (-). Up/Down ignored.
            if key == Qt.Key.Key_Right:
                self._player.adjust_subtitle_delay(+1)
                self._update_delay_overlay("subtitle_delay")
            elif key == Qt.Key.Key_Left:
                self._player.adjust_subtitle_delay(-1)
                self._update_delay_overlay("subtitle_delay")
            return True

        if mode is Mode.AUDIO_DELAY:
            if key == Qt.Key.Key_Right:
                self._player.adjust_audio_delay(+1)
                self._update_delay_overlay("audio_delay")
            elif key == Qt.Key.Key_Left:
                self._player.adjust_audio_delay(-1)
                self._update_delay_overlay("audio_delay")
            return True

        if mode is Mode.EPISODE_NAVIGATION:
            # Ctrl+Right: next episode, Ctrl+Left: restart current episode.
            if key == Qt.Key.Key_Right:
                self._player.show_mode_overlay("Next Episode")
                self._player.skip_to_next_episode()
            elif key == Qt.Key.Key_Left:
                self._player.show_mode_overlay("Restarting Episode")
                self._player.restart_current_episode()
            return True

        # NORMAL mode: seek + volume.
        if key == Qt.Key.Key_Right:
            self._player.seek_relative(+1)
        elif key == Qt.Key.Key_Left:
            self._player.seek_relative(-1)
        elif key == Qt.Key.Key_Up:
            self._player.change_volume(+1)
        elif key == Qt.Key.Key_Down:
            self._player.change_volume(-1)
        return True

    def _update_delay_overlay(self, adjustment_type: str) -> None:
        """Update the overlay with the current delay value."""
        if adjustment_type == "subtitle_delay":
            value = self._player.state.subtitle_delay
            text = f"Adjusting Subtitle Delay\n\n{value:+d} ms"
        elif adjustment_type == "audio_delay":
            value = self._player.state.audio_delay
            text = f"Adjusting Audio Delay\n\n{value:+d} ms"
        else:
            return
        self._player.show_mode_overlay(text)
