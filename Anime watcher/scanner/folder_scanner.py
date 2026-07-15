"""
Folder scanner.

Scans a single directory (non-recursively) for .mkv episode files, parses their
season/episode numbers, matches subtitle files, and returns a naturally sorted
list of Episode objects.
"""

from __future__ import annotations

import os
import re

from models.episode import Episode
from scanner.subtitle_checker import find_matching_subtitles, parse_season_episode


def extract_common_title(episodes: list[Episode]) -> str | None:
    """Extract and clean a common prefix from all episode filenames.

    Steps:
        1. Remove .mkv extension from each filename.
        2. Find the longest common prefix (excluding S##E## patterns).
        3. Clean up special characters and extra spaces.
        4. Return the cleaned title or None if no common prefix exists.

    Args:
        episodes: List of Episode objects.

    Returns:
        The cleaned common title, or None if no common prefix is found or
        it would be too short to be meaningful (< 3 chars).
    """
    if not episodes:
        return None

    # Remove .mkv extension and extract the part before S##E##.
    cleaned_names: list[str] = []
    for ep in episodes:
        # Remove .mkv extension.
        name = ep.filename.replace(".mkv", "").replace(".MKV", "")

        # Extract everything before the first S##E## pattern.
        match = re.search(r"S\d+E\d+", name, re.IGNORECASE)
        if match:
            name = name[: match.start()].rstrip()

        # Remove common prefixes like [Group], (Sub), etc.
        name = re.sub(r"^\s*[\[\(].*?[\]\)]\s*", "", name).strip()
        cleaned_names.append(name)

    if not cleaned_names:
        return None

    # Find the longest common prefix.
    common = os.path.commonprefix(cleaned_names)

    if not common or len(common) < 3:
        return None

    # Strip trailing punctuation, spaces, and episode-like numbers (e.g., "- 0" from "- 01").
    common = re.sub(r"[\s\-_\.\,]+\d*$", "", common).strip()

    # Normalize: collapse extra spaces, convert special chars.
    # Keep alphanumeric, spaces, and common word separators.
    common = re.sub(r"[^a-zA-Z0-9\s\-]", "", common)
    common = re.sub(r"\s+", " ", common).strip()

    if len(common) < 3:
        return None

    return common


def scan_folder(directory: str) -> tuple[list[Episode], str | None]:
    """Scan a directory for .mkv episodes and extract a common folder title.

    Only files directly inside `directory` are considered; subfolders are
    ignored (no recursion).

    Args:
        directory: Absolute path to the anime folder to scan.

    Returns:
        A tuple of (naturally sorted episodes, common_title or None).
    """
    if not directory or not os.path.isdir(directory):
        return []

    # Collect direct children only (no recursion).
    try:
        entries = os.listdir(directory)
    except OSError:
        return []

    mkv_paths: list[str] = []
    srt_paths: list[str] = []

    for entry in entries:
        full_path = os.path.join(directory, entry)
        if not os.path.isfile(full_path):
            continue
        lower = entry.lower()
        if lower.endswith(".mkv"):
            mkv_paths.append(full_path)
        elif lower.endswith(".srt"):
            srt_paths.append(full_path)

    episodes: list[Episode] = []
    for mkv_path in mkv_paths:
        filename = os.path.basename(mkv_path)
        parsed = parse_season_episode(filename)

        if parsed is None:
            # File is still displayed, but with no detected number and
            # no subtitle matching.
            episodes.append(
                Episode(
                    filename=filename,
                    filepath=mkv_path,
                    season=None,
                    episode=None,
                    subtitle_files=[],
                )
            )
            continue

        season, episode_num = parsed
        subtitle_files = find_matching_subtitles(season, episode_num, srt_paths)
        episodes.append(
            Episode(
                filename=filename,
                filepath=mkv_path,
                season=season,
                episode=episode_num,
                subtitle_files=subtitle_files,
            )
        )

    # Natural sort: season, then episode; unknowns pushed to the end.
    episodes.sort(key=lambda ep: ep.sort_key)

    # Extract a common title from all episodes if one exists.
    title = extract_common_title(episodes)

    return episodes, title
