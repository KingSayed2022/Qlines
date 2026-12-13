"""Start-up screen: photo, tool name, tagline, credit line."""
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QApplication
from .common import resource_path, rounded_pixmap
from .. import TOOL_NAME, TAGLINE, __version__


class Splash(QWidget):
    def __init__(self, on_done, ms=2800):
        super(Splash, self).__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.on_done = on_done
        self.setFixedSize(760, 600)
        self.setStyleSheet("background:#1b3a57;")
        lay = QVBoxLayout(self); lay.setAlignment(Qt.AlignCenter); lay.setSpacing(6)
        ph = QLabel(); ph.setPixmap(rounded_pixmap(resource_path("assets/photo.png"), 214, 276, 10)); ph.setAlignment(Qt.AlignCenter)
        ph.setStyleSheet("border:4px solid white;border-radius:12px;"); ph.setFixedSize(222, 284)
        lay.addWidget(ph, 0, Qt.AlignCenter)
        def lab(text, size, color, bold=False):
            l = QLabel(text); l.setAlignment(Qt.AlignCenter)
            l.setStyleSheet("color:%s;font-size:%dpx;font-weight:%s;background:transparent;" % (color, size, "bold" if bold else "normal"))
            lay.addWidget(l); return l
        lab("", 6, "white")
        lab(TOOL_NAME, 38, "white", True)
        lab(TAGLINE, 16, "#9fd0f5")
        lab("", 4, "white")
        lab("Developed by MAHABOOB SUBHANI SAYED", 15, "white", True)
        lab("Senior Pharmaceutical Professional", 13, "#cfe0f0")
        lab("", 8, "white")
        lab("Loading\u2026   version %s" % __version__, 11, "#9fd0f5")
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2, scr.center().y() - self.height() // 2)
        QTimer.singleShot(ms, self.finish)

    def mousePressEvent(self, e):
        self.finish()

    def finish(self):
        if self.on_done:
            cb, self.on_done = self.on_done, None
            self.close(); cb()
