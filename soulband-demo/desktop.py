"""Windows desktop entry. The local UI is also usable from a regular browser."""
from __future__ import annotations

import argparse
import gc
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from sensing import VERSION
from qt_runtime import prepare_qt_runtime


def trim_working_set():
    """Ask Windows to trim unused physical pages back to the OS without hurting responsiveness."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetProcessWorkingSetSize.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
        k32.SetProcessWorkingSetSize.restype = ctypes.c_int
        handle = k32.GetCurrentProcess()
        max_size = ctypes.c_size_t(-1).value
        k32.SetProcessWorkingSetSize(handle, max_size, max_size)
    except Exception:
        pass


class _EmbeddedServer:
    """Run FastAPI/uvicorn inside a daemon thread to avoid spawning an extra Python interpreter."""

    def __init__(self, port: int):
        self.port = port
        self._server = None
        self._error = None
        self._thread = threading.Thread(target=self._run, name="soulband-uvicorn", daemon=True)
        self._thread.start()

    def _run(self):
        try:
            import asyncio
            import uvicorn
            if str(ROOT) not in sys.path:
                sys.path.insert(0, str(ROOT))
            import app as soulband_app
            config = uvicorn.Config(
                soulband_app.app,
                host="127.0.0.1",
                port=self.port,
                proxy_headers=False,
                log_level="warning",
                access_log=False,
            )
            server = uvicorn.Server(config)
            server.install_signal_handlers = lambda: None
            self._server = server
            asyncio.run(server.serve())
        except Exception as exc:
            self._error = exc

    def poll(self):
        if self._thread.is_alive():
            return None
        return 1 if self._error else 0

    def terminate(self):
        if self._server is not None:
            self._server.should_exit = True

    def wait(self, timeout=5):
        self._thread.join(timeout=timeout)
        return self.poll()

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8765"


# Loopback probes should not wait for Windows proxy discovery or a refused
# HTTP connection while the server is still importing its dependencies.
_local_http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def healthy():
    try:
        with _local_http.open(URL + "/api/health", timeout=.25) as response:
            import json
            status = json.load(response)
            return (status.get("app")=="soulband-demo" and
                    status.get("edition","legacy")==os.getenv("SOULBAND_EDITION","legacy"))
    except (OSError, ValueError):
        return False


def ensure_server(embedded: bool = False):
    if healthy():
        return None
    folder = Path(os.environ.get("SOULBAND_DB", ROOT / "data/soulband.sqlite3")).parent
    folder.mkdir(parents=True,exist_ok=True)
    from urllib.parse import urlsplit
    port = urlsplit(URL).port
    if embedded:
        process = _EmbeddedServer(port)
        for _ in range(120):
            if healthy():
                return process
            if process.poll() is not None:
                break
            time.sleep(.1)
        process.terminate()
        process.wait(timeout=3)
        err = f"（{process._error}）" if getattr(process, "_error", None) else ""
        raise RuntimeError(f"宿主服务未能启动，请检查端口 {port}{err}。")
    output = open(folder / "server.log", "a", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app:app", "--no-proxy-headers", "--host", "127.0.0.1", "--port", str(port)],
                               cwd=ROOT, stdout=output, stderr=output,
                               creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
    output.close()
    for _ in range(100):
        if healthy():
            return process
        if process.poll() is not None:
            break
        time.sleep(.15)
    from desktop_launcher import stop_child
    stop_child(process)
    raise RuntimeError(f"宿主服务未能启动，请检查端口 {port} 与 data/server.log。")


def main():
    global URL
    parser = argparse.ArgumentParser(description="Soulband desktop demo")
    parser.add_argument("--browser", action="store_true", help="Open in the default browser instead of Qt")
    parser.add_argument("--smoke-test", action="store_true", help="Load the desktop UI offscreen, save a screenshot and exit")
    parser.add_argument("--qt-worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--in-process", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--ready-file", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    URL = f"http://127.0.0.1:{args.port}"
    if not args.qt_worker and not args.in_process:
        from desktop_launcher import launch
        return launch(ROOT, URL, args.port, ensure_server, smoke_test=args.smoke_test, browser=args.browser)
    if args.in_process:
        folder = Path(os.environ.get("SOULBAND_DB", ROOT / "data/soulband.sqlite3")).resolve().parent
        qt_temp = folder / "qt-temp"
        qt_temp.mkdir(parents=True, exist_ok=True)
        os.environ["TEMP"] = str(qt_temp)
        os.environ["TMP"] = str(qt_temp)
    if args.smoke_test:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        os.environ.setdefault("QT_OPENGL", "software")
        os.environ.setdefault("QT_QUICK_BACKEND", "software")
        os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
    elif sys.platform == "win32" and os.environ.get("SOULBAND_WEBENGINE_GPU") != "1":
        # Prevent Windows QtWebEngine6 D3D11 DirectComposition tile tearing
        # (diagonal white bands / clipped fixed overlays) and cut Chromium RAM footprint
        # while keeping native PySide6 QPainter desktop pets at full 60fps.
        flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").strip()
        extra = "--disable-direct-composition --disable-gpu-compositing --renderer-process-limit=1 --js-flags=--max-old-space-size=128"
        if os.environ.get("SOULBAND_WEBENGINE_SW") == "1":
            extra = "--disable-gpu " + extra
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{flags} {extra}".strip() if flags else extra
    prepare_qt_runtime()
    from PySide6.QtCore import QTimer, QUrl, Qt
    from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
    from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QSystemTrayIcon, QStackedWidget
    from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
    from PySide6.QtWebEngineWidgets import QWebEngineView

    edition = os.getenv("SOULBAND_EDITION","host")
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Soulband.MilkFrog.Desktop."+edition)
    app = QApplication(sys.argv[:1])
    app.setWindowIcon(QIcon(str(ROOT / "static/milk/brand.ico")))
    app.setApplicationName("宿伴 Soulband")
    try:
        process = ensure_server(embedded=args.in_process)
    except RuntimeError as exc:
        QMessageBox.critical(None, "宿伴启动失败", str(exc))
        return 1
    if process:
        def _stop_server():
            process.terminate()
            try:
                process.wait(timeout=3)
            except Exception:
                pass
        app.aboutToQuit.connect(_stop_server)
    def _release_local_model():
        try:
            import engine
            engine.unload_ollama_models()
        except Exception:
            pass
    app.aboutToQuit.connect(_release_local_model)
    window = QMainWindow()
    first_run = os.getenv("SOULBAND_FIRST_RUN") == "1"
    window.setWindowTitle("宿伴 Soulband · 首次体验（重新启动将创建新寝室）" if first_run else "宿伴 Soulband")
    if edition == "developer":
        window.setWindowTitle("宿伴 Soulband · 开发者版")
    elif edition == "user":
        window.setWindowTitle("宿伴 Soulband")
    app.setApplicationVersion(VERSION)
    window.resize(1440, 980)
    window.setMinimumSize(800, 650)
    view = QWebEngineView()
    profile = QWebEngineProfile("SoulbandHost", view)
    from qt_cache import configure, attach_chooser
    configure(profile, "first-run/" + Path(os.environ["SOULBAND_DB"]).parent.name if first_run else edition)
    # Keep persistent profile data, but cap memory HTTP cache so RAM stays lean.
    profile.setHttpCacheType(QWebEngineProfile.MemoryHttpCache)
    profile.setHttpCacheMaximumSize(16 * 1024 * 1024)
    def handle_download(download):
        from PySide6.QtWidgets import QFileDialog
        suggested = download.downloadFileName() or "soulband-backup.sqlite3"
        default_dir = str(Path.home() / "Desktop" / suggested) if (Path.home() / "Desktop").is_dir() else str(Path.home() / suggested)
        target, _ = QFileDialog.getSaveFileName(window, "保存宿伴备份文件", default_dir, "SQLite 备份 (*.sqlite3);;所有文件 (*.*)")
        if not target:
            download.cancel()
            return
        dest = Path(target)
        download.setDownloadDirectory(str(dest.parent))
        download.setDownloadFileName(dest.name)
        download.accept()
    profile.downloadRequested.connect(handle_download)
    view.setPage(QWebEnginePage(profile, view))
    from PySide6.QtWebEngineCore import QWebEngineSettings
    view.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanAccessClipboard, True)
    view.settings().setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanPaste, True)
    stack = QStackedWidget()
    from startup_intro import StartupIntro
    loading = StartupIntro()
    view.page().setBackgroundColor(QColor("#f8f7ef"))
    stack.addWidget(loading)
    stack.addWidget(view)
    from PySide6.QtWidgets import QStackedLayout
    stack.layout().setStackingMode(QStackedLayout.StackAll)
    loading.raise_()
    # Keep the hidden login input from capturing the entry keystroke.
    view.setFocusPolicy(Qt.NoFocus)
    loading.setFocus()
    window.setCentralWidget(stack)
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor("#7b65ce"))
    painter = QPainter(pixmap)
    painter.setPen(QColor("#ffffff"))
    font = painter.font()
    font.setPixelSize(35)
    painter.setFont(font)
    painter.drawText(14, 45, "宿")
    painter.end()
    brand = app.windowIcon()
    window.setWindowIcon(brand if not brand.pixmap(64, 64).isNull() else QIcon(pixmap))
    app.setWindowIcon(window.windowIcon())
    tray = QSystemTrayIcon(window.windowIcon(), window)
    tray.setToolTip(window.windowTitle())
    tray.show()
    companion = None
    if os.environ.get("SOULBAND_FROG") == "1":
        from companion import Companion
        companion = Companion(window, tray, trial=args.smoke_test)
    else:
        tray.activated.connect(lambda _: window.showNormal())
    seen = set()
    last_owner = None
    web_state = {"suspended": False, "polling": False}

    def _apply_snapshot(snapshot):
        nonlocal last_owner
        if member_mode.member is not None or not isinstance(snapshot, dict):
            return
        owner = snapshot.get("owner")
        if companion and owner != last_owner:
            companion.bubble.hide()
        last_owner = owner
        if companion:
            companion.sync(owner, snapshot.get("pet"))
        for reminder in snapshot.get("items", []):
            if reminder.get("id") in seen or reminder.get("read") or "pc" not in reminder.get("devices", []):
                continue
            seen.add(reminder["id"])
            if companion:
                companion.notify(reminder)
            else:
                tray.showMessage("宿伴 · 舍友留言" if reminder.get("kind") == "peer_message" else "宿伴 · 公约提醒", reminder["message"], QSystemTrayIcon.Information, 10000)
            path = "/reminders/" + reminder["id"] + "/delivered"
            if web_state["suspended"]:
                cookies = dict(getattr(member_mode, "local_cookies", {}) or {})
                def _deliver(p=path, c=cookies):
                    try:
                        import httpx
                        with httpx.Client(timeout=2.5, trust_env=False, cookies=c) as cli:
                            cli.post(URL + "/api" + p, json={"device": "pc"})
                    except Exception:
                        pass
                threading.Thread(target=_deliver, daemon=True).start()
            else:
                view.page().runJavaScript("if(ui.member===" + json.dumps(reminder["target"]) + ") api(" + json.dumps(path) + ",'POST',{device:'pc'}).catch(()=>{});")

    def _poll_http_snapshot():
        if web_state["polling"]:
            return
        web_state["polling"] = True
        cookies = dict(getattr(member_mode, "local_cookies", {}) or {})
        def _fetch():
            snap = {}
            try:
                import httpx
                with httpx.Client(timeout=2.5, trust_env=False, cookies=cookies) as cli:
                    r = cli.get(URL + "/api/state")
                    if r.status_code == 200:
                        st = r.json()
                        ident = st.get("identity") or {}
                        mid = ident.get("member_id")
                        if mid:
                            pet = dict(ident.get("companion") or {})
                            pet["growth"] = ident.get("growth")
                            pet["offline"] = False
                            pet["setup_pending"] = bool(pet.get("setup_pending"))
                            items = [
                                {
                                    "id": rem.get("id"),
                                    "kind": rem.get("kind"),
                                    "target": rem.get("target"),
                                    "devices": rem.get("devices") or [],
                                    "message": rem.get("message", "") if rem.get("kind") == "covenant_alarm" else "",
                                }
                                for rem in (st.get("reminders") or [])
                                if rem.get("target") == mid and not rem.get("read") and "pc" in (rem.get("devices") or [])
                            ]
                            snap = {"owner": mid, "pet": pet, "items": items}
                    elif r.status_code == 401:
                        snap = {"owner": "locked", "pet": {"setup_pending": True}}
            except Exception:
                pass
            finally:
                web_state["polling"] = False
            if snap:
                QTimer.singleShot(0, window, lambda s=snap: _apply_snapshot(s))
        threading.Thread(target=_fetch, daemon=True).start()

    def notifications():
        import json
        if web_state["suspended"]:
            _poll_http_snapshot()
            return
        def received(value):
            if not isinstance(value, str) or not value:
                return
            _apply_snapshot(json.loads(value))
        view.page().runJavaScript("""JSON.stringify(typeof ui !== 'undefined' && ui.state && ui.state.identity?.member_id===ui.member
            ? {owner:ui.member, pet:{...ui.state.identity.companion, growth:ui.state.identity.growth, offline:!!ui.error,
                setup_pending:!!ui.state.identity.companion?.setup_pending || !!document.querySelector(".gift-scene")}, items:ui.state.reminders.filter(r=>r.target===ui.member && !r.read && r.devices.includes('pc'))
              .map(({id,kind,target,devices,message})=>({id,kind,target,devices,message:window.soulbandCompanion&&kind!=='covenant_alarm'?'':message}))}
            : (typeof ui!=='undefined' && ui.localLocked ? {owner:'locked',pet:{setup_pending:true}} : {}))""", received)
    notifier = QTimer(window)
    notifier.setTimerType(Qt.CoarseTimer)
    notifier.timeout.connect(notifications)
    notifier.setInterval(4000)

    # When the main window is hidden in the system tray, unload the Chromium DOM after 15s
    # to reclaim ~100 MB of WebEngine RAM while keeping the desktop pet and reminders alive.
    suspend_timer = QTimer(window)
    suspend_timer.setSingleShot(True)
    suspend_timer.setInterval(15000)

    def _suspend_web():
        if args.smoke_test or not loaded["ready"] or web_state["suspended"]:
            return
        if window.isVisible() and not window.isMinimized():
            return
        if member_mode.member is not None:
            return
        if companion and (companion.stopping or companion.room_timer.isActive()):
            return
        web_state["suspended"] = True
        view.setUrl(QUrl("about:blank"))
        profile.clearHttpCache()
        def _after_blank():
            gc.collect()
            trim_working_set()
        QTimer.singleShot(900, window, _after_blank)

    def _resume_web():
        suspend_timer.stop()
        if web_state["suspended"]:
            web_state["suspended"] = False
            view.setUrl(QUrl(URL))

    suspend_timer.timeout.connect(_suspend_web)

    from PySide6.QtCore import QEvent, QObject
    class _TraySuspendFilter(QObject):
        def eventFilter(self, obj, event):
            t = event.type()
            if t == QEvent.Hide:
                if not args.smoke_test and loaded["ready"]:
                    suspend_timer.start()
            elif t == QEvent.WindowStateChange:
                if window.isMinimized() and not args.smoke_test and loaded["ready"]:
                    suspend_timer.start()
                elif not window.isMinimized():
                    _resume_web()
            elif t in (QEvent.Show, QEvent.WindowActivate):
                _resume_web()
            return False

    _tray_suspend_filter = _TraySuspendFilter(window)
    window.installEventFilter(_tray_suspend_filter)
    from member_mode import MemberMode
    member_mode = MemberMode(window, stack, view, URL, notifier)
    if companion:
        companion.bind(member_mode)
        member_mode.companion = companion
    attach_chooser(view, window, member_mode)
    app.aboutToQuit.connect(member_mode.shutdown)
    loaded = {"ready": False, "intro": False}
    def reveal():
        if loaded["ready"] and loaded["intro"]:
            view.setFocusPolicy(Qt.StrongFocus)
            loading.reveal_page(stack, view)
            def entered():
                stack.layout().setStackingMode(QStackedLayout.StackOne)
                stack.setCurrentWidget(view)
                stack.removeWidget(loading)
                loading.hide()
                loading.deleteLater()
                view.page().runJavaScript("document.documentElement.classList.add('intro-complete')")
                notifier.start()
                notifications()
                QTimer.singleShot(2500, window, lambda: (gc.collect(), trim_working_set()))
            loading.fade.finished.connect(entered)
            print("Qt application UI rendered successfully.", flush=True)
    def intro_finished():
        loaded["intro"] = True
        reveal()
    if not args.smoke_test and (not companion or companion.pet.sound):
        loading.enable_sound()
    loading.finished.connect(intro_finished)
    window.showNormal()
    if not args.smoke_test:
        window.raise_()
        window.activateWindow()
        window.windowHandle().requestActivate()
        if sys.platform=="win32" and app.platformName()=="windows":
            ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(int(window.winId())))
    def mark_ready(value):
        if not value or loaded["ready"]:
            return
        loaded["ready"] = True
        if args.ready_file:
            args.ready_file.write_text("ready", encoding="ascii")
        startup_timer.stop()
        if args.smoke_test:
            if loaded["intro"]:
                reveal()
            else:
                loading.finish()
            return
        if not window.isMinimized() and not window.isActiveWindow():
            window.raise_()
            window.activateWindow()
        loading.page_ready()
        reveal()
    def probe_page():
        if not loaded["ready"]:
            view.page().runJavaScript("typeof ui !== 'undefined' && (!!ui.state || !!document.getElementById('login-form')) && !!document.querySelector('h1')", mark_ready)
    startup_timer = QTimer(window)
    startup_timer.timeout.connect(probe_page)
    startup_timer.start(300)
    def renderer_failed(status, code):
        print(f"Qt renderer terminated: {status}, exit code {code}", flush=True)
        app.exit(17)
    view.page().renderProcessTerminated.connect(renderer_failed)
    def load_finished(ok):
        if not ok:
            if web_state["suspended"]:
                return
            print("Qt failed to load the application page", flush=True)
            app.exit(18)
    view.loadFinished.connect(load_finished)
    def startup_timeout():
        if not loaded["ready"]:
            print("Qt application page did not become ready within 45 seconds", flush=True)
            app.exit(19)
    QTimer.singleShot(45000, startup_timeout)
    if args.smoke_test:
        result = {"code": 1}
        def captured(ok):
            if not ok:
                app.exit(1)
                return
            def save():
                if stack.currentWidget() is not view:
                    QTimer.singleShot(100, save)
                    return
                target = ROOT / "screenshots" / "desktop-window.png"
                if first_run or edition!="host":
                    target = Path(os.environ["SOULBAND_DB"]).parent / "welcome.png"
                target.parent.mkdir(exist_ok=True)
                def verify(payload):
                    import json
                    details = json.loads(payload or "{}")
                    text = details.get("text", "")
                    if not any(marker in (text or "") for marker in ("寝室概览", "我们的寝室", "选择你的大模型", "欢迎来到宿伴", "为寝室选择 AI", "你好呀，我是奶蛙", "欢迎回来")):
                        print("Desktop UI did not finish rendering", flush=True)
                        app.exit(1)
                        return
                    window.grab().save(str(target))
                    print("Desktop graphics:", json.dumps(details.get("graphics"), ensure_ascii=False), flush=True)
                    print("Desktop DOM rendered and captured:", target, flush=True)
                    result["code"] = 0
                    app.exit(0)
                view.page().runJavaScript("""JSON.stringify((()=>{
                  const gl=document.createElement('canvas').getContext('webgl');
                  const debug=gl?.getExtension('WEBGL_debug_renderer_info');
                  return {text:document.body.innerText,graphics:{webgl:!!gl,
                    renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null}};
                })())""", verify)
            QTimer.singleShot(2500, save)
        view.loadFinished.connect(captured)
        QTimer.singleShot(55000, lambda: app.exit(result["code"]))
    view.loadProgress.connect(loading.page_progress)
    view.setUrl(QUrl(URL))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
