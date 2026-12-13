"""Exercise the actual Qt folder dialog through the production web-channel button."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    folder = ROOT / "tests/.data" / ("qt-cache-" + uuid.uuid4().hex)
    selected = folder / "中文缓存"; selected.mkdir(parents=True)
    os.environ.update(SOULBAND_CACHE_CONFIG=str(folder / "preferences.json"), SOULBAND_DB=str(folder / "state.sqlite3"), SOULBAND_INITIAL_MODE="demo", QT_QPA_PLATFORM="offscreen")
    os.environ.update(QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu", QT_OPENGL="software")
    from qt_runtime import prepare_qt_runtime
    prepare_qt_runtime()
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtWidgets import QApplication, QFileDialog
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
    from qt_cache import attach_chooser, configure
    with socket.socket() as sock: sock.bind(("127.0.0.1", 0)); port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try: urllib.request.urlopen(url + "/api/health", timeout=1).close(); break
            except OSError: time.sleep(.1)
        app = QApplication([]); view = QWebEngineView(); view.resize(1400, 1100)
        profile = QWebEngineProfile("", view); configure(profile, "test")
        view.setPage(QWebEnginePage(profile, view)); attach_chooser(view, view)
        phase = {"value": 0}; success = {"ok": False}
        def tick():
            dialog = app.activeModalWidget()
            if isinstance(dialog, QFileDialog):
                print("Directory dialog opened", flush=True)
                dialog.setDirectory(str(selected)); dialog.accept(); phase["value"] = 2; return
            if phase["value"] == 0:
                view.page().runJavaScript("document.querySelector('[data-page=\"models\"]')?.click();!!document.querySelector('[data-cache-browse]')", opened)
            elif phase["value"] == 2:
                view.page().runJavaScript("document.querySelector('#cache-directory')?.value", chosen)
        def opened(ready):
            if ready and phase["value"] == 0:
                print("Cache picker button ready", flush=True)
                phase["value"] = 1
                view.page().runJavaScript("document.querySelector('[data-cache-browse]').click()")
        def chosen(value):
            if value and Path(value) == selected:
                success["ok"] = True; app.exit(0)
        timer = QTimer(view); timer.timeout.connect(tick); timer.start(300)
        def timeout():
            view.page().runJavaScript("JSON.stringify({text:document.body.innerText,qt:!!window.qt,phase:typeof ui})", lambda value: print(value, flush=True))
            QTimer.singleShot(500, lambda: app.exit(1))
        QTimer.singleShot(25000, timeout)
        view.setUrl(QUrl(url)); view.show()
        result = app.exec()
        assert result == 0 and success["ok"], "Qt dialog selection did not reach the cache input"
        print(json.dumps({"native_qt_folder_dialog": True, "web_channel_path_returned": True, "selected": str(selected)}, ensure_ascii=False))
        view.close(); view.deleteLater(); app.processEvents()
    finally: process.terminate(); process.wait(timeout=10)


if __name__ == "__main__": main()
