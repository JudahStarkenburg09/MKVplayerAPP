"""
Player state.

A single, centralized snapshot of everything the player cares about at runtime.
Keeping this in one dataclass (instead of scattered attributes across widgets)
makes it easy to read/update state consistently and to persist it later.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PlayerState:
    """Mutable runtime state for a single playback session.

    Times are in milliseconds, matching libVLC's get_time()/get_length().
    Delays are in milliseconds at this layer and converted to microseconds
    only when handed to libVLC.
    """

    current_time: int = 0          # current playback position (ms)
    duration: int = 0              # total media length (ms)
    volume: int = 100              # 0 - 100
    subtitle_delay: int = 0        # ms (positive = subtitles later)
    audio_delay: int = 0           # ms (positive = audio later)
    subtitle_x: int = 0            # horizontal subtitle anchor (px)
    subtitle_y: int = 0            # vertical subtitle anchor (px)
    fullscreen: bool = False
    is_playing: bool = False
    subtitles_enabled: bool = False  # track subtitle visibility
    last_subtitle_track: int = 0   # remember previously selected track for toggle
    subtitle_track_loaded: bool = False  # track if subtitles have been loaded into VLC

    @property
    def progress_fraction(self) -> float:
        """Playback progress in the 0.0 - 1.0 range (safe when duration=0)."""
        if self.duration <= 0:
            return 0.0
        return max(0.0, min(1.0, self.current_time / self.duration))
