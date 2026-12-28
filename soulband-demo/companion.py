"""Qt-only bridge. The standalone frog never imports the host."""
import hashlib
from uuid import uuid4
import time
import os
import sys
import json
from pathlib import Path
from PySide6.QtCore import QObject, QEvent, Qt, QTimer, QSize, QRect, QPoint
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QSystemTrayIcon, QPushButton

ENCOUNTER_PAIRS = {
    frozenset(("milk_frog", "soy_milk")): {"milk_frog": "大姐头来啦！", "soy_milk": "哼，表现不错嘛"},
    frozenset(("milk_dog", "milk_egg")): {"milk_dog": "滚过来一起玩！", "milk_egg": "慢点，壳要晃晕啦"},
    frozenset(("milk_capy", "milk_mouse")): {"milk_capy": "一起发会儿呆吗", "milk_mouse": "分你一小块奶酪！"},
    frozenset(("milk_frog", "milk_dog")): {"milk_frog": "击个掌！", "milk_dog": "尾巴摇出残影啦！"},
    frozenset(("milk_frog", "milk_egg")): {"milk_frog": "别滚太远呀", "milk_egg": "咕噜咕噜，稳着呢"},
    frozenset(("milk_capy", "soy_milk")): {"milk_capy": "大姐头喝茶吗", "soy_milk": "本小姐只要冰豆奶"},
    frozenset(("milk_mouse", "milk_dog")): {"milk_mouse": "别嗅我的零食袋！", "milk_dog": "就闻一下嘛！"},
}
ENCOUNTER_GENERAL = (
    ("贴贴！", "贴贴～"),
    ("击个掌！", "啪！配合默契"),
    ("今天也一起摸鱼吗", "嘘，别被发现"),
    ("好巧呀！", "刚好路过打个招呼"),
)
ENCOUNTER_ACTIONS = (("wave", "wave"), ("nuzzle", "tickle"), ("tilt", "wave"))


def encounter_lines(char_a: str, char_b: str, turn: int = 0) -> tuple[str, str]:
    """Return a cute paired greeting when two desktop pets meet."""
    pair = frozenset((char_a, char_b))
    if pair in ENCOUNTER_PAIRS and turn % 2 == 0:
        mapping = ENCOUNTER_PAIRS[pair]
        return mapping.get(char_a, "嗨！"), mapping.get(char_b, "嗨！")
    if "soy_milk" in pair and char_a != char_b and turn % 2 == 0:
        if char_a == "soy_milk":
            return "都精神点，别丢奶家的脸！", "收到大姐头！"
        return "收到大姐头！", "都精神点，别丢奶家的脸！"
    left, right = ENCOUNTER_GENERAL[turn % len(ENCOUNTER_GENERAL)]
    return left, right

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from Milk_Frog_Qt.frog import Frog
finally:
    sys.path.pop(0)


class DesktopFrog(Frog):
    # Sound can be toggled from any pet's own context menu.
    @Frog.sound.setter
    def sound(self, enabled):
        Frog.sound.fset(self, enabled)
        if self.companion:
            for other in self.companion.pets():
                if other is not self and other.sound != enabled:
                    Frog.sound.fset(other, enabled)


