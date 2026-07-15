"""
Configuration loader.

Loads `config/config.json` and exposes it as a typed, dot-accessible object so
the rest of the app never has to hardcode player behavior. String expressions
for the subtitle position (e.g. "screen_width / 2") are evaluated lazily once
the real screen dimensions are known.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass

# Absolute path to the config.json that sits next to this file.
_CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
_CONFIG_PATH = os.path.join(_CONFIG_DIR, "config.json")


# --- Typed configuration sections -------------------------------------------


@dataclass
class PlayerConfig:
    seek_seconds: int = 10
    volume_step: int = 5
    control_hide_delay: int = 3000  # milliseconds


@dataclass
class SubtitleConfig:
    # Raw expressions from JSON; resolved to pixels via resolve_position().
    x_expr: str = "screen_width / 2"
    y_expr: str = "screen_height - (screen_height / 5)"
    position_step: int = 20
    delay_step_ms: int = 10
    default_delay: int = 0


@dataclass
class AudioConfig:
    delay_step_ms: int = 10
    default_delay: int = 0


@dataclass
class VideoConfig:
    start_fullscreen: bool = False
    hardware_acceleration: bool = True


@dataclass
class AppConfig:
    player: PlayerConfig
    subtitle: SubtitleConfig
    audio: AudioConfig
    video: VideoConfig

    def resolve_subtitle_position(
        self, screen_width: int, screen_height: int
    ) -> tuple[int, int]:
        """Evaluate the subtitle x/y expressions against real screen size.

        Only `screen_width` and `screen_height` are exposed to the expression,
        so the config can be written naturally (e.g. "screen_height / 5")
        without granting access to arbitrary builtins.
        """
        namespace = {
            "screen_width": screen_width,
            "screen_height": screen_height,
            "__builtins__": {},  # no builtins -> safe arithmetic only
        }
        x = int(eval(self.subtitle.x_expr, namespace, {}))  # noqa: S307
        y = int(eval(self.subtitle.y_expr, namespace, {}))  # noqa: S307
        return x, y


# --- Loading -----------------------------------------------------------------


def load_config(path: str | None = None) -> AppConfig:
    """Load configuration from JSON, falling back to defaults on any problem.

    The app should never crash because of a missing or malformed config file,
    so we merge whatever is present on top of the dataclass defaults.
    """
    data: dict = {}
    target = path or _CONFIG_PATH
    try:
        with open(target, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (FileNotFoundError, json.JSONDecodeError):
        # Fall back to defaults if the file is missing or invalid.
        data = {}

    player_data = data.get("player", {})
    subtitle_data = data.get("subtitle", {})
    audio_data = data.get("audio", {})
    video_data = data.get("video", {})

    player = PlayerConfig(
        seek_seconds=player_data.get("seek_seconds", 10),
        volume_step=player_data.get("volume_step", 5),
        control_hide_delay=player_data.get("control_hide_delay", 3000),
    )
    subtitle = SubtitleConfig(
        x_expr=str(subtitle_data.get("x", "screen_width / 2")),
        y_expr=str(
            subtitle_data.get("y", "screen_height - (screen_height / 5)")
        ),
        position_step=subtitle_data.get("position_step", 20),
        delay_step_ms=subtitle_data.get("delay_step_ms", 10),
        default_delay=subtitle_data.get("default_delay", 0),
    )
    audio = AudioConfig(
        delay_step_ms=audio_data.get("delay_step_ms", 10),
        default_delay=audio_data.get("default_delay", 0),
    )
    video = VideoConfig(
        start_fullscreen=video_data.get("start_fullscreen", False),
        hardware_acceleration=video_data.get("hardware_acceleration", True),
    )

    return AppConfig(player=player, subtitle=subtitle, audio=audio, video=video)
