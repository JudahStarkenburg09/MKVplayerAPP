import sys
import vlc

from PyQt5.QtCore import Qt, QEvent, QTimer
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QFrame


class VLCWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Blank VLC Mouse Test")
        self.resize(1280, 720)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.video_frame = QFrame(self)
        self.video_frame.setStyleSheet("background-color: black;")
        self.video_frame.setMouseTracking(True)
        layout.addWidget(self.video_frame)

        # Also track on the main window
        self.setMouseTracking(True)

        # Install event filter
        self.video_frame.installEventFilter(self)

        # Previous mouse position
        self.last_x = None
        self.last_y = None

        # Whether we're currently considered idle
        self.idle = False

        # Idle timer
        self.idle_timer = QTimer(self)
        self.idle_timer.setSingleShot(True)
        self.idle_timer.timeout.connect(self.mouse_became_idle)
        self.idle_timer.start(3000)

        # VLC
        self.instance = vlc.Instance([
            "--no-video-title-show",
            "--no-keyboard-events",
            "--no-mouse-events",
        ])

        self.player = self.instance.media_player_new()

        self.video_frame.winId()

        if sys.platform.startswith("win"):
            self.player.set_hwnd(int(self.video_frame.winId()))
        elif sys.platform.startswith("linux"):
            self.player.set_xwindow(int(self.video_frame.winId()))
        elif sys.platform == "darwin":
            self.player.set_nsobject(int(self.video_frame.winId()))

    def mouse_became_idle(self):
        self.idle = True
        print("[Mouse] Idle for 3 seconds")

    def eventFilter(self, obj, event):
        if obj == self.video_frame and event.type() == QEvent.MouseMove:

            x = event.pos().x()
            y = event.pos().y()

            if x != self.last_x or y != self.last_y:

                if self.idle:
                    print("[Mouse] Movement detected. Tracking resumed.")
                    self.idle = False

                print(f"[Mouse] x={x}, y={y}")

                self.last_x = x
                self.last_y = y

                # Restart idle timer
                self.idle_timer.start(3000)

        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        self.player.stop()
        event.accept()


def main():
    app = QApplication(sys.argv)

    window = VLCWindow()
    window.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()