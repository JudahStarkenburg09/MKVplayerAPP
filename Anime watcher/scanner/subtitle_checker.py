"""
Subtitle detection.

Given a season/episode number and a list of subtitle files that live in the
same directory as an episode, determine which subtitle files match by looking
for the same S##E## token.
"""

from __future__ import annotations

import re

# Pattern used both for episodes and subtitles: S<number>E<number>.
# Case-insensitive so "s01e05" matches too.
SxxExx_PATTERN = re.compile(r"S(\d+)E(\d+)", re.IGNORECASE)


def parse_season_episode(name: str) -> tuple[int, int] | None:
    """Extract (season, episode) from a filename, or None if not present.

    Example:
        "Attack.on.Titan.S01E05.1080p.mkv" -> (1, 5)
    """
    match = SxxExx_PATTERN.search(name)
    if not match:
        return None
    season = int(match.group(1))
    episode = int(match.group(2))
    return season, episode


def find_matching_subtitles(
    season: int,
    episode: int,
    subtitle_paths: list[str],
) -> list[str]:
    """Return subtitle paths whose filename contains the same S##E##.

    Args:
        season: Season number of the episode.
        episode: Episode number of the episode.
        subtitle_paths: Absolute paths of all .srt files in the directory.

    Returns:
        A list of subtitle paths that share the same season/episode numbers.
        Multiple matches are allowed.
    """
    import os

    matches: list[str] = []
    for sub_path in subtitle_paths:
        sub_name = os.path.basename(sub_path)
        parsed = parse_season_episode(sub_name)
        if parsed is None:
            continue
        sub_season, sub_episode = parsed
        if sub_season == season and sub_episode == episode:
            matches.append(sub_path)
    return matches