class Companion(QObject):
    def __init__(self, window, tray, trial=False):
        super().__init__(window)
        self.window, self.tray = window, tray
        self.stopping = False
        self.trial = trial
        self.pets_hidden = False
        self._pending_hide: dict[str, float] = {}
        self.extra_pets: dict[str, Frog] = {}
        self.pet = DesktopFrog(trial=trial, companion=self)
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
        self._encounter_bubbles: dict[str, QLabel] = {}
        self._encounter_timers: dict[str, QTimer] = {}
        self._encounter_cooldown: dict[frozenset[str], float] = {}
        self._encounter_pet_cd: dict[str, float] = {}
        self._encounter_turn = 0
        self.encounter_timer = QTimer(self)
        self.encounter_timer.setTimerType(Qt.CoarseTimer)
        self.encounter_timer.setInterval(850)
        self.encounter_timer.timeout.connect(self.check_encounters)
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
        mode.host_view.loadFinished.connect(lambda _ok: self._notify_web_hidden(self.pets_hidden))

    def page_changed(self, index):
        self.detach_room()
        self.sync(None, None)

    def room_visibility(self, visible):
        if self.stopping:
            return
        if visible:
            self.restore_pet = self.restore_pet or self.pet.isVisible()
            self.bubble.hide()
            self.clear_encounter_bubbles()
            self.set_pets_visible(False)
            self.toggle.setEnabled(False)
        else:
            self.toggle.setEnabled(not self.waiting)
            if self.restore_pet and not self.stopping:
                self.set_pets_visible(True, "idle")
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
        if self.mode and getattr(self.mode, "host_view", None):
            self.mode.host_view.update()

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
          const g=ui.state.identity.growth;
          const keys=[event.kind,'weekly_'+event.kind];
          const relevant=[...(g.daily||[]),...(g.weekly||[])].filter(t=>keys.includes(t.key));
          if(relevant.length&&relevant.every(t=>t.done))return;
          const result=await api('/growth/event','POST',event);
          if(result.changed)await poll();
        })(""" + event + """).catch(()=>{ /* Task service unavailable, keep the pet responsive. */ });
        """)

    def pets(self):
        return (self.pet, *self.extra_pets.values())

    def set_pets_visible(self, visible, action="idle"):
        for pet in self.pets():
            if visible:
                pet.act(action)
                pet.timer.start()
                pet.show()
            else:
                pet.timer.stop()
                pet.hide()

    def remove_extra(self, key):
        self._hide_encounter_bubble(key)
        pet = self.extra_pets.pop(key)
        pet.timer.stop()
        pet.hide()
        # A connected Frog interprets close as a request to hide the whole group.
        pet.companion = None
        pet.close()
        pet.deleteLater()
        if not self.extra_pets and self.encounter_timer.isActive():
            self.encounter_timer.stop()

    def _hide_encounter_bubble(self, key: str):
        timer = self._encounter_timers.pop(key, None)
        if timer:
            timer.stop()
            timer.deleteLater()
        label = self._encounter_bubbles.pop(key, None)
        if label:
            label.hide()
            label.deleteLater()

    def clear_encounter_bubbles(self):
        for key in list(self._encounter_bubbles):
            self._hide_encounter_bubble(key)

    def _show_encounter_bubble(self, pet, text: str):
        key = getattr(pet, "character", "milk_frog")
        self._hide_encounter_bubble(key)
        label = QLabel(text, None)
        label.setWindowFlags(
            Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
        )
        label.setAttribute(Qt.WA_ShowWithoutActivating)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)
        label.setAttribute(Qt.WA_TranslucentBackground)
        label.setStyleSheet(
            "QLabel{background:#fff8db;color:#1d5446;border:1.5px solid #e7c86b;"
            "border-radius:14px;padding:5px 11px;font-size:13px;font-weight:600;}"
        )
        label.adjustSize()
        rect = pet.frameGeometry()
        area = pet.screen().availableGeometry() if pet.screen() else QApplication.primaryScreen().availableGeometry()
        x = rect.center().x() - label.width() // 2
        y = rect.top() - label.height() - 4
        if y < area.top():
            y = rect.bottom() + 4
        label.move(
            max(area.left(), min(x, area.right() - label.width())),
            max(area.top(), min(y, area.bottom() - label.height())),
        )
        label.show()
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda k=key: self._hide_encounter_bubble(k))
        timer.start(2800)
        self._encounter_bubbles[key] = label
        self._encounter_timers[key] = timer

    def check_encounters(self):
        if self.stopping or self.waiting or (self.chat and self.chat.isVisible()):
            return
        visible = [
            p for p in self.pets()
            if p.isVisible() and not p.quiet and not p.down and not p.menu_open
        ]
        if len(visible) < 2:
            return
        now = time.monotonic()
        for i, a in enumerate(visible):
            ca = getattr(a, "character", "milk_frog")
            if now - self._encounter_pet_cd.get(ca, 0.0) < 7.0:
                continue
            ra = a.frameGeometry()
            for b in visible[i + 1:]:
                cb = getattr(b, "character", "milk_frog")
                if ca == cb or now - self._encounter_pet_cd.get(cb, 0.0) < 7.0:
                    continue
                pair = frozenset((ca, cb))
                if now - self._encounter_cooldown.get(pair, 0.0) < 14.0:
                    continue
                rb = b.frameGeometry()
                dx = ra.center().x() - rb.center().x()
                dy = ra.center().y() - rb.center().y()
                if dx * dx + dy * dy <= 195 * 195 or ra.adjusted(-12, -12, 12, 12).intersects(rb):
                    self._encounter_cooldown[pair] = now
                    self._encounter_pet_cd[ca] = now
                    self._encounter_pet_cd[cb] = now
                    self._trigger_encounter(a, b)
                    return

    def _trigger_encounter(self, a, b):
        ca = getattr(a, "character", "milk_frog")
        cb = getattr(b, "character", "milk_frog")
        turn = self._encounter_turn
        self._encounter_turn += 1
        line_a, line_b = encounter_lines(ca, cb, turn)
        act_a, act_b = ENCOUNTER_ACTIONS[turn % len(ENCOUNTER_ACTIONS)]
        side_a = 1 if b.frameGeometry().center().x() >= a.frameGeometry().center().x() else -1
        if a.action in ("idle", "glance", "nap") and not a.glide:
            a.act(act_a, side_a)
        if b.action in ("idle", "glance", "nap") and not b.glide:
            b.act(act_b, -side_a)
        self._show_encounter_bubble(a, line_a)
        self._show_encounter_bubble(b, line_b)

    def place_extra(self, pet):
        screen = self.pet.screen()
        occupied = [other.geometry() for other in self.pets()]
        dx, dy = max(220, pet.width()), max(220, pet.height())
        best, least = None, float("inf")
        for row in (0, -1, -2, 1, 2):
            for col in (0, -1, -2, -3, -4, -5, 1, 2, 3, 4, 5):
                pos = pet.bounded(self.pet.pos() + QPoint(col * dx, row * dy), screen)
                rect = QRect(pos, pet.size())
                overlap = 0
                for other in occupied:
                    shared = rect.intersected(other)
                    overlap += shared.width() * shared.height()
                if not overlap:
                    pet.move(pos)
                    return
                if overlap < least:
                    best, least = pos, overlap
        pet.move(best)

    def sync_extras(self, growth):
        now = time.monotonic()
        for k in [k for k, exp in self._pending_hide.items() if exp <= now]:
            self._pending_hide.pop(k, None)
        active = growth.get("active_character", "milk_frog")
        raw_keys = growth.get("desktop_characters", []) if growth.get("multi_pet_unlocked") else []
        keys = [k for k in raw_keys if k not in self._pending_hide]
        for key in list(self.extra_pets):
            if key == active or key not in keys:
                self.remove_extra(key)
        for key in keys:
            if key == active:
                continue
            pet = self.extra_pets.get(key)
            new = pet is None
            if new:
                pet = DesktopFrog(trial=self.trial, companion=self)
            # Frog.growth selects its active character and checks bounce eligibility.
            pet.growth = dict(growth, active_character=key)
            if pet.character != key:
                pet.set_character(key)
            pet.quiet = self.pet.quiet
            if pet.sound != self.pet.sound:
                pet.sound = self.pet.sound
            if new:
                self.place_extra(pet)
                self.extra_pets[key] = pet
                if self.pet.isVisible() and not self.pets_hidden:
                    pet.show()
                else:
                    pet.timer.stop()
        if not self.trial:
            if self.extra_pets and not self.encounter_timer.isActive():
                self.encounter_timer.start()
            elif not self.extra_pets and self.encounter_timer.isActive():
                self.encounter_timer.stop()

    def sync(self, owner, state):
        if self.stopping:
            return
        self.pet.growth = state.get("growth") if state and owner else None
        self.sync_extras(self.pet.growth or {})
        if self.pet.growth:
            key = self.pet.growth.get("active_character", "milk_frog")
            if key not in self._pending_hide:
                if getattr(self.pet, "character", None) != key and hasattr(self.pet, "set_character"):
                    self.pet.set_character(key)
                if self.chat and self.chat.room.character != key:
                    self.chat.set_character(key)
            if not self.waiting:
                self.toggle.setText(("显示" if self.pets_hidden else "隐藏") + self.pet.profile[0])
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
            for pet in self.pets():
                pet.quiet = False
        if not context:
            return
        if self.guided or owner == "locked" or self.waiting:
            pending = owner == "locked" or (self.guided and bool(state.get("setup_pending")))
            if pending != self.waiting:
                self.waiting = pending
                self.chat_action.setEnabled(not pending)
                self.toggle.setEnabled(not pending)
                if pending:
                    self.set_pets_visible(False)
                    self.bubble.hide()
                elif not self.chat or not self.chat.isVisible():
                    self.set_pets_visible(True, "wave")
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
        for pet in self.pets():
            pet.quiet = quiet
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

    def _play_alarm_chime(self, urgent: bool = True):
        """Play a gentle, clear chime asynchronously so broadcast reminders are noticed."""
        if self.trial or self.stopping or sys.platform != "win32":
            return
        try:
            import io, math, struct, wave, winsound
            cache_key = "_chime_urgent" if urgent else "_chime_soft"
            wav_bytes = getattr(self, cache_key, None)
            if wav_bytes is None:
                sr = 22050
                notes = [(587.33, 0.00, 0.18, 0.30), (783.99, 0.14, 0.22, 0.34), (1046.50, 0.29, 0.42, 0.38)] if urgent else [(659.25, 0.00, 0.16, 0.22), (880.00, 0.13, 0.28, 0.24)]
                total = int(sr * (0.76 if urgent else 0.46))
                buf = [0.0] * total
                for freq, start, dur, amp in notes:
                    i0 = int(start * sr)
                    n = min(total - i0, int(dur * sr))
                    for i in range(n):
                        t = i / sr
                        env = min(1.0, t / 0.015) * math.exp(-t * 5.2)
                        val = (0.72 * math.sin(2 * math.pi * freq * t) + 0.28 * math.sin(2 * math.pi * freq * 2 * t)) * amp * env
                        buf[i0 + i] += val
                bio = io.BytesIO()
                with wave.open(bio, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(sr)
                    pcm = b"".join(struct.pack("<h", max(-32767, min(32767, int(v * 32767)))) for v in buf)
                    wf.writeframes(pcm)
                wav_bytes = bio.getvalue()
                setattr(self, cache_key, wav_bytes)
            winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
        except Exception:
            pass

    def show_hint(self,hint,page,badge,action,duration_ms=10000):
        self.destination = page
        asset = Path(__file__).parent/"static"/"milk"/"icons"/(badge+".png")
        self.bubble.setIcon(QIcon(str(asset)))
        self.bubble.setText("  "+hint+"   ›")
        self.bubble.adjustSize()
        self.position_bubble()
        self.bubble.show()
        self.timeout.start(duration_ms)
        if not self.pet.quiet and self.pet.action=="idle" and not self.pet.down and not self.pet.menu_open:
            self.pet.act(action)

    def notify(self, reminder):
        if self.stopping:
            return
        kind = reminder.get("kind")
        message = kind == "peer_message"
        alarm = kind == "covenant_alarm"
        raw_text = (reminder.get("message") or "").strip()
        if alarm and raw_text:
            short = raw_text if len(raw_text) <= 28 else raw_text[:27] + "…"
            hint = short
        else:
            hint = "有舍友给你留言了" if message else "收到一条公约提醒"
        self._play_alarm_chime(urgent=alarm)
        if not self.pet.isVisible():
            title = "宿伴 · 舍友留言" if message else ("宿伴 · 公约定时广播" if alarm else "宿伴")
            self.tray.showMessage(title, raw_text or hint, QSystemTrayIcon.Information, 12000)
            return
        if self.bubble.isVisible() and self.destination=="inbox" and not alarm:
            hint = "有多条新提醒"
        self.show_hint(
            hint,
            "inbox",
            "message" if message else "reminder",
            "wave" if (message or alarm) else "tilt",
            duration_ms=15000 if alarm else 10000,
        )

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

    def _notify_web_hidden(self, hidden: bool):
        if self.stopping or not self.mode or self.mode.member is not None:
            return
        view = getattr(self.mode, "host_view", None)
        if not view:
            return
        flag = "true" if hidden else "false"
        view.page().runJavaScript(
            f"(() => {{ window.soulbandDesktopHidden = {flag}; if (typeof render === 'function' && typeof ui !== 'undefined' && ui.state) render(); }})()"
        )

    def _request_desktop_toggle(self, key: str):
        if self.stopping or not self.mode or self.mode.member is not None:
            self._pending_hide.pop(key, None)
            return
        view = getattr(self.mode, "host_view", None)
        if not view:
            self._pending_hide.pop(key, None)
            return
        def done(_result=None):
            self._pending_hide.pop(key, None)
        view.page().runJavaScript("""
        (async key => {
          if (typeof ui === 'undefined' || ui.member !== 'm1' || !ui.state?.identity?.growth) return false;
          try {
            await api('/growth/desktop/toggle', 'POST', {key});
            await poll();
            return true;
          } catch (e) {
            return false;
          }
        })(""" + json.dumps(key) + """)
        """, done)

    def show_pet_from_ui(self, key: str = ""):
        if self.stopping or self.waiting:
            return
        self.pets_hidden = False
        if not (self.chat and self.chat.isVisible() and not self.chat.isWindow()):
            self.set_pets_visible(True, "idle")
        self.toggle.setText("隐藏" + self.pet.profile[0])
        self._notify_web_hidden(False)

    def hide_pet(self, pet=None):
        if pet is not None and self.extra_pets:
            key = getattr(pet, "character", None)
            if key:
                self._pending_hide[key] = time.monotonic() + 5.0
                if pet is not self.pet and key in self.extra_pets:
                    self.remove_extra(key)
                    if isinstance(self.pet.growth, dict):
                        cur = list(self.pet.growth.get("desktop_characters") or [])
                        self.pet.growth = dict(self.pet.growth, desktop_characters=[k for k in cur if k != key])
                    self._request_desktop_toggle(key)
                    return
                if pet is self.pet:
                    desktop_list = list((self.pet.growth or {}).get("desktop_characters") or [])
                    next_key = next((k for k in desktop_list if k != key and k in self.extra_pets), None)
                    if next_key is None:
                        next_key = next(iter(self.extra_pets))
                    extra = self.extra_pets[next_key]
                    extra_pos = extra.pos()
                    self.bubble.hide()
                    self._hide_encounter_bubble(key)
                    self._hide_encounter_bubble(next_key)
                    self.remove_extra(next_key)
                    if isinstance(self.pet.growth, dict):
                        new_desktop = [k for k in desktop_list if k != key]
                        if next_key not in new_desktop:
                            new_desktop.insert(0, next_key)
                        self.pet.growth = dict(self.pet.growth, active_character=next_key, desktop_characters=new_desktop)
                    self.pet.set_character(next_key)
                    self.pet.move(extra_pos)
                    if not self.pet.isVisible():
                        self.pet.show()
                    self.toggle.setText("隐藏" + self.pet.profile[0])
                    self._request_desktop_toggle(key)
                    return
        self.pets_hidden = True
        self.bubble.hide()
        self.clear_encounter_bubbles()
        self.set_pets_visible(False)
        self.toggle.setText("显示" + self.pet.profile[0])
        self._notify_web_hidden(True)
        if not self.tray.isSystemTrayAvailable():
            self.open_window()

    def toggle_pet(self):
        if self.waiting:
            return
        if self.pet.isVisible():
            self.hide_pet()
        else:
            self.show_pet_from_ui()

    def eventFilter(self, obj, event):
        if obj is self.pet and event.type() in (QEvent.Move, QEvent.Resize) and self.bubble.isVisible():
            self.position_bubble()
        if obj is self.window and not self.stopping and (
                event.type() == QEvent.Show or
                event.type() == QEvent.WindowActivate or
                event.type() == QEvent.WindowStateChange and not self.window.isMinimized()):
            self.pet.resume_audio()
            if self.mode and getattr(self.mode, "host_view", None):
                self.mode.host_view.update()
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
        self.encounter_timer.stop()
        self.clear_encounter_bubbles()
        self.detach_room()
        if self.chat:
            self.chat.close()
        self.bubble.hide()
        self.timeout.stop()
        for key in list(self.extra_pets):
            self.remove_extra(key)
        self.pet.timer.stop()
        self.pet.close()
        self.tray.hide()

    stop = close = shutdown
