"""
Episode data model.

Represents a single anime episode file discovered on disk, along with any
metadata (season/episode numbers) parsed from its filename and any matching
subtitle files found in the same directory.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Episode:
    """A single anime episode.

    Attributes:
        filename: The bare file name (e.g. "Attack.on.Titan.S01E01.mkv").
        filepath: Absolute path to the episode file on disk.
        season: Parsed season number, or None if no S##E## pattern was found.
        episode: Parsed episode number, or None if no S##E## pattern was found.
        subtitle_files: List of absolute paths to matching .srt subtitle files.
    """

    filename: str
    filepath: str
    season: int | None = None
    episode: int | None = None
    subtitle_files: list[str] = field(default_factory=list)

    @property
    def has_episode_number(self) -> bool:
        """True when a valid S##E## pattern was detected in the filename."""
        return self.season is not None and self.episode is not None

    @property
    def has_subtitles(self) -> bool:
        """True when one or more matching subtitle files were found."""
        return len(self.subtitle_files) > 0

    @property
    def sort_key(self) -> tuple[int, int, str]:
        """Natural sort key: order by season, then episode.

        Files without a detected episode number are pushed to the end
        (using a large sentinel value) and then ordered alphabetically.
        """
        if self.has_episode_number:
            return (self.season, self.episode, self.filename.lower())
        # No detected number -> sort after everything else.
        return (10**9, 10**9, self.filename.lower())

    def display_name(self, common_title: str | None = None) -> str:
        """Generate a clean display name for the episode card.

        Removes:
        - File extension (.mkv)
        - Common title prefix (if provided)
        - S##E## pattern (shown separately as Season/Episode text)

        Args:
            common_title: The folder's common title prefix to remove. If None,
                         no title removal is performed.

        Returns:
            The cleaned display name.
        """
        name = self.filename

        # Remove .mkv extension.
        name = re.sub(r"\.mkv$", "", name, flags=re.IGNORECASE)

        # Remove common title prefix if provided.
        if common_title:
            # Escape special regex characters and match the title at the start.
            pattern = re.escape(common_title) + r"\s*[\s\-_]*"
            name = re.sub(pattern, "", name, flags=re.IGNORECASE).lstrip()

        # Remove S##E## pattern (it's shown separately).
        name = re.sub(r"S\d+E\d+\s*[\s\-_]*", "", name, flags=re.IGNORECASE).lstrip()

        # Clean up any leftover leading punctuation/spaces.
        name = name.lstrip(" -_").strip()

        return name if name else self.filename
