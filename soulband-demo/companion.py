"""Qt-only bridge. The standalone frog never imports the host."""
import hashlib
from uuid import uuid4
import time
import os
import sys
import json
from pathlib import Path
from PySide6.QtCore import QObject, QEvent, Qt, QTimer, QSize, QRect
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
        self.restore_pet = False
        self.room_timer = QTimer(self)
        self.room_timer.setInterval(100)
        self.room_timer.timeout.connect(self.align_room)
        self.measuring = False
        self.chat_action = self.menu.addAction("和奶蛙聊聊", self.open_chat)
        self.toggle = self.menu.addAction("隐藏奶蛙", self.toggle_pet)
        self.menu.addSeparator()
        self.menu.addAction("退出宿伴和奶蛙", self.quit)
        tray.setContextMenu(self.menu)
        tray.activated.connect(self.activated)
        tray.messageClicked.connect(self.open_inbox)
        self.mode = None
        self.context = None
        self.memory_room = "initial"
        self.care_enabled = self.pet.settings.value("care", True, type=bool) if self.pet.settings else True
        self.care_cache = {}
        self.care_kind = None
        self.care_since = time.monotonic()
        self.destination = "inbox"
        self.bubble = QPushButton(None, window)
        self.bubble.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.bubble.setAttribute(Qt.WA_ShowWithoutActivating)
        self.bubble.setAttribute(Qt.WA_TranslucentBackground)
        self.bubble.setIconSize(QSize(42,42))
        self.bubble.setCursor(Qt.PointingHandCursor)
        self.bubble.setStyleSheet("QPushButton{background:#fff6cf;color:#21594c;border:1px solid #edcf71;"
                                  "border-radius:20px;padding:7px 15px;font-size:15px;font-weight:600} QPushButton:hover{background:#ffe993}")
        self.bubble.clicked.connect(self.open_hint)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.bubble.hide)
        self.pet.installEventFilter(self)
        window.installEventFilter(self)
        QApplication.instance().aboutToQuit.connect(self.shutdown)
        self.guided = os.getenv("SOULBAND_EDITION")=="user" or os.getenv("SOULBAND_FIRST_RUN")=="1"
        self.waiting = self.guided
        if self.waiting:
            self.pet.timer.stop()
            self.toggle.setEnabled(False)
            self.chat_action.setEnabled(False)
        else:
            self.pet.show()

    def bind(self, mode):
        self.mode = mode
        mode.stack.currentChanged.connect(self.page_changed)
        self.prepare(mode.host_view)
        mode.host_view.loadStarted.connect(self.detach_room)

    def page_changed(self, index):
        self.detach_room()
        self.sync(None, None)

    def room_visibility(self, visible):
        if self.stopping:
            return
        if visible:
            self.restore_pet = self.restore_pet or self.pet.isVisible()
            self.bubble.hide()
            self.pet.timer.stop()
            self.pet.hide()
            self.toggle.setEnabled(False)
        else:
            self.toggle.setEnabled(not self.waiting)
            if self.restore_pet and not self.stopping:
                self.pet.act("idle")
                self.pet.timer.start()
                self.pet.show()
            self.restore_pet = False

    def detach_room(self):
        self.room_timer.stop()
        if not self.chat or self.chat.isWindow():
            return
        if self.chat.editor:
            self.chat.editor.reject()
        self.chat.hide()
        self.chat.reset()
        self.chat.setParent(self.window, Qt.Window | Qt.WindowCloseButtonHint | Qt.WindowStaysOnTopHint)
        self.chat.resize(990,608)

    def leave_room(self, page="overview"):
        if self.chat and not self.chat.isWindow():
            self.detach_room()
            self.mode.host_view.page().runJavaScript("go(" + json.dumps(page) + ")")

    def align_room(self):
        # The web layout owns the geometry, including scroll position and zoom.
        if self.measuring or not self.room_timer.isActive():
            return
        self.measuring = True
        view = self.mode.host_view
        def place(bounds):
            self.measuring = False
            if self.stopping or not self.room_timer.isActive():
                return
            if not bounds:
                self.detach_room()
                return
            chat = self.chat
            x, y, w, h = (round(v * view.zoomFactor()) for v in json.loads(bounds))
            if w <= 0 or h <= 0:
                return
            rect = QRect(x, y, w, h)
            if chat.geometry() != rect:
                chat.setGeometry(rect)
            if not chat.isVisible() and view.isVisible():
                chat.show()
                chat.raise_()
                chat.entry.setFocus()
        view.page().runJavaScript("""
          (()=>{const r=document.getElementById('frog-room-slot')?.getBoundingClientRect();
                return r ? JSON.stringify([r.left,r.top,r.width,r.height]) : "";})()
        """, place)

    def prepare(self, view):
        from PySide6.QtWebEngineCore import QWebEngineScript
        script = QWebEngineScript()
        script.setName("Soulband companion notifications")
        script.setInjectionPoint(QWebEngineScript.DocumentCreation)
        script.setWorldId(QWebEngineScript.MainWorld)
        script.setSourceCode("window.soulbandCompanion = true")
        view.page().scripts().insert(script)

    def open_chat(self, in_room=False):
        if self.waiting:
            self.open_window()
            return
        if self.chat is None:
            from frog_chat import Chat
            self.chat = Chat(self.window, self.pet)
            self.chat.replied.connect(self.chat_reaction)
        chat = self.chat
        if in_room:
            if chat.isWindow():
                chat.setParent(self.mode.host_view, Qt.Widget)
                chat.refresh()
            self.room_timer.start()
            self.align_room()
            return
        if not chat.isWindow():
            self.open_window()
            chat.entry.setFocus()
            return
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
        self.leave_room()
        self.bubble.hide()
        if not self.mode or page not in {"inbox","affairs","agreement","private","bills"}:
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
            else if(page==='bills'){
              go('affairs');
              requestAnimationFrame(()=>document.querySelector('#bill-form')?.scrollIntoView({block:'start'}));
            } else go(page);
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

    def open_hint(self):
        self.bubble.hide()
        if self.destination == "chat":
            self.open_chat()
        else:
            self.navigate(self.destination)

    def set_care(self, enabled):
        self.care_enabled = enabled
        if self.pet.settings:
            self.pet.settings.setValue("care", enabled)
        if not enabled and self.destination != "inbox":
            self.bubble.hide()

    def care_history(self, day):
        # Separate local profiles and paired identities. Persist only opaque keys and timestamps.
        key = "careHistory/" + hashlib.sha256(json.dumps([self.memory_room, self.context]).encode()).hexdigest()
        if key not in self.care_cache:
            raw = self.pet.settings.value(key, "{}") if self.pet.settings else "{}"
            try:
                value = json.loads(raw)
            except (TypeError, ValueError):
                value = {}
            if not isinstance(value, dict) or any(
                    not isinstance(value.get(k, 0), (int, float)) for k in ("count", "last", "praise")):
                value = {}
            self.care_cache[key] = value
        history = self.care_cache[key]
        if history.get("day") != day:
            history.clear()
            history["day"] = day
        return key, history

    def record_interaction(self, kind):
        # Reuse the signed-in host web session. Never use a paired client's identity
        # or include chat contents in the event.
        if (self.stopping or not self.mode or self.mode.member is not None
                or self.context != (False, "m1") or self.waiting):
            return
        event = json.dumps({"kind": kind, "event_id": uuid4().hex, "room": self.memory_room})
        self.mode.host_view.page().runJavaScript("""
        (async event=>{
          if(typeof ui==='undefined'||ui.member!=='m1'||!ui.state?.identity?.growth)return;
          if(ui.state.identity.growth.daily.some(t=>t.key===event.kind&&t.done))return;
          const result=await api('/growth/event','POST',event);
          if(result.changed)await poll();
        })(""" + event + """).catch(()=>{ /* Task service unavailable, keep the pet responsive. */ });
        """)

    def sync(self, owner, state):
        self.pet.growth = state.get("growth") if state and owner else None
        if self.stopping:
            return
        context = (bool(self.mode and self.mode.member),owner) if state and owner else None
        room = state.get("room", "initial") if state else "initial"
        if self.context != context or self.memory_room != room:
            self.memory_room = room
            if self.chat and (self.chat.isVisible() or self.room_timer.isActive()) and (self.context or not context):
                if self.chat.isWindow():
                    self.chat.close()
                else:
                    self.leave_room()
            self.bubble.hide()
            self.context = context
            self.previous_tasks = {}
            self.previous_bills = {}
            self.care_since = time.monotonic()
            self.pet.quiet = False
        if not context:
            return
        if self.guided or owner == "locked" or self.waiting:
            pending = owner == "locked" or (self.guided and bool(state.get("setup_pending")))
            if pending != self.waiting:
                self.waiting = pending
                self.chat_action.setEnabled(not pending)
                self.toggle.setEnabled(not pending)
                if pending:
                    self.pet.timer.stop()
                    self.pet.hide()
                    self.bubble.hide()
                elif not self.chat or not self.chat.isVisible():
                    self.pet.act("wave")
                    self.pet.timer.start()
                    self.pet.show()
                    self.toggle.setText("隐藏奶蛙")
            if pending:
                return
        if state.get("offline"):
            if self.destination != "inbox":
                self.bubble.hide()
            self.previous_tasks = {}
            self.previous_bills = {}
            return
        if self.chat and self.chat.isVisible():
            self.care_since = time.monotonic()
        tasks = state["tasks"]
        completed = next((key for key,done in tasks.items() if done and self.previous_tasks.get(key) is False),None)
        self.previous_tasks = tasks
        bills = state.get("bills", {})
        settled = any(done and self.previous_bills.get(k) is False for k, done in bills.items())
        self.previous_bills = bills
        quiet = state["quiet"]
        if quiet and not self.pet.quiet:
            self.pet.quiet = True
            if self.destination != "inbox":
                self.bubble.hide()
            if self.pet.isVisible() and not self.pet.down and self.pet.action=="idle" and not self.pet.menu_open:
                self.pet.act("nap")
        self.pet.quiet = quiet
        if self.bubble.isVisible() and self.destination == "inbox":
            return
        hour = state.get("hour", 12)
        if (not self.care_enabled or quiet or not 8 <= hour < 22 or not self.pet.isVisible()
                or self.pet.menu_open or self.pet.down or self.pet.glide or self.pet.action == "dance"
                or (self.chat and self.chat.isVisible()) or state.get("setup_pending")):
            self.bubble.hide()
            return

        due, review = state["due"], state["review"]
        unpaid = sum(not paid for paid in bills.values())
        if self.bubble.isVisible():
            current = {"due": tuple(due), "review": review, "bill": unpaid}
            if self.care_kind in current and self.care_value != current[self.care_kind]:
                self.bubble.hide()

        key, history = self.care_history(state["day"])
        now = time.time()
        # Acknowledgements respond to a fresh transition. Never replay them on login.
        if (completed or settled) and now - history.get("praise", 0) >= 60:
            self.care_kind = "praise"
            if completed:
                self.show_hint("又做好一件事，辛苦啦！", "affairs", state["badges"][completed], "tickle")
            else:
                self.show_hint("你的这份结清啦，击个掌！", "bills", "expenses", "wave")
            history["praise"] = now
        elif (self.bubble.isVisible() or self.pet.action != "idle"
              or now - history.get("last", 0) < 90 * 60
              or history.get("count", 0) >= 3):
            return
        elif due and not history.get("due"):
            self.care_kind, self.care_value = "due", tuple(due)
            badge = state["badges"][due[0]] if len(due) == 1 else "agreement"
            self.show_hint(f"今天有 {len(due)} 项待办，陪你看看？", "affairs", badge, "tilt")
        elif review and not history.get("review"):
            self.care_kind, self.care_value = "review", review
            self.show_hint("有份公约草案，想听听你的意见", "agreement", "agreement", "glance")
        elif unpaid and not history.get("bill"):
            self.care_kind, self.care_value = "bill", unpaid
            self.show_hint("有分摊还没结清，空了看看呀", "bills", "expenses", "tilt")
        elif not history.get("chat") and time.monotonic() - self.care_since >= 600:
            self.care_kind = "chat"
            greeting = ("早呀，今天想做点什么？" if hour < 12 else
                        "伸个懒腰，陪我聊两句？" if hour < 18 else "今天过得怎么样？我在听呀")
            self.show_hint(greeting, "chat", "message", "wave")
        else:
            return
        if self.care_kind != "praise":
            history[self.care_kind] = True
            history["count"] = history.get("count", 0) + 1
        history["last"] = now
        if self.pet.settings:
            self.pet.settings.setValue(key, json.dumps(history))

    def show_hint(self,hint,page,badge,action):
        self.destination = page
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
        if self.waiting:
            return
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
        if obj is self.window and not self.stopping and (
                event.type() == QEvent.Show or
                event.type() == QEvent.WindowStateChange and not self.window.isMinimized()):
            self.pet.resume_audio()
        if obj is self.window and event.type() == QEvent.Close and not self.stopping:
            self.leave_room()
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
        self.detach_room()
        if self.chat:
            self.chat.close()
        self.bubble.hide()
        self.pet.close()
        self.tray.hide()
