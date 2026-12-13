"""Main window: four tabs, menu, bottom banner with photo and credit line."""
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QLabel, QFrame, QAction, QMessageBox, QDialog)
from .common import AppState, resource_path, circle_pixmap, info, ask_yes
from .library_tab import LibraryTab
from .product_tab import ProductTab
from .upload_tab import UploadTab
from .stats_tab import StatsTab
from .settings_dialog import SettingsDialog
from .. import TOOL_NAME, TAGLINE, CREDIT, __version__, sample

STYLE = """
* { font-family: 'Segoe UI', 'DejaVu Sans', Arial; font-size: 9pt; }
QPushButton { padding: 4px 12px; border: 1px solid #1f5f99; border-radius: 3px; background: white; color: #1f5f99; }
QPushButton:hover { background: #eaf2fa; }
QPushButton[primary="true"] { background: #1f5f99; color: white; font-weight: bold; }
QTabBar::tab { padding: 7px 18px; }
QTabBar::tab:selected { font-weight: bold; border-bottom: 3px solid #1f5f99; }
QTableWidget { gridline-color: #c9d1d9; }
QHeaderView::section { background: #eef2f6; padding: 4px; border: 1px solid #c9d1d9; font-weight: bold; }
QGroupBox { font-weight: bold; }
"""


class MainWindow(QMainWindow):
    def __init__(self, store):
        super(MainWindow, self).__init__()
        self.state = AppState(store)
        self.setWindowTitle("%s %s \u2013 %s" % (TOOL_NAME, __version__, TAGLINE))
        self.setWindowIcon(QIcon(resource_path("assets/icon.png")))
        self.resize(1240, 780)
        self.setStyleSheet(STYLE)
        central = QWidget(); lay = QVBoxLayout(central); lay.setContentsMargins(6, 6, 6, 0); lay.setSpacing(4)
        self.tabs = QTabWidget()
        self.library = LibraryTab(self.state)
        self.product = ProductTab(self.state)
        self.stats = StatsTab(self.state)
        self.upload = UploadTab(self.state, lambda: self.tabs.setCurrentWidget(self.stats))
        for w, n in ((self.library, "Test Library"), (self.product, "Product Master"), (self.upload, "Upload && Check"), (self.stats, "Stats && Graphs")):
            self.tabs.addTab(w, n)
        lay.addWidget(self.tabs, 1)
        lay.addWidget(self.banner())
        self.setCentralWidget(central)
        m = self.menuBar().addMenu("&File")
        for text, fn in (("Load &sample data (dummy product)", self.load_sample), ("&Settings\u2026", self.settings), (None, None), ("E&xit", self.close)):
            if text is None:
                m.addSeparator(); continue
            a = QAction(text, self); a.triggered.connect(lambda _=False, f=fn: f()); m.addAction(a)
        h = self.menuBar().addMenu("&Help")
        a = QAction("&About", self); a.triggered.connect(self.about); h.addAction(a)
        self.state.notify("product-loaded")

    def banner(self):
        f = QFrame(); f.setStyleSheet("background:#1b3a57;"); f.setFixedHeight(44)
        hl = QHBoxLayout(f); hl.setContentsMargins(12, 4, 12, 4)
        ph = QLabel(); ph.setPixmap(circle_pixmap(resource_path("assets/photo.png"), 34)); ph.setStyleSheet("background:transparent;")
        hl.addWidget(ph)
        t = QLabel(CREDIT); t.setStyleSheet("color:white;background:transparent;")
        hl.addWidget(t); hl.addStretch(1)
        r = QLabel("%s \u00b7 v%s" % (TOOL_NAME, __version__)); r.setStyleSheet("color:#9fd0f5;background:transparent;")
        hl.addWidget(r)
        return f

    def load_sample(self):
        if not ask_yes(self, "Sample data", "Add the dummy test library, vendors and sample product 'PRD-001'?\n(Existing items with the same names are overwritten.)"):
            return
        for t in sample.LIBRARY:
            self.state.store.save_test(t)
        for v in ("[Vendor A]", "[Vendor B]"):
            self.state.store.save_vendor({"name": v, "site": ""})
        self.state.store.save_product(sample.product())
        self.library.load()
        self.state.last_product_code = "PRD-001"
        self.state.notify("library")
        self.state.notify("products")
        info(self, "Sample data", "Loaded. Open Product Master to look at it, then download the template, fill it, and upload it.\n"
                                  "Tip: Python can fill a sample for you: use the demo in the project folder (run_demo).")

    def settings(self):
        d = SettingsDialog(self, self.state)
        if d.exec_():
            self.state.store.set_setting("app", d.values())
            self.upload.refresh_legend()

    def about(self):
        box = QMessageBox(self)
        box.setWindowTitle("About")
        box.setIconPixmap(circle_pixmap(resource_path("assets/photo.png"), 96))
        box.setText("<b>%s</b> %s<br>%s<br><br>%s" % (TOOL_NAME, __version__, TAGLINE, CREDIT))
        box.exec_()
