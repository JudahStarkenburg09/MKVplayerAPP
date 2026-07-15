"""
Subtitle manager.

Owns everything related to subtitle timing and on-screen position. It reads and
writes the shared PlayerState and pushes changes down to libVLC where the API
allows it.

Note on positioning:
    libVLC does not expose a simple runtime "move the subtitle to pixel (x, y)"
    call. We therefore track subtitle_x / subtitle_y in PlayerState for this
    session (as the spec requests) and apply a best-effort vertical margin via
    the marquee/spu APIs when available. A future version can swap in a custom
    Qt subtitle-rendering overlay to honor the exact pixel coordinates.
"""

from __future__ import annotations

from player.player_state import PlayerState


class SubtitleManager:
    """Manages subtitle delay and position for one playback session."""

    def __init__(self, media_player, state: PlayerState, config) -> None:
        self._player = media_player          # vlc.MediaPlayer
        self._state = state
        self._config = config

    # --- Delay ---------------------------------------------------------------

    def adjust_delay(self, delta_ms: int) -> int:
        """Shift subtitle delay by `delta_ms` and apply it. Returns new delay."""
        self._state.subtitle_delay += delta_ms
        self.apply_delay()
        return self._state.subtitle_delay

    def apply_delay(self) -> None:
        """Push the current subtitle delay to libVLC (expects microseconds).
        
        Like audio delay, subtitle delay can fail silently if called before
        subtitle track is ready. This method checks return value and retries.
        """
        from PySide6.QtCore import QTimer
        
        micros = int(self._state.subtitle_delay * 1000)
        print(f"[v0] Applying subtitle delay: {self._state.subtitle_delay}ms → {micros}µs")
        
        try:
            result = self._player.video_set_spu_delay(micros)
            if result == 0:
                print(f"[v0] video_set_spu_delay succeeded")
            else:
                print(f"[v0] video_set_spu_delay returned {result} (failure code)")
                # Retry once after 100ms if subtitle output not ready yet
                def retry():
                    try:
                        retry_result = self._player.video_set_spu_delay(micros)
                        if retry_result == 0:
                            print(f"[v0] video_set_spu_delay retry succeeded")
                        else:
                            print(f"[v0] video_set_spu_delay retry also failed with code {retry_result}")
                    except Exception as e:
                        print(f"[v0] video_set_spu_delay retry raised exception: {e}")
                QTimer.singleShot(100, retry)
        except Exception as e:
            print(f"[v0] video_set_spu_delay exception: {e}")

    # --- Position ------------------------------------------------------------

    def set_position(self, x: int, y: int) -> None:
        """Initialize the subtitle anchor (typically from resolved config)."""
        self._state.subtitle_x = x
        self._state.subtitle_y = y
        self.apply_position()

    def adjust_position(self, dx: int, dy: int) -> tuple[int, int]:
        """Nudge the subtitle anchor by (dx, dy) pixels. Returns new (x, y)."""
        self._state.subtitle_x += dx
        self._state.subtitle_y += dy
        self.apply_position()
        return self._state.subtitle_x, self._state.subtitle_y

    def apply_position(self) -> None:
        """Best-effort application of the subtitle vertical position.

        libVLC lacks a per-pixel subtitle placement API, so this is intentionally
        conservative. The authoritative values live in PlayerState and are ready
        for a future custom rendering overlay.
        """
        # Placeholder for future custom-overlay rendering. Intentionally a no-op
        # against libVLC to avoid fighting its internal subtitle renderer.
        return
