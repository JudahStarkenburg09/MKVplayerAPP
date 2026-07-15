"""
Video player window.

The heart of the player layer. It:
    * embeds a libVLC media player inside a PySide6 frame,
    * hosts the custom overlay control bar and the two text overlays,
    * routes keyboard input through KeyboardHandler,
    * delegates subtitle timing/position to SubtitleManager,
    * keeps everything reflected in a single PlayerState.

VLC is deliberately limited to decoding + rendering + audio + basic subtitles;
all layout, buttons, shortcuts, overlays and behavior live in this app.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QLabel, QMainWindow, QVBoxLayout, QWidget

from config.config_loader import AppConfig
from models.episode import Episode
from player.controls import ControlBar
from player.keyboard_handler import KeyboardHandler
from player.player_state import PlayerState
from player.subtitle_manager import SubtitleManager
from ui.styles import PLAYER_WINDOW_STYLE


class VideoPlayer(QMainWindow):
    """A dedicated, custom anime player window for a single episode."""

    def __init__(
        self,
        episode: Episode,
        config: AppConfig,
        episode_list: list[Episode] | None = None,
        on_next_episode=None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.episode = episode
        self.config = config
        self.episode_list = episode_list or []
        self.on_next_episode = on_next_episode

        self.setWindowTitle(f"Anime Watcher — {episode.filename}")
        self.resize(1280, 720)
        self.setStyleSheet(PLAYER_WINDOW_STYLE)

        # --- Core state ------------------------------------------------------
        self.state = PlayerState()
        self.state.volume = 100
        self.state.subtitle_delay = config.subtitle.default_delay
        self.state.audio_delay = config.audio.default_delay
        self.state.subtitles_enabled = False  # Track subtitle visibility
        self.state.last_subtitle_track = 0  # Remember which track was enabled

        # --- libVLC (lazy import to allow app to start without VLC installed) --
        try:
            import vlc
        except ImportError:
            raise ImportError(
                "VLC libraries not found. Please install VLC media player:\n"
                "  Windows: https://www.videolan.org/vlc/download-windows.html\n"
                "  macOS:   brew install vlc\n"
                "  Linux:   sudo apt install vlc (Ubuntu) or dnf install vlc (Fedora)"
            ) from None

        self._vlc_instance = vlc.Instance(self._vlc_args())
        self.media_player = self._vlc_instance.media_player_new()

        # --- Collaborators ---------------------------------------------------
        self.subtitles = SubtitleManager(self.media_player, self.state, config)
        self.keyboard = KeyboardHandler(self)

        # --- UI --------------------------------------------------------------
        self._build_ui()
        self._resolve_subtitle_position()
        self._wire_controls()
        self._setup_timers()

        # Make sure the window receives key events immediately.
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # --- VLC setup -----------------------------------------------------------

    def _vlc_args(self) -> list[str]:
        """Build libVLC startup args from config (e.g. hardware decoding)."""
        args = ["--no-xlib"] if sys.platform.startswith("linux") else []
        if self.config.video.hardware_acceleration:
            args.append("--avcodec-hw=any")
        else:
            args.append("--avcodec-hw=none")
        # Disable VLC's built-in hotkeys so arrow keys reach our keyboard handler.
        args.append("--no-keyboard-events")
        return args

    def _embed_video(self) -> None:
        """Attach libVLC's output to the native window handle of the frame.

        The correct call differs per platform; winId() gives us the handle.
        """
        handle = int(self.video_frame.winId())
        if sys.platform.startswith("linux"):
            self.media_player.set_xwindow(handle)
        elif sys.platform == "win32":
            self.media_player.set_hwnd(handle)
        elif sys.platform == "darwin":
            self.media_player.set_nsobject(handle)

    # --- UI construction -----------------------------------------------------

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("PlayerRoot")
        root.setMouseTracking(True)
        self.setCentralWidget(root)

        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)

        # Video surface. VLC renders directly into this frame.
        self.video_frame = QFrame()
        self.video_frame.setObjectName("VideoFrame")
        self.video_frame.setMouseTracking(True)
        # Install event filter to capture mouse events from the VLC widget.
        self.video_frame.installEventFilter(self)
        layout.addWidget(self.video_frame)

        # Overlays and controls are children of root so they float over video.
        root.setMouseTracking(True)  # Enable mouse tracking to detect movement
        self.control_bar = ControlBar(root)
        self.control_bar.setMouseTracking(True)

        # Top-right: which adjustment mode is active (S/A/P).
        self.mode_overlay = QLabel("", root)
        self.mode_overlay.setObjectName("ModeOverlay")
        self.mode_overlay.hide()

        # Bottom-center: transient value feedback (delay/position/seek).
        self.feedback_overlay = QLabel("", root)
        self.feedback_overlay.setObjectName("FeedbackOverlay")
        self.feedback_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feedback_overlay.hide()
        
        # Seek feedback timer (0.5 seconds).
        self._seek_timer = QTimer()
        self._seek_timer.setSingleShot(True)
        self._seek_timer.timeout.connect(self.feedback_overlay.hide)

    def _resolve_subtitle_position(self) -> None:
        """Seed subtitle_x / subtitle_y from config using the real screen size."""
        screen = QGuiApplication.primaryScreen()
        geo = screen.size() if screen else None
        width = geo.width() if geo else 1920
        height = geo.height() if geo else 1080
        x, y = self.config.resolve_subtitle_position(width, height)
        self.subtitles.set_position(x, y)

    def _wire_controls(self) -> None:
        self.control_bar.pause_toggled.connect(self.toggle_pause)
        self.control_bar.fullscreen_toggled.connect(self.toggle_fullscreen)
        self.control_bar.seek_requested.connect(self.seek_to_fraction)

    def _setup_timers(self) -> None:
        # Periodic playback position / state refresh.
        self._tick = QTimer(self)
        self._tick.setInterval(250)
        self._tick.timeout.connect(self._update_progress)

        # Auto-hide for the control bar after the configured idle delay.
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(self.config.player.control_hide_delay)
        self._hide_timer.timeout.connect(self._hide_controls)

        # Auto-dismiss for the transient bottom feedback text.
        self._feedback_timer = QTimer(self)
        self._feedback_timer.setSingleShot(True)
        self._feedback_timer.setInterval(1200)
        self._feedback_timer.timeout.connect(self.feedback_overlay.hide)

    # --- Playback lifecycle --------------------------------------------------

    def start(self) -> None:
        """Load the episode media and begin playback."""
        media = self._vlc_instance.media_new(self.episode.filepath)
        self.media_player.set_media(media)

        # winId() is only valid once the widget is shown, so embed here.
        self._embed_video()

        self.media_player.play()
        self.media_player.audio_set_volume(self.state.volume)
        self.state.is_playing = True

        # Load and enable subtitles if autosubtitles is on or if we have a file.
        # Defer subtitle loading to allow media to be fully ready first (avoids "seek failed" error).
        if self.episode.has_subtitles:
            QTimer.singleShot(500, self._load_subtitles)  # Wait 500ms before loading
            # Auto-enable subtitles if the episode has them.
            self.state.subtitles_enabled = True

        # Apply any configured default delays once media is loaded.
        self.subtitles.apply_delay()
        self._apply_audio_delay()

        self._tick.start()
        self._show_controls()

        if self.config.video.start_fullscreen:
            self.enter_fullscreen()

    # --- Actions invoked by keyboard/controls --------------------------------

    def toggle_pause(self) -> None:
        self.media_player.pause()  # libVLC pause() toggles play/pause
        self.state.is_playing = not self.state.is_playing
        self.control_bar.set_paused_label(paused=not self.state.is_playing)

    def seek_relative(self, direction: int) -> None:
        """Seek by direction * seek_seconds (direction is +1 / -1) and show feedback."""
        step_ms = self.config.player.seek_seconds * 1000 * direction
        target = max(0, self.media_player.get_time() + step_ms)
        self.media_player.set_time(int(target))
        
        # Show seek feedback overlay for 0.5 seconds.
        seek_seconds = self.config.player.seek_seconds * direction
        self.feedback_overlay.setText(f"{seek_seconds:+d}s")
        self.feedback_overlay.adjustSize()
        self._reposition_overlays()
        self.feedback_overlay.show()
        self._seek_timer.start(500)  # 0.5 seconds

    def seek_to_fraction(self, fraction: float) -> None:
        """Seek to an absolute 0.0-1.0 position (from the progress slider)."""
        self.media_player.set_position(max(0.0, min(1.0, fraction)))

    def change_volume(self, direction: int) -> None:
        step = self.config.player.volume_step * direction
        self.state.volume = max(0, min(100, self.state.volume + step))
        self.media_player.audio_set_volume(self.state.volume)
        self._show_feedback(f"Volume: {self.state.volume}%")

    def toggle_subtitles(self) -> None:
        """Toggle subtitle display on/off, without reloading the subtitle file.
        
        Subtitles are loaded once on media open. This method only toggles
        between disabled (-1) and the remembered track ID.
        """
        self.state.subtitles_enabled = not self.state.subtitles_enabled
        if self.state.subtitles_enabled:
            # Restore the previously selected track (if any).
            if self.state.last_subtitle_track >= 0:
                try:
                    self.media_player.video_set_spu(self.state.last_subtitle_track)
                except Exception:
                    pass
            self._show_feedback("Subtitles: ON")
        else:
            # Remember current track before disabling (but don't reload on next toggle).
            try:
                current_track = self.media_player.video_get_spu()
                if current_track >= 0:
                    self.state.last_subtitle_track = current_track
            except Exception:
                pass
            # Disable all subtitle tracks.
            try:
                self.media_player.video_set_spu(-1)
            except Exception:
                pass
            self._show_feedback("Subtitles: OFF")

    def _load_subtitles(self) -> None:
        """Load matching subtitle file following a detailed, transparent sequence.
        
        Step 1: Check if episode has subtitles
        Step 2: Extract season/episode number (S##E## format)
        Step 3: Search anime directory recursively for matching .srt files
        Step 4: Load matched subtitle to VLC
        """
        import os
        from pathlib import Path
        
        # Step 1: Check if episode reports having subtitles
        print("[Subtitles] Episode selected")
        print(f"[Subtitles] Episode card reports: {len(self.episode.subtitle_files)} subtitle(s)")
        
        if len(self.episode.subtitle_files) == 0:
            print("[Subtitles] No subtitles available.")
            return
        
        # Step 2: Extract season/episode number
        if not self.episode.has_episode_number:
            print("[Subtitles] Episode has no S##E## pattern - cannot search for subtitles")
            return
        
        season_str = f"S{self.episode.season:02d}E{self.episode.episode:02d}"
        print(f"[Subtitles] Looking for subtitle matching: {season_str}")
        
        # Step 3: Search the anime directory recursively for *.srt files matching S##E##
        episode_dir = os.path.dirname(self.episode.filepath)
        matching_subtitles: list[str] = []
        
        try:
            for root, dirs, files in os.walk(episode_dir):
                for file in files:
                    if file.lower().endswith(".srt"):
                        if season_str.lower() in file.lower():
                            full_path = os.path.join(root, file)
                            matching_subtitles.append(full_path)
                            print(f"[Subtitles] Candidate:")
                            print(f"  {file}")
        except Exception as e:
            print(f"[Subtitles] Error searching directory: {e}")
            return
        
        # Analyze results
        if len(matching_subtitles) == 0:
            print("[Subtitles] No matching subtitle found.")
            return
        elif len(matching_subtitles) == 1:
            selected_subtitle = matching_subtitles[0]
            print(f"[Subtitles] Selected subtitle:")
            print(f"  {os.path.basename(selected_subtitle)}")
        else:
            print(f"[Subtitles] Found {len(matching_subtitles)} matching subtitles.")
            print("[Subtitles] Using the first match:")
            selected_subtitle = matching_subtitles[0]
            print(f"  {os.path.basename(selected_subtitle)}")
        
        # Step 4: Load the selected subtitle file to VLC
        print(f"[Subtitles] Loading:")
        print(f"  {selected_subtitle}")
        
        try:
            result = self.media_player.add_slave(1, selected_subtitle, True)
            print(f"[Subtitles] add_slave returned: {result}")
        except Exception as e:
            print(f"[Subtitles] add_slave failed: {e}")
            return
        
        # Sometimes tracks aren't immediately available after add_slave
        # Schedule a retry after a short delay if selection fails
        from PySide6.QtCore import QTimer
        
        # Enumerate subtitle tracks VLC reports and select the first valid track
        def try_select_subtitle_track():
            try:
                current_track_id = self.media_player.video_get_spu()
                num_tracks = self.media_player.video_get_spu_count()
                print(f"[Subtitles] VLC reports {num_tracks} subtitle track(s)")
                print(f"[Subtitles] Current subtitle track: {current_track_id}")
                
                # Enumerate all tracks with their descriptions
                first_valid_track = -1
                for i in range(max(0, num_tracks)):
                    try:
                        # Get track description (name/language)
                        desc = self.media_player.video_get_spu_description(i)
                        print(f"  Track {i} - {desc}")
                        # Find the first non-disabled track
                        if first_valid_track == -1 and i > 0:  # Skip track 0 which is often "Disable"
                            first_valid_track = i
                    except Exception:
                        print(f"  Track {i}")
                
                # If no subtitles are currently selected, select the first valid track
                if current_track_id == -1 and first_valid_track >= 0:
                    print(f"[Subtitles] Selecting Track {first_valid_track}...")
                    result = self.media_player.video_set_spu(first_valid_track)
                    print(f"[Subtitles] video_set_spu returned: {result}")
                    new_track = self.media_player.video_get_spu()
                    print(f"[Subtitles] Current subtitle track after selection: {new_track}")
                    if new_track >= 0:
                        self.state.last_subtitle_track = new_track
                        self.state.subtitle_track_loaded = True
                        return True
                    else:
                        # Selection may have failed; will retry later
                        return False
                elif current_track_id >= 0:
                    self.state.last_subtitle_track = current_track_id
                    self.state.subtitle_track_loaded = True
                    return True
                else:
                    return False
            except Exception as e:
                print(f"[Subtitles] Error querying/selecting VLC tracks: {e}")
                return False
        
        # Try to select subtitle track; if it fails, retry after 200ms
        if not try_select_subtitle_track():
            print("[Subtitles] Track selection failed or not yet available; retrying in 200ms...")
            def retry_select():
                print("[Subtitles] Retrying subtitle track selection...")
                try_select_subtitle_track()
            QTimer.singleShot(200, retry_select)

    def _path_to_file_url(self, path: str) -> str:
        """Convert a file system path to a file:// URL compatible with VLC.
        
        On Windows, converts 'C:\\path\\to\\file.srt' to 'file:///C:/path/to/file.srt'.
        On Unix, converts '/path/to/file.srt' to 'file:///path/to/file.srt'.
        """
        import urllib.parse
        # Normalize to forward slashes for URL.
        normalized = path.replace("\\", "/")
        # URL-encode the path.
        encoded = urllib.parse.quote(normalized, safe="/:")
        # Ensure it starts with file:///.
        if normalized.startswith("/"):
            # Unix path.
            return f"file://{encoded}"
        else:
            # Windows path (e.g., C:/...).
            return f"file:///{encoded}"

    def adjust_subtitle_delay(self, direction: int) -> None:
        delta = self.config.subtitle.delay_step_ms * direction
        new_delay = self.subtitles.adjust_delay(delta)
        # Feedback is now shown via overlay in keyboard handler

    def adjust_audio_delay(self, direction: int) -> None:
        delta = self.config.audio.delay_step_ms * direction
        self.state.audio_delay += delta
        self._apply_audio_delay()
        # Feedback is now shown via overlay in keyboard handler

    # --- Overlay display  ------------------------------------------------

    def show_mode_overlay(self, text: str) -> None:
        """Show the mode indicator (adjustment overlays for A/S modes)."""
        self.mode_overlay.setText(text)
        self.mode_overlay.adjustSize()
        self._reposition_overlays()
        self.mode_overlay.show()
        self.mode_overlay.raise_()

    def hide_mode_overlay(self) -> None:
        """Hide the mode indicator when a mode key is released."""
        self.mode_overlay.hide()

    def _show_feedback(self, text: str) -> None:
        """Show transient bottom-center feedback that auto-dismisses."""
        self.feedback_overlay.setText(text)
        self.feedback_overlay.adjustSize()
        self._reposition_overlays()
        self.feedback_overlay.show()
        self.feedback_overlay.raise_()
        self._feedback_timer.start()

    # --- Control-bar visibility ------------------------------------------

    def _show_controls(self) -> None:
        """Show control bar and restart the hide countdown."""
        print("[Player] _show_controls() called")
        self._hide_timer.stop()
        self.control_bar.fade_in()
        # Only start the timer if we're actively playing.
        if self.state.is_playing:
            print(f"[Player] Starting hide timer ({self.config.player.control_hide_delay}ms)")
            self._hide_timer.start()
        else:
            print("[Player] Not playing - timer not started")

    def _hide_controls(self) -> None:
        """Hide control bar (but not while paused)."""
        print("[Player] _hide_controls() called")
        if not self.state.is_playing:
            print("[Player] Not playing - not hiding controls")
            return
        print("[Player] Hiding controls via fade_out()")
        self.control_bar.fade_out()

    def _update_progress(self) -> None:
        """Update the control bar's progress display based on current playback position."""
        if self.media_player.get_media() is None:
            return

        duration = self.media_player.get_length()
        current = self.media_player.get_time()

        if duration > 0:
            fraction = current / duration
            self.control_bar.set_progress(fraction, current, duration)

    def _apply_audio_delay(self) -> None:
        """Push audio delay to libVLC (microseconds).
        
        Audio delay can fail silently if called before audio output is ready.
        This method checks return value and retries if needed.
        """
        delay_us = int(self.state.audio_delay * 1000)  # Convert ms to microseconds
        print(f"[v0] Applying audio delay: {self.state.audio_delay}ms → {delay_us}µs")
        
        try:
            result = self.media_player.audio_set_delay(delay_us)
            if result == 0:
                print(f"[v0] audio_set_delay succeeded")
            else:
                print(f"[v0] audio_set_delay returned {result} (failure code)")
                # Retry once after 100ms if audio output not ready yet
                def retry():
                    try:
                        retry_result = self.media_player.audio_set_delay(delay_us)
                        if retry_result == 0:
                            print(f"[v0] audio_set_delay retry succeeded")
                        else:
                            print(f"[v0] audio_set_delay retry also failed with code {retry_result}")
                    except Exception as e:
                        print(f"[v0] audio_set_delay retry raised exception: {e}")
                QTimer.singleShot(100, retry)
        except Exception as e:
            print(f"[v0] audio_set_delay exception: {e}")

    # --- Fullscreen ----------------------------------------------------------

    def toggle_fullscreen(self) -> None:
        if self.state.fullscreen:
            self.exit_fullscreen()
        else:
            self.enter_fullscreen()

    def enter_fullscreen(self) -> None:
        self.state.fullscreen = True
        self.showFullScreen()

    def exit_fullscreen(self) -> None:
        self.state.fullscreen = False
        self.showNormal()
        self.control_bar.show()
        self._show_controls()

    # --- Episode navigation --------------------------------------------------

    def skip_to_next_episode(self) -> None:
        """Skip to the next episode in the list (Ctrl+Right)."""
        if not self.episode_list:
            self._show_feedback("No next episode")
            return

        try:
            current_index = self.episode_list.index(self.episode)
            if current_index + 1 < len(self.episode_list):
                next_ep = self.episode_list[current_index + 1]
                if self.on_next_episode:
                    # Use a timer to defer the callback and close, avoiding UI freeze.
                    # This allows the keyboard event to finish processing first.
                    def _transition():
                        self.on_next_episode(next_ep)
                        self.close()
                    QTimer.singleShot(100, _transition)
            else:
                self._show_feedback("No next episode")
        except ValueError:
            self._show_feedback("Current episode not in list")

    def restart_current_episode(self) -> None:
        """Restart the current episode from the beginning (Ctrl+Left)."""
        self.media_player.set_time(0)
        self._show_feedback("Restarting episode...")

    def keyPressEvent(self, event) -> None:  # noqa: N802
        """Route key press events to the keyboard handler."""
        if not event.isAutoRepeat():
            if self.keyboard.handle_key_press(event):
                event.accept()
                return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802
        """Route key release events to the keyboard handler."""
        if not event.isAutoRepeat():
            if self.keyboard.handle_key_release(event):
                event.accept()
                return
        super().keyReleaseEvent(event)

    def eventFilter(self, obj, event):  # noqa: N802
        """Intercept mouse events from the video frame to show/hide controls."""
        from PySide6.QtCore import QEvent
        
        if obj is self.video_frame:
            event_type = event.type()
            if event_type == QEvent.Type.MouseMove:
                print("[Mouse] MouseMove detected on video_frame")
                # Reset the hide timer whenever the mouse moves.
                self._hide_timer.stop()
                self.control_bar.fade_in()
                # Only start the hide timer if we're actively playing.
                if self.state.is_playing:
                    self._hide_timer.start()
                return False  # Allow event to propagate
            elif event_type in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
                print(f"[Mouse] {event_type} detected on video_frame")
        
        return super().eventFilter(obj, event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        """Show all controls together and restart hide timer on cursor movement."""
        print("[Mouse] mouseMoveEvent called on VideoPlayer window")
        # Reset the hide timer whenever the mouse moves.
        self._hide_timer.stop()
        self.control_bar.fade_in()
        # Only start the hide timer if we're actively playing.
        if self.state.is_playing:
            self._hide_timer.start()
        super().mouseMoveEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._reposition_overlays()

    def closeEvent(self, event) -> None:  # noqa: N802
        """Clean shutdown of player, deferring media_player.stop() to avoid UI thread deadlock.
        
        The libVLC video output thread can deadlock if stop() is called synchronously
        from the closeEvent while it's trying to post window destruction messages back
        to the Qt main thread. Deferring the stop prevents this threading issue.
        """
        print("[v0] closeEvent called - deferring player cleanup to avoid deadlock")
        self._tick.stop()
        
        # Defer the actual stop() call to prevent threading deadlock with libVLC's vout thread
        def cleanup():
            print("[v0] Performing deferred media_player.stop()")
            try:
                self.media_player.stop()
                print("[v0] media_player.stop() completed")
            except Exception as e:
                print(f"[v0] media_player.stop() raised exception: {e}")
        
        # Use a timer to defer cleanup off the immediate closeEvent call stack
        QTimer.singleShot(50, cleanup)
        super().closeEvent(event)

    # --- Layout helpers ------------------------------------------------------

    def _reposition_overlays(self) -> None:
        """Keep floating widgets anchored as the window resizes."""
        margin = 20
        width = self.centralWidget().width()
        height = self.centralWidget().height()

        # Control bar: full-width strip near the bottom.
        bar_height = self.control_bar.sizeHint().height()
        self.control_bar.setGeometry(
            margin,
            height - bar_height - margin,
            width - 2 * margin,
            bar_height,
        )

        # Mode overlay: top-right corner.
        self.mode_overlay.move(
            width - self.mode_overlay.width() - margin, margin
        )

        # Feedback overlay: bottom-center, sitting just above the control bar.
        self.feedback_overlay.move(
            (width - self.feedback_overlay.width()) // 2,
            height - bar_height - margin - self.feedback_overlay.height() - 12,
        )
