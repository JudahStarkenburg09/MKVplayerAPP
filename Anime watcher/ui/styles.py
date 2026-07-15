"""
Centralized styling constants and helpers.

All colors and reusable stylesheet snippets live here so the look and feel can
be tweaked in one place and future features can reuse the same palette.
"""

from __future__ import annotations

# --- Core palette -----------------------------------------------------------

# Window / general chrome.
COLOR_WINDOW_BG = "#1e1f26"
COLOR_TEXT_PRIMARY = "#ffffff"
COLOR_TEXT_MUTED = "#b8b8c0"

# Episode without subtitles (light gray).
COLOR_NO_SUB_NORMAL = "#9aa0a6"
COLOR_NO_SUB_HOVER = "#6c7075"  # darker gray

# Episode with subtitles (light blue).
COLOR_SUB_NORMAL = "#5aa9e6"
COLOR_SUB_HOVER = "#2f7fc4"  # darker blue

# --- Reusable stylesheets ----------------------------------------------------

WINDOW_STYLE = f"""
QMainWindow, QWidget#RootWidget {{
    background-color: {COLOR_WINDOW_BG};
}}
QLabel#Header {{
    color: {COLOR_TEXT_PRIMARY};
    font-size: 22px;
    font-weight: bold;
}}
QLabel#FolderTitle {{
    color: {COLOR_SUB_NORMAL};
    font-size: 18px;
    font-weight: 600;
    padding: 2px 0px;
}}
QLabel#SubHeader {{
    color: {COLOR_TEXT_MUTED};
    font-size: 13px;
}}
QCheckBox {{
    color: {COLOR_TEXT_PRIMARY};
    font-size: 14px;
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
}}
QPushButton#SelectFolderButton {{
    background-color: {COLOR_SUB_NORMAL};
    color: {COLOR_TEXT_PRIMARY};
    font-size: 14px;
    font-weight: bold;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
}}
QPushButton#SelectFolderButton:hover {{
    background-color: {COLOR_SUB_HOVER};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
"""


# --- Player styling ----------------------------------------------------------

# Semi-transparent dark bar so video stays visible behind the controls.
COLOR_CONTROL_BG = "rgba(20, 21, 26, 210)"
COLOR_VIDEO_BG = "#000000"

PLAYER_WINDOW_STYLE = f"""
QMainWindow, QWidget#PlayerRoot {{
    background-color: {COLOR_VIDEO_BG};
}}
QFrame#VideoFrame {{
    background-color: {COLOR_VIDEO_BG};
}}
QLabel#ModeOverlay {{
    color: {COLOR_TEXT_PRIMARY};
    background-color: rgba(20, 21, 26, 200);
    font-size: 14px;
    font-weight: bold;
    border-radius: 6px;
    padding: 6px 12px;
}}
QLabel#FeedbackOverlay {{
    color: {COLOR_TEXT_PRIMARY};
    background-color: rgba(20, 21, 26, 200);
    font-size: 15px;
    font-weight: bold;
    border-radius: 6px;
    padding: 8px 16px;
}}
"""

PLAYER_CONTROL_STYLE = f"""
QWidget#ControlBar {{
    background-color: {COLOR_CONTROL_BG};
    border-radius: 10px;
}}
QPushButton#PlayerButton {{
    background-color: {COLOR_SUB_NORMAL};
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
    font-weight: bold;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    min-width: 84px;
}}
QPushButton#PlayerButton:hover {{
    background-color: {COLOR_SUB_HOVER};
}}
QSlider#ProgressSlider::groove:horizontal {{
    height: 6px;
    background: {COLOR_NO_SUB_HOVER};
    border-radius: 3px;
}}
QSlider#ProgressSlider::sub-page:horizontal {{
    background: {COLOR_SUB_NORMAL};
    border-radius: 3px;
}}
QSlider#ProgressSlider::handle:horizontal {{
    background: {COLOR_TEXT_PRIMARY};
    width: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}
"""


def episode_style(background: str) -> str:
    """Return the stylesheet for an episode rectangle with a given background.

    Text is always white and bold, per the design spec.
    """
    return f"""
    QFrame#EpisodeCard {{
        background-color: {background};
        border-radius: 8px;
    }}
    QLabel#EpisodeTitle {{
        color: {COLOR_TEXT_PRIMARY};
        font-size: 15px;
        font-weight: bold;
        background: transparent;
    }}
    QLabel#EpisodeMeta {{
        color: {COLOR_TEXT_PRIMARY};
        font-size: 12px;
        font-weight: bold;
        background: transparent;
    }}
    """
