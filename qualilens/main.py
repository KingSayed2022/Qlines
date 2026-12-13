"""QualiLens APQR - entry point.  python main.py        start the program
                                  python main.py --selftest   headless check used by the build (exit code 0 = OK)"""
import os
import sys
import traceback


def log_path():
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(root, "QualiLens")
    if not os.path.isdir(d):
        os.makedirs(d)
    return os.path.join(d, "error.log")


def selftest():
    import tempfile
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    from qualilens import sample, template, report, export_xlsx, export_docx
    from qualilens.store import Store
    from qualilens.gui.main_window import MainWindow
    store = Store(":memory:")
    for t in sample.LIBRARY:
        store.save_test(t)
    product = sample.product(); store.save_product(product)
    win = MainWindow(store)
    win.state.last_product_code = product["code"]
    win.library.load(); win.product.refresh_products(product["code"])
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "t.xlsx")
    lib = win.state.library()
    template.build_template(product, lib, path); sample.fill_template(path, product, sample.dataset())
    data = template.read_filled(path, product)
    win.upload.run(product, data, treatment="exclude")
    charts = report.make_charts(win.state.P, product, lib, {})
    assert len(charts) >= 5, "charts: %d" % len(charts)
    export_xlsx.write_processed(win.state.P, product, lib, os.path.join(tmp, "o.xlsx"), charts=[(c["title"], c["png"]) for c in charts])
    export_docx.write_docx(win.state.P, product, lib, os.path.join(tmp, "o.docx"), charts=charts)
    win.show(); app.processEvents(); win.grab()
    for f in ("o.xlsx", "o.docx"):
        assert os.path.getsize(os.path.join(tmp, f)) > 5000, f
    with open(os.path.join(tempfile.gettempdir(), "qualilens_selftest_ok.txt"), "w") as fh:
        fh.write("ok")
    print("selftest ok", tmp)
    return 0


def main():
    if "--selftest" in sys.argv:
        try:
            return selftest()
        except Exception:
            with open(log_path(), "a") as fh:
                fh.write(traceback.format_exc())
            traceback.print_exc()
            return 1
    from PyQt5.QtWidgets import QApplication, QMessageBox
    app = QApplication(sys.argv)

    def hook(et, ev, tb):
        text = "".join(traceback.format_exception(et, ev, tb))
        try:
            with open(log_path(), "a") as fh:
                fh.write(text + "\n")
        except Exception:
            pass
        QMessageBox.critical(None, "Unexpected error", "Something went wrong. Details were saved to:\n%s\n\n%s" % (log_path(), text[-1200:]))
    sys.excepthook = hook
    from qualilens.store import Store
    from qualilens.gui.common import data_dir
    from qualilens.gui.splash import Splash
    from qualilens.gui.main_window import MainWindow
    store = Store(os.path.join(data_dir(), "qualilens.db"))
    holder = {}

    def show_main():
        holder["w"] = MainWindow(store)
        holder["w"].show()
    holder["s"] = Splash(show_main)
    holder["s"].show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
