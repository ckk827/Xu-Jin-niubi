"""Qt-only bridge. The standalone frog never imports the host."""
import sys
import json
from pathlib import Path
from PySide6.QtCore import QObject, QEvent, Qt, QTimer, QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QPushButton

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from Milk_Frog_Qt.frog import Frog
finally:
    sys.path.pop(0)


class Companion(QObject):
    def __init__(self, window, tray, trial=False):
        super().__init__(window)
        self.window, self.tray = window, tray
        self.stopping = False
        self.pet = Frog(trial=trial, companion=self)
        self.menu = QMenu(window)
        self.menu.addAction("打开宿伴主窗口", self.open_window)
        self.chat = None
        self.menu.addAction("和奶蛙聊聊", self.open_chat)
        self.toggle = self.menu.addAction("隐藏奶蛙", self.toggle_pet)
        self.menu.addSeparator()
        self.menu.addAction("退出宿伴和奶蛙", self.quit)
        tray.setContextMenu(self.menu)
        tray.activated.connect(self.activated)
        tray.messageClicked.connect(self.open_inbox)
        self.mode = None
        self.context = None
        self.memory_room = "initial"
        self.announced = set()
        self.destination = "inbox"
        self.bubble = QPushButton(None, window)
        self.bubble.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.bubble.setAttribute(Qt.WA_ShowWithoutActivating)
        self.bubble.setAttribute(Qt.WA_TranslucentBackground)
        self.bubble.setIconSize(QSize(42,42))
        self.bubble.setCursor(Qt.PointingHandCursor)
        self.bubble.setStyleSheet("QPushButton{background:#fff6cf;color:#21594c;border:1px solid #edcf71;"
                                  "border-radius:20px;padding:7px 15px;font-size:15px;font-weight:600} QPushButton:hover{background:#ffe993}")
        self.bubble.clicked.connect(lambda: self.navigate(self.destination))
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.bubble.hide)
        self.pet.installEventFilter(self)
        window.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.pet.show()

    def bind(self, mode):
        self.mode = mode
        mode.stack.currentChanged.connect(lambda _: self.sync(None,None))
        self.prepare(mode.host_view)

    def prepare(self, view):
        from PySide6.QtWebEngineCore import QWebEngineScript
        script = QWebEngineScript()
        script.setName("Soulband companion notifications")
        script.setInjectionPoint(QWebEngineScript.DocumentCreation)
        script.setWorldId(QWebEngineScript.MainWorld)
        script.setSourceCode("window.soulbandCompanion = true")
        view.page().scripts().insert(script)

    def open_chat(self):
        if self.chat is None:
            from frog_chat import Chat
            self.chat = Chat(self.window, self.pet)
            self.chat.replied.connect(self.chat_reaction)
        chat = self.chat
        if not chat.isVisible():
            chat.refresh()
            area = self.pet.screen().availableGeometry()
            rect = self.pet.frameGeometry()
            x = rect.left() - chat.width() - 10
            if x < area.left():
                x = rect.right() + 10
            chat.move(max(area.left(), min(x, area.right()-chat.width())),
                      max(area.top(), min(rect.bottom()-chat.height(), area.bottom()-chat.height())))
        chat.showNormal()
        chat.raise_()
        chat.activateWindow()
        chat.entry.setFocus()

    def chat_reaction(self, action):
        pet = self.pet
        if (self.stopping or not self.chat.isVisible() or not pet.isVisible()
                or pet.quiet or pet.down or pet.glide or pet.menu_open
                or pet.action not in ("idle", "nap", "glance")):
            return
        side = 1 if self.chat.frameGeometry().center().x() > pet.frameGeometry().center().x() else -1
        pet.act(action, side)

    def open_inbox(self):
        self.navigate("inbox")

    def navigate(self, page):
        self.open_window()
        self.bubble.hide()
        if not self.mode or page not in {"inbox","affairs","agreement","private"}:
            return
        member = self.mode.member
        view = member.member_controls["web"] if member else self.mode.host_view
        # Use the current page's own session. Never pass a member ID or token.
        view.page().runJavaScript("""
          (() => {
            if (typeof ui==='undefined'||!ui.state||ui.busy||document.querySelector('dialog[open]')) return;
            if (ui.state.identity?.member_id!==ui.member) return;
            const page=%s;
            if (page==='inbox') {ui.inbox=true;render();window.scrollTo(0,0);}
            else go(page);
          })()
        """ % json.dumps(page))

    def position_bubble(self):
        rect = self.pet.frameGeometry()
        area = self.pet.screen().availableGeometry()
        x = rect.center().x() - self.bubble.width()//2
        y = rect.top() - self.bubble.height()
        if y < area.top():
            y = rect.bottom()
        self.bubble.move(max(area.left(),min(x,area.right()-self.bubble.width())),
                         max(area.top(),min(y,area.bottom()-self.bubble.height())))

    def sync(self, owner, state):
        if self.stopping:
            return
        context = (bool(self.mode and self.mode.member),owner) if state and owner else None
        room = state.get("room", "initial") if state else "initial"
        if self.context != context or self.memory_room != room:
            self.memory_room = room
            if self.chat and self.chat.isVisible():
                self.chat.close()
            self.bubble.hide()
            self.context = context
            self.previous_tasks = {}
            self.pet.quiet = False
        if not context:
            return
        tasks = state["tasks"]
        completed = next((key for key,done in tasks.items() if done and self.previous_tasks.get(key) is False),None)
        self.previous_tasks = tasks
        quiet = state["quiet"]
        if quiet and not self.pet.quiet:
            self.pet.quiet = True
            if self.destination != "inbox":
                self.bubble.hide()
            if self.pet.isVisible() and not self.pet.down and self.pet.action=="idle" and not self.pet.menu_open:
                self.pet.act("nap")
        self.pet.quiet = quiet
        if quiet or not self.pet.isVisible():
            return
        review = state["review"]
        due = state["due"]
        if self.bubble.isVisible():
            if self.destination=="inbox":
                return
            if (self.destination=="agreement" and not review) or (self.destination=="affairs" and self.due_hint and not due):
                self.bubble.hide()
        if completed:
            self.show_hint("任务完成，辛苦啦！","affairs",state["badges"][completed],"tickle")
        elif not self.bubble.isVisible():
            key = (context,"review",review)
            duty = (context,"due",state["day"])
            if review and key not in self.announced:
                self.announced.add(key)
                self.show_hint("公约草案等你确认","agreement","agreement","glance")
            elif due and duty not in self.announced:
                self.announced.add(duty)
                badge = state["badges"][due[0]] if len(due)==1 else "agreement"
                self.show_hint(f"今天有 {len(due)} 项待办","affairs",badge,"tilt")

    def show_hint(self,hint,page,badge,action):
        self.destination = page
        self.due_hint = action=="tilt" and page=="affairs"
        asset = Path(__file__).parent/"static"/"milk"/"icons"/(badge+".png")
        self.bubble.setIcon(QIcon(str(asset)))
        self.bubble.setText("  "+hint+"   ›")
        self.bubble.adjustSize()
        self.position_bubble()
        self.bubble.show()
        self.timeout.start(10000)
        if not self.pet.quiet and self.pet.action=="idle" and not self.pet.down and not self.pet.menu_open:
            self.pet.act(action)

    def notify(self, reminder):
        if self.stopping:
            return
        message = reminder.get("kind") == "peer_message"
        hint = "有舍友给你留言了" if message else "收到一条公约提醒"
        if not self.pet.isVisible():
            self.tray.showMessage("宿伴", hint, QSystemTrayIcon.Information, 10000)
            return
        if self.bubble.isVisible() and self.destination=="inbox":
            hint = "有多条新提醒"
        self.show_hint(hint,"inbox","message" if message else "reminder","wave" if message else "tilt")

    def activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_window()

    def open_window(self):
        if self.window.isMinimized():
            self.window.showNormal()
        else:
            self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def hide_pet(self):
        self.bubble.hide()
        self.pet.timer.stop()
        self.pet.hide()
        self.toggle.setText("显示奶蛙")
        if not self.tray.isSystemTrayAvailable():
            self.open_window()

    def toggle_pet(self):
        if self.pet.isVisible():
            self.hide_pet()
        else:
            self.pet.act("idle")
            self.pet.timer.start()
            self.pet.show()
            self.toggle.setText("隐藏奶蛙")

    def eventFilter(self, obj, event):
        if obj is self.pet and event.type() in (QEvent.Move, QEvent.Resize) and self.bubble.isVisible():
            self.position_bubble()
        if obj is self.window and event.type() == QEvent.Close and not self.stopping:
            if self.pet.isVisible() or self.tray.isSystemTrayAvailable():
                event.ignore()
                self.window.hide()
                return True
        return False

    def quit(self):
        self.stopping = True
        QApplication.exit(0)

    def shutdown(self):
        self.stopping = True
        if self.chat:
            self.chat.close()
        self.bubble.hide()
        self.pet.close()
        self.tray.hide()
