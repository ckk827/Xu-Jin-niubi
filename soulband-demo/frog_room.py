"""The room uses the pet's original articulated artwork and its own motion clock."""
from pathlib import Path
import random
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap, QPainterPath
from math import hypot, sin, pi
from PySide6.QtGui import QRadialGradient, QRegion, QPen, QFont, QTransform, QLinearGradient
from PySide6.QtWidgets import QWidget, QAbstractButton, QDialog, QLabel, QPushButton, QVBoxLayout, QHBoxLayout, QFrame
from Milk_Frog_Qt.frog import clock, DURATION, curve, TouchSequence, Footsteps, STEP_MS


class RoomItem(QAbstractButton):
    """One silhouette drives both hit testing and the hover outline."""
    def __init__(self, room, name, invitation, activate):
        super().__init__(room)
        self.setAccessibleName(name)
        self.setAccessibleDescription(invitation)
        self.invitation = invitation
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.clicked.connect(activate)
        self.highlight = False
        self.outline = QPainterPath()
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.invite)

    def set_shape(self, shape):
        box = shape.boundingRect().adjusted(-6,-6,6,6).toAlignedRect()
        self.setGeometry(box)
        self.outline = shape.translated(-box.x(), -box.y())
        # Include the outward stroke but exclude the corners of the widget.
        from PySide6.QtGui import QPainterPathStroker
        stroke = QPainterPathStroker()
        stroke.setWidth(10)
        mask = self.outline.united(stroke.createStroke(self.outline))
        self.setMask(QRegion(mask.toFillPolygon().toPolygon()))
        self.update()

    def hitButton(self, pos):
        return self.isEnabled() and self.outline.contains(QPointF(pos))

    def highlight_item(self, active):
        self.highlight = active
        self.delay.stop()
        if active:
            self.delay.start(300)
        elif self.parentWidget().speaker is self:
            self.parentWidget().speaker = None
            self.parentWidget().update()
        self.update()

    def invite(self):
        if self.isVisible() and self.highlight:
            self.parentWidget().speaker = self
            self.parentWidget().update()

    def enterEvent(self, event):
        self.highlight_item(True)

    def leaveEvent(self, event):
        self.highlight_item(False)

    def focusInEvent(self, event):
        if event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason):
            self.highlight_item(True)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.highlight_item(False)
        super().focusOutEvent(event)

    def hideEvent(self, event):
        self.highlight_item(False)
        super().hideEvent(event)

    def paintEvent(self, event):
        if self.highlight:
            with QPainter(self) as p:
                p.setRenderHint(QPainter.Antialiasing)
                for width, color in ((9, QColor(255,217,0,55)), (5, QColor(255,220,0,135)),
                                     (3, QColor("#ffed21"))):
                    p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                    p.drawPath(self.outline)


# Foot contacts in the original 1254px room artwork.
RUNGS = ((721,819),(712,688),(704,604),(691,522),(675,438),(654,357))
CLIMB_MS = 420 * (len(RUNGS)-1)
BED_PHASES = ("climb", "tuck", "sleep", "wake", "descend")
FURNITURE = ("mount", "playing", "dismount", "watch") + BED_PHASES


NOTE_RECT = QRectF(696, 30, 124, 102)
ALBUM_RECT = QRectF(708, 190, 118, 132)

POPUP_STYLE = """
QDialog { background: #f8f7ef; }
QLabel { color: #244b42; font: 14px "Microsoft YaHei UI"; }
QLabel#popupTitle { font-size: 19px; font-weight: 600; color: #205a49; }
QLabel#popupHint { color: #5d7468; font-size: 12px; }
QLabel#emptyBox { background: #fff7d6; color: #5d7468; border: 1px solid #eddc9b; border-radius: 12px; padding: 12px; }
QFrame#popupCard { background: #fffdf0; border: 1px solid #eadfbc; border-radius: 12px; }
QLabel#taskTitle { font-weight: 600; color: #244b42; }
QLabel#taskMeta { color: #5d7468; font-size: 12px; }
QLabel#taskDone { background: #dff0d8; color: #2f6a4d; border-radius: 8px; padding: 2px 8px; font-size: 12px; }
QLabel#taskPending { background: #ffe6b8; color: #855a14; border-radius: 8px; padding: 2px 8px; font-size: 12px; }
QLabel#memoryText { color: #244b42; }
QPushButton { background: #f9ebbd; border: 0; border-radius: 11px; padding: 8px 14px; color: #244b42; font: 14px "Microsoft YaHei UI"; }
QPushButton:hover { background: #f8dc83; }
QPushButton#primary { background: #246552; color: white; }
QPushButton#primary:hover { background: #317963; }
"""


def duty_entries(state, today=None):
    """Today's public duty/task entries, read-only from shared state."""
    if not isinstance(state, dict):
        return []
    if today is None:
        try:
            import storage
            today = storage.business_now(state).date().isoformat()
        except Exception:
            today = datetime.now().date().isoformat()
    today = str(today)
    members = {m.get("id"): m.get("name") for m in state.get("members", []) or [] if isinstance(m, dict)}
    entries = []
    for task in state.get("tasks", []) or []:
        if not isinstance(task, dict):
            continue
        due = str(task.get("due", "")).strip()
        if due not in ("今天", today):
            continue
        owner = task.get("owner")
        name = members.get(owner) if owner is not None else None
        entries.append({
            "title": str(task.get("title") or "公共任务").strip() or "公共任务",
            "owner": str(name).strip() if name else "未指定",
            "done": bool(task.get("done")),
        })
    return entries


def filter_room_memories(rows):
    """Keep only explicitly room-public memories; never personal or short."""
    result = []
    for row in rows or ():
        if isinstance(row, dict):
            data = row
        elif hasattr(row, "keys"):
            data = {key: row[key] for key in row.keys()}
        elif isinstance(row, (tuple, list)) and len(row) >= 4:
            data = {"id": row[0], "owner": row[1], "kind": row[2], "text": row[3]}
        else:
            continue
        if data.get("kind") != "room":
            continue
        text = data.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        result.append({"id": data.get("id"), "owner": data.get("owner"),
                       "kind": "room", "text": text.strip()})
    return result


def load_today_duty():
    import storage
    state = storage.read()
    try:
        today = storage.business_now(state).date().isoformat()
    except Exception:
        today = datetime.now().date().isoformat()
    return duty_entries(state, today)


def load_room_memories():
    """Read frog_memories without writes; only room-public rows can leave this function."""
    import time
    try:
        import storage
        with storage.LOCK, storage.connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='frog_memories'"
            ).fetchone()
            if not exists:
                return []
            rows = conn.execute(
                "SELECT id, owner, kind, text FROM frog_memories "
                "WHERE kind = 'room' AND (expires IS NULL OR expires > ?) ORDER BY updated DESC",
                (time.time(),),
            ).fetchall()
    except Exception:
        return None
    return filter_room_memories([
        {"id": row[0], "owner": row[1], "kind": row[2], "text": row[3]} for row in rows
    ])


SIGNATURES = {
    "milk_frog": "dance", "milk_egg": "wobble_hatch", "milk_dog": "wag_hop",
    "milk_capy": "splash_wave", "milk_mouse": "nibble_cheese", "soy_milk": "boss_spin",
}


class FrogRoom(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.character = "milk_frog"
        self.touch = TouchSequence()
        self.steps = Footsteps()
        self.setMinimumSize(300, 310)
        self.update_room_description()
        self.setMouseTracking(True)
        self.scene = QPixmap(str(Path(__file__).parent / "static/milk/pond-room.png"))
        self.speaker = None
        self.dance_button = RoomItem(self, "拿篮球跳舞", "陪我打球？", self.start_game)
        self.computer = RoomItem(self, "奶蛙的电脑", "想看我跳荷叶吗？", self.visit_computer)
        self.bed = RoomItem(self, "奶蛙的床铺", "陪我打个盹？", self.visit_bed)
        self.balcony = RoomItem(self, "阳台", "陪我看看荷塘？", self.visit_balcony)
        self.duty_note = RoomItem(self, "今日值日便签", "看看今天谁值日？", self.open_duty_note)
        self.memory_album = RoomItem(self, "寝室回忆相册", "翻翻我们的寝室回忆？", self.open_memory_album)
        self.items = (self.bed, self.computer, self.dance_button, self.balcony, self.duty_note, self.memory_album)
        # Autonomous visits call the action directly and are not user interactions.
        for item in (self.bed, self.computer, self.dance_button, self.balcony):
            item.clicked.connect(self.pet.record_play)
        self.duty_dialog = None
        self.album_dialog = None
        self.autonomous = False
        self.listened = False
        self.last_visit = None
        self.next_visit = 0
        self.light = None
        self.light_timer = QTimer(self)
        self.light_timer.setInterval(60000)
        self.light_timer.timeout.connect(self.refresh_light)
        self.pending = None
        self.phase = None
        self.y = 470
        self.duration = 0
        self.background = QPixmap()
        self.x = self.target = self.origin = 300
        self.direction = 1
        self.pose = None
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.step)
        self.react("wave")

    def update_room_description(self):
        ball = "点篮球跳舞，" if self.character == "milk_frog" else ""
        self.setAccessibleName(f"奶蛙的荷塘小屋，点奶蛙互动，点地毯走动，{ball}点电脑看奶蛙玩游戏，点床铺打盹，点阳台看荷塘，点便签看今日值日，点相册看寝室回忆")

    def set_character(self, key):
        key = key if key in SIGNATURES else "milk_frog"
        if self.character == key:
            return
        self.character = key
        self.update_room_description()
        self.dance_button.setEnabled(key == "milk_frog")
        self.dance_button.setVisible(key == "milk_frog" and self.phase is None)
        self.pose = self.previous = None
        if self.phase in ("approach", "pickup", "carry", "perform"):
            self.react("idle")
        self.build_background()
        self.update()

    def showEvent(self, event):
        self.next_visit = clock() + random.randint(18000,28000)
        self.refresh_light()
        self.light_timer.start()
        self.pet.resume_audio()
        self.timer.start()

    def hideEvent(self, event):
        self.listened = False
        self.autonomous = False
        self.timer.stop()
        self.light_timer.stop()
        for name in ("duty_dialog", "album_dialog"):
            dialog = getattr(self, name, None)
            if dialog is not None:
                try:
                    dialog.close()
                except RuntimeError:
                    pass
        self.touch = TouchSequence()
        if self.phase:
            self.phase = None
            self.pending = None
            self.react("idle")

    def resizeEvent(self, event):
        center, radius = self.ball_home()
        path = QPainterPath()
        path.addEllipse(center, radius+1, radius+1)
        self.dance_button.set_shape(path)
        # Trace the curved CRT shell in the plate's native coordinates.
        casing = QPainterPath(QPointF(183,509))
        casing.cubicTo(166,410,195,379,285,379)
        casing.cubicTo(355,379,374,400,376,500)
        casing.cubicTo(377,532,358,535,323,535)
        casing.lineTo(218,535)
        casing.quadTo(188,535,183,509)
        casing.closeSubpath()
        transform = QTransform.fromScale(self.width()/1254,self.height()/1254)
        self.computer.set_shape(transform.map(casing))

        bedding = QPainterPath(QPointF(123,217))
        bedding.cubicTo(117,204,108,147,117,144)
        bedding.quadTo(159,136,211,149)
        bedding.quadTo(265,149,285,158)
        bedding.quadTo(304,174,315,204)
        bedding.cubicTo(390,180,503,163,567,195)
        bedding.cubicTo(632,209,636,276,641,319)
        bedding.quadTo(643,345,601,334)
        bedding.cubicTo(605,373,553,377,553,342)
        bedding.cubicTo(553,302,504,353,500,298)
        bedding.cubicTo(492,206,479,215,346,211)
        bedding.quadTo(187,208,123,217)
        bedding.closeSubpath()
        self.bed.set_shape(transform.map(bedding))
        # Keep the original rail and quilt in front of the sleeping frog.
        cover = QPainterPath(QPointF(60,236))
        cover.cubicTo(150,206,215,211,315,211)
        cover.lineTo(315,204)
        cover.quadTo(382,183,495,177)
        cover.lineTo(495,430)
        cover.lineTo(60,430)
        cover.closeSubpath()
        self.cover = transform.map(cover)

        pane = QPainterPath(QPointF(882,511))
        pane.lineTo(882,284)
        pane.cubicTo(882,134,970,107,1180,70)
        pane.lineTo(1180,706)
        pane.lineTo(934,685)
        pane.quadTo(882,682,882,607)
        pane.closeSubpath()
        self.balcony.set_shape(transform.map(pane))
        note = QPainterPath()
        note.addRoundedRect(NOTE_RECT, 10, 10)
        self.duty_note.set_shape(transform.map(note))
        album = QPainterPath()
        album.addRoundedRect(ALBUM_RECT, 10, 10)
        self.memory_album.set_shape(transform.map(album))

    def _popup(self, title):
        dialog = QDialog(self, Qt.Dialog | Qt.WindowCloseButtonHint)
        dialog.setWindowTitle(title)
        dialog.setStyleSheet(POPUP_STYLE)
        dialog.setFixedWidth(400)
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        return dialog

    def _open_popup(self, attr, dialog):
        old = getattr(self, attr, None)
        if old is not None:
            try:
                old.close()
            except RuntimeError:
                pass
        setattr(self, attr, dialog)
        dialog.finished.connect(lambda _result=0, name=attr, shown=dialog: self._popup_closed(name, shown))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _popup_closed(self, attr, dialog):
        if getattr(self, attr, None) is dialog:
            setattr(self, attr, None)

    def open_affairs(self):
        companion = getattr(self.pet, "companion", None)
        leave = getattr(companion, "leave_room", None)
        if callable(leave):
            leave("affairs")

    def open_duty_note(self):
        dialog = self._popup("今日值日便签 · 宿伴")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        title = QLabel("今日值日便签")
        title.setObjectName("popupTitle")
        layout.addWidget(title)
        hint = QLabel("只读查看当前寝室的今日值日与公共任务")
        hint.setObjectName("popupHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        try:
            entries = load_today_duty()
        except Exception:
            entries = None
        if entries is None:
            message = QLabel("暂时读不到今日轮值")
            message.setObjectName("emptyBox")
            message.setWordWrap(True)
            layout.addWidget(message)
        elif not entries:
            message = QLabel("今天暂时没有值日或公共任务，轻松一下吧。")
            message.setObjectName("emptyBox")
            message.setWordWrap(True)
            layout.addWidget(message)
        else:
            for entry in entries:
                card = QFrame()
                card.setObjectName("popupCard")
                box = QVBoxLayout(card)
                box.setContentsMargins(12, 9, 12, 9)
                box.setSpacing(4)
                top = QHBoxLayout()
                top.setSpacing(8)
                name = QLabel(entry["title"])
                name.setObjectName("taskTitle")
                name.setWordWrap(True)
                status = QLabel("已完成" if entry["done"] else "待完成")
                status.setObjectName("taskDone" if entry["done"] else "taskPending")
                status.setAlignment(Qt.AlignCenter)
                top.addWidget(name, 1)
                top.addWidget(status)
                box.addLayout(top)
                meta = QLabel("负责人：" + entry["owner"])
                meta.setObjectName("taskMeta")
                box.addWidget(meta)
                layout.addWidget(card)
        footer = QHBoxLayout()
        footer.addStretch(1)
        close_button = QPushButton("关掉")
        close_button.setAutoDefault(False)
        close_button.clicked.connect(dialog.close)
        go_button = QPushButton("去共同生活查看")
        go_button.setObjectName("primary")
        go_button.setAutoDefault(False)
        def go_affairs():
            self.open_affairs()
            dialog.close()
        go_button.clicked.connect(go_affairs)
        footer.addWidget(close_button)
        footer.addWidget(go_button)
        layout.addLayout(footer)
        dialog.adjustSize()
        self._open_popup("duty_dialog", dialog)

    def open_memory_album(self):
        dialog = self._popup("寝室回忆相册 · 宿伴")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        title = QLabel("寝室回忆相册")
        title.setObjectName("popupTitle")
        layout.addWidget(title)
        hint = QLabel("只展示已公开给全寝室的回忆，个人与短期记忆不会显示在这里。")
        hint.setObjectName("popupHint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        try:
            memories = load_room_memories()
        except Exception:
            memories = None
        if memories is None:
            message = QLabel("暂时读不到寝室回忆，请稍后再试")
            message.setObjectName("emptyBox")
            message.setWordWrap(True)
            layout.addWidget(message)
        elif not memories:
            message = QLabel("还没有共享的寝室回忆，去聊天里保存并公开给寝室吧")
            message.setObjectName("emptyBox")
            message.setWordWrap(True)
            layout.addWidget(message)
        else:
            for memory in memories:
                card = QFrame()
                card.setObjectName("popupCard")
                box = QVBoxLayout(card)
                box.setContentsMargins(12, 10, 12, 10)
                label = QLabel(memory["text"])
                label.setObjectName("memoryText")
                label.setWordWrap(True)
                label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                box.addWidget(label)
                layout.addWidget(card)
        footer = QHBoxLayout()
        footer.addStretch(1)
        close_button = QPushButton("关掉")
        close_button.setAutoDefault(False)
        close_button.clicked.connect(dialog.close)
        footer.addWidget(close_button)
        layout.addLayout(footer)
        dialog.adjustSize()
        self._open_popup("album_dialog", dialog)

    def ball_home(self):
        return QPointF(.078*self.width(), .604*self.height()), min(self.width(),self.height())*.041

    def draw_invitation(self, p, x, y, scale):
        text = self.speaker.invitation
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(15)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        metrics = p.fontMetrics()
        width, height = metrics.horizontalAdvance(text)+32, metrics.height()+16
        left = max(7, min(x-width/2, self.width()-width-7))
        bottom = max(height+8, y-194*scale-19)
        box = QRectF(left,bottom-height,width,height)
        bubble = QPainterPath()
        bubble.addRoundedRect(box, 17, 17)
        tip = QPainterPath(QPointF(x-10,bottom-2))
        tip.quadTo(x-6,bottom+5,x,bottom+10)
        tip.quadTo(x+3,bottom+4,x+8,bottom-2)
        tip.closeSubpath()
        bubble = bubble.united(tip)
        p.fillPath(bubble.translated(0,3), QColor(68,54,8,43))
        p.setBrush(QColor("#fffcec"))
        p.setPen(QPen(QColor("#ffc92e"), 2))
        p.drawPath(bubble)
        p.setPen(QColor("#205a49"))
        p.drawText(box, Qt.AlignCenter, text)

    def leave_furniture(self, action, target=None):
        self.pending = (action, target)
        if self.phase == "watch":
            elapsed = clock()-self.start
            if elapsed < self.duration-730:
                self.start = clock()-self.duration+min(730,elapsed)
        elif self.phase in ("playing","sleep"):
            self.advance()
        elif self.phase in ("climb","tuck"):
            # Reverse along the same track without jumping to the top.
            elapsed = min(self.duration, clock()-self.start)
            self.phase = "descend" if self.phase == "climb" else "wake"
            self.start = clock() - (self.duration-elapsed)

    def chat_started(self):
        # Never interrupt a visit explicitly requested by the user.
        self.next_visit = clock() + 30000
        if self.autonomous:
            self.react("idle")

    def chat_reply(self, action):
        self.next_visit = clock() + 30000
        self.react(action)

    def react(self, action):
        self.autonomous = False
        if self.phase in FURNITURE:
            self.leave_furniture(action)
            return
        if action == "dance":
            if self.character == "milk_frog":
                self.phase = None
                self.start_game()
                return
            action = SIGNATURES[self.character]
        self.phase = None
        for item in self.items:
            item.setVisible(item is not self.dance_button or self.character == "milk_frog")
        self.begin(action)

    def begin(self, action):
        if getattr(self, "action", None) == "dance":
            self.pet.stop_dance()
        self.previous = self.pose
        self.timer.setInterval(16)
        self.action = action if action in DURATION else "idle"
        self.start = clock()
        self.pet.play_effect(self.action)
        self.duration = DURATION.get(self.action, 0)
        self.next_move = self.start + self.duration + random.randint(2400, 4800)
        self.update()

    def walk(self, target, depth=470):
        self.origin, self.from_y = self.x, self.y
        self.target, self.to_y = max(100, min(target, 500)), max(392, min(depth, 540))
        self.direction = 1 if self.target > self.x else -1
        self.steps.last = -1
        self.begin("walk")
        distance = hypot(self.target-self.x, self.to_y-self.y)
        self.duration = max(420, round(260 + distance * 6.4))
        self.next_move = self.start + self.duration + random.randint(2400, 4800)

    def approach(self, phase, x):
        if self.phase:
            return
        self.next_visit = clock() + random.randint(55000,85000)
        for item in self.items:
            item.hide()
        self.phase = phase
        self.walk(x,392)

    def start_game(self):
        if self.character == "milk_frog":
            self.approach("approach",106)

    def visit_computer(self):
        self.approach("desk",195)

    def visit_bed(self):
        self.approach("bedside",345)

    def visit_balcony(self):
        self.approach("door",438)

    def bed_motion(self, phase, duration):
        self.phase = phase
        self.begin("idle")
        self.duration = duration
        self.steps.last = -1

    def ladder_progress(self, elapsed):
        u = max(0., min(1., elapsed/CLIMB_MS))
        return (1-u if self.phase == "descend" else u) * (len(RUNGS)-1)

    def seat_fraction(self, elapsed):
        if self.phase == "playing":
            return 1.
        if self.phase in ("mount", "dismount"):
            u = curve([0,0,self.duration,1],elapsed)
            return u if self.phase == "mount" else 1-u
        return 0.

    def advance(self):
        self.x, self.y = (self.target, self.to_y) if self.action == "walk" else (self.x, self.y)
        if self.phase == "door":
            self.phase = "watch"
            self.begin("idle")
            self.duration = 6800
        elif self.phase == "bedside":
            self.bed_motion("climb", CLIMB_MS)
        elif self.phase == "climb":
            self.bed_motion("tuck", 1250)
        elif self.phase == "tuck":
            self.phase = "sleep"
            self.begin("nap")
        elif self.phase == "sleep":
            self.bed_motion("wake", 1250)
        elif self.phase == "wake":
            self.bed_motion("descend", CLIMB_MS)
        elif self.phase == "desk":
            self.phase = "mount"
            self.begin("idle")
            self.duration = 660
        elif self.phase == "mount":
            self.phase = "playing"
            self.begin("idle")
            self.duration = 6000
            if self.pending:
                self.advance()
        elif self.phase == "playing":
            self.phase = "dismount"
            self.begin("idle")
            self.duration = 660
        elif self.phase in ("dismount","descend","watch"):
            if self.phase != "watch":
                self.pet.play_effect("land")
            self.phase = None
            if self.pending:
                action, target = self.pending
                self.pending = None
                self.react(action)
                if target:
                    self.walk(*target)
            else:
                self.phase = "return"
                self.walk(300,470)
        elif self.phase == "approach":
            self.phase = "pickup"
            self.begin("idle")
            self.duration = 760
        elif self.phase == "pickup":
            self.phase = "carry"
            self.walk(300, 470)
        elif self.phase == "carry":
            self.phase = "perform"
            self.begin("dance")
        else:
            self.react("idle")

    def visit_weights(self, hour):
        # Computer, balcony, bed. Use local time, just like the pond lighting.
        if hour >= 22 or hour < 7:
            weights = (0, 2, 6)
        elif hour < 10:
            weights = (2, 6, 0)
        elif 12 <= hour < 14:
            weights = (1, 2, 5)
        elif 17 <= hour < 20:
            weights = (2, 6, 1)
        else:
            weights = (5, 3, 1)
        return [0 if i == self.last_visit else w for i,w in enumerate(weights)]

    def idle_activity(self, now, chat):
        self.next_move = now + random.randint(4000,7000)
        if self.pet.quiet or any(item.highlight for item in self.items):
            return
        if chat is not None and (chat.entry.text() or chat.form):
            return
        if self.pet.play and now >= self.next_visit:
            visits = (self.visit_computer, self.visit_balcony, self.visit_bed)
            weights = self.visit_weights(datetime.now().hour)
            self.last_visit = random.choices(range(len(visits)), weights=weights)[0]
            visits[self.last_visit]()
            self.autonomous = True
        elif self.pet.stroll and (not self.pet.play or random.random() < .55):
            self.walk(random.randint(355,455) if self.x < 300 else random.randint(145,245),
                      random.randint(410,515))
            self.autonomous = True
        elif self.pet.play:
            self.begin(random.choice(["glance", "tilt", "stretch"]))
            self.autonomous = True

    def step(self):
        now = clock()
        interval = 40 if self.action == "idle" and not self.phase else 16
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)
        if self.action == "walk":
            self.steps.update(now-self.start, self.duration, self.pet)
            u = max(0, min(1, (now-self.start-125)/(self.duration-250)))
            self.x = self.origin + (self.target-self.origin)*u
            self.y = self.from_y + (self.to_y-self.from_y)*u
        if self.phase in ("climb","descend"):
            rung = int(self.ladder_progress(now-self.start)+.12)
            if self.steps.last != rung:
                if self.steps.last >= 0:
                    self.pet.play_effect(f"step{rung%2}")
                self.steps.last = rung
        if self.duration and now-self.start >= self.duration:
            self.advance()
        if self.action == "dance" and (self.pet.quiet or not self.pet.sound):
            self.pet.stop_dance()
        chat = self.pet.companion.chat
        waiting = chat is not None and chat.queue is not None
        if self.autonomous:
            enabled = self.pet.stroll if not self.phase and self.action == "walk" else self.pet.play
            if waiting or self.pet.quiet or not enabled:
                self.chat_started()
        if not waiting:
            self.listened = False
        if not self.phase and waiting:
            self.next_move = now + 2500
            if self.action == "idle" and not self.pet.quiet and not self.listened:
                self.listened = True
                self.direction = 1
                self.react("tilt")
        elif not self.phase and self.action == "idle" and now >= self.next_move:
            self.idle_activity(now, chat)
        # Include the previous footprint even when a frame was skipped.
        x, y, scale = self.position()
        bounds = QRectF(x-135*scale, y-265*scale, 270*scale, 290*scale).toAlignedRect()
        if self.speaker:
            bounds = bounds.united(QRectF(x-120,y-194*scale-90,240,105).toAlignedRect())
        if self.phase in ("mount","playing","dismount"):
            bounds = bounds.united(self.computer.geometry())
        if self.phase == "watch":
            bounds = bounds.united(self.balcony.geometry())
        if self.phase in ("pickup", "approach"):
            bounds = bounds.united(self.dance_button.geometry())
        if self.phase == "perform" and 10900 <= now-self.start <= 12650:
            bounds = bounds.united(self.rect())
        self.update(bounds.united(getattr(self, "last_bounds", bounds)))
        self.last_bounds = bounds

    def tuck_progress(self, elapsed):
        u = min(1., max(0., elapsed/self.duration))
        return 1-u if self.phase == "wake" else u

    def bed_position(self, elapsed):
        if self.phase in ("climb","descend"):
            progress = self.ladder_progress(elapsed)
            index = min(int(progress), len(RUNGS)-2)
            u = progress-index
            a,b = RUNGS[index:index+2]
            f = u*u*(3-2*u)
            x = a[0]+(b[0]-a[0])*f + 8*sin(pi*progress)
            y = a[1]+(b[1]-a[1])*f - 9*sin(pi*u)
            size = curve([0,.82,3,.53,5,.45],progress)
        else:
            u = 1. if self.phase == "sleep" else self.tuck_progress(elapsed)
            x = curve([0,654,.45,480,1,239],u)
            y = curve([0,357,.42,165,.65,183,1,290],u)
            size = curve([0,.45,.42,.36,1,.42],u)
        return x*self.width()/1254, y*self.height()/1254, size*min(self.width(),self.height())/600

    def position(self):
        if self.phase in BED_PHASES:
            return self.bed_position(clock()-self.start)
        scale = min(self.width(), self.height())/600 * (1 + (self.y-470)*.0023)
        x,y = self.x*self.width()/600, self.y*self.height()/600
        if self.phase == "watch":
            u = curve([0,0,730,1,self.duration-730,1,self.duration,0],clock()-self.start)
            x += (.735*self.width()-x)*u
            y -= .066*self.height()*u
            scale *= 1-.29*u
        seat = self.seat_fraction(clock()-self.start)
        if seat:
            x += (.294*self.width()-x)*seat
            y += (.498*self.height()-y)*seat - 48*scale*sin(pi*seat)
            scale *= 1-.39*seat
        return x,y,scale

    def hit(self, pos):
        x, y, scale = self.position()
        if self.phase == "sleep":
            if self.bed.outline.contains(pos-self.bed.pos()):
                return "wake"
            if self.cover.contains(pos):
                return None
        h = (y-pos.y())/scale
        if abs(x-pos.x()) < 75*scale and 0 <= h <= 200:
            point = QPointF(379+(pos.x()-x)/(.305*scale), 715-h/.305)
            return self.touch.region(point) or "nuzzle"
        if pos.y() > self.height()*.64:
            return "walk"

    def mouseMoveEvent(self, event):
        self.setCursor(Qt.PointingHandCursor if self.hit(event.position()) else Qt.ArrowCursor)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position()
        action = self.hit(pos)
        if action:
            self.next_visit = clock() + 30000
            self.autonomous = False
        if self.phase == "sleep" and action not in (None,"walk"):
            self.advance()
            return
        if action == "walk":
            target = (pos.x()*600/self.width(), pos.y()*600/self.height())
            if self.phase in FURNITURE:
                self.leave_furniture("idle",target)
            else:
                self.react("idle")
                self.walk(*target)
        elif action:
            if action in ("pat", "tickle"):
                self.direction = 1 if pos.x()>self.position()[0] else -1
                action = self.touch.tap(action, clock())
            self.react(action)
            self.pet.record_play()

    mouseDoubleClickEvent = mousePressEvent

    def draw_ball(self, p, t, x, y, scale):
        if self.character != "milk_frog":
            return
        # Coordinates at handoff match the first and last contact in Artwork.dribble.
        center, radius = self.ball_home()
        bx, by = center.x(), center.y()
        angle = -24
        if self.phase == "perform":
            if t < 11000:
                return  # the dancer owns the ball
            elapsed = t-11000
            u = min(1, elapsed/1550)
            v = 1-(1-u)**2
            bx = x-370*scale*.305 + (bx-x+370*scale*.305)*v
            by = y+(by+radius-y)*v
            radius = 66*scale*.305 + (radius-66*scale*.305)*v
            ground = by
            by -= radius
            for start, end, height in ((0,730,0),(730,1150,55),(1150,1410,19),(1410,1550,6)):
                if start <= elapsed < end:
                    f = (elapsed-start)/(end-start)
                    by -= scale*((685-66)*.305*(1-f*f) if not start else height*4*f*(1-f))
            angle = 11000*.21-354*v
        elif self.phase in ("pickup","carry"):
            lift = curve([0,0,270,0,760,1], t) if self.phase=="pickup" else 1
            bx += (x-166*scale*.305-bx)*lift
            by += (y-245*scale*.305-by)*lift
            radius += (66*scale*.305-radius)*lift
            angle *= 1-lift
            if self.phase == "carry":
                turn = curve([0,0,165,1,self.duration-165,1,self.duration,0],t)
                bx += 170*scale*.305*turn
                by += (53-14*sin(t*pi/STEP_MS)**2)*scale*.305*turn
        p.save()
        p.translate(bx, by)
        p.scale(radius/66, radius/66)
        if self.phase not in ("pickup","carry"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(70,40,10,55))
            p.drawEllipse(QPointF(0,(ground-by)*66/radius if self.phase=="perform" else 65),63,10)
        self.pet.art.basketball(p,angle)
        p.restore()

    def draw_monitor(self, p, t):
        p.save()
        p.scale(self.width()/1254,self.height()/1254)
        glass = QPainterPath(QPointF(222,455))
        glass.cubicTo(222,409,234,404,288,404)
        glass.cubicTo(337,404,354,408,354,459)
        glass.cubicTo(354,505,345,506,286,506)
        glass.cubicTo(231,506,222,503,222,455)
        p.setClipPath(glass)
        p.setOpacity(curve([0,0,260,1,5750,1,6000,0],t))
        glow = QRadialGradient(288,450,80)
        glow.setColorAt(0,QColor("#387977"))
        glow.setColorAt(1,QColor("#153d41"))
        p.fillPath(glass,glow)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#a3e6d2"))
        for i in range(7):
            p.drawRect(227+(i*41)%115,419+(i*17)%32,3,3)
        cycle = t%750/750
        for i in range(4):
            x = 257 + (i-cycle)*48
            p.setBrush(QColor("#92db79"))
            p.drawEllipse(QPointF(x,477),16,5)
            p.setBrush(QColor("#5b9faf"))
            p.drawRoundedRect(QRectF(x-12,486,24,2),1,1)
        p.translate(257,473-33*4*cycle*(1-cycle))
        p.setBrush(QColor("#ffe672"))
        p.drawRoundedRect(QRectF(-10,-22,20,22),9,8)
        p.setBrush(QColor("#183d36"))
        for eye in (-5,5):
            p.drawRect(eye,-16,3,4)
        p.restore()

    def refresh_light(self):
        now = datetime.now()
        self.set_light(now.hour + now.minute/60)

    def set_light(self, hour):
        night = curve([0,1,5,1,7,0,18,0,20,1,24,1],hour)
        warm = curve([0,0,5,0,7,1,9,0,16,0,18,1,20,0,24,0],hour)
        light = round(night,2),round(warm,2)
        if light != self.light:
            self.light = light
            self.balcony.invitation = "一起看萤火虫？" if night > .5 else "陪我看看荷塘？"
            self.balcony.setAccessibleDescription(self.balcony.invitation)
            self.background = QPixmap()
            self.update()

    @staticmethod
    def glow(p, x, y, radius, color):
        halo = QRadialGradient(x,y,radius)
        halo.setColorAt(0,color)
        halo.setColorAt(1,QColor(color.red(),color.green(),color.blue(),0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(x,y),radius,radius)

    def draw_light(self, p):
        night, warm = self.light or (0,0)
        if not night and not warm:
            return
        p.save()
        p.scale(self.width()/1254,self.height()/1254)
        area = QRectF(0,0,1254,1254)
        p.fillRect(area,QColor(247,106,38,round(54*warm)))
        p.fillRect(area,QColor(20,30,76,round(119*night)))
        # The outdoor light follows both panes, leaving the wood frame visible.
        sky = QPainterPath(QPointF(882,450))
        sky.lineTo(882,284)
        sky.cubicTo(882,134,970,107,1180,70)
        sky.lineTo(1180,450)
        sky.closeSubpath()
        sky.addRoundedRect(QRectF(1210,70,90,380),22,22)
        tint = QLinearGradient(0,70,0,450)
        tint.setColorAt(0,QColor(255,110,103,round(142*warm)))
        tint.setColorAt(1,QColor(255,193,72,round(32*warm)))
        p.fillPath(sky,tint)
        if night:
            tint.setColorAt(0,QColor(10,24,73,round(214*night)))
            tint.setColorAt(1,QColor(17,67,104,round(70*night)))
            p.fillPath(sky,tint)
            p.setOpacity(night)
            self.glow(p,284,474,245,QColor(255,189,89,103))
            self.glow(p,284,458,100,QColor(153,255,198,88))
            self.glow(p,1016,191,90,QColor(181,223,255,111))
            p.setBrush(QColor("#fff5ca"))
            p.drawEllipse(QPointF(1016,191),29,29)
            for x,y,r in ((931,203,2),(964,162,2),(1080,136,3),(1148,114,2),
                          (1122,173,2),(1067,218,2),(946,251,3),(1232,161,2)):
                p.drawEllipse(QPointF(x,y),r,r)
            self.glow(p,640,956,530,QColor(243,173,109,60))
        p.restore()

    def draw_pond(self, p, t):
        p.save()
        p.scale(self.width()/1254,self.height()/1254)
        fade = curve([0,0,900,1,self.duration-900,1,self.duration,0],t)
        for i,(x,y) in enumerate(((915,486),(1011,470),(963,513))):
            u = (t/1900+i/3)%1
            p.setOpacity(fade*sin(pi*u))
            p.setPen(QPen(QColor(255,254,227,166),1.6))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(x,y),5+21*u,1+4*u)
        if self.light and self.light[0]:
            for i in range(6):
                x = 916+42*i+19*sin(t/630+i)
                y = 324+48*sin(t/860+3*i)
                p.setOpacity(fade*self.light[0]*(.65+.35*sin(t/310+i)))
                self.glow(p,x,y,21,QColor(242,255,102,186))
                p.setBrush(QColor("#ffffb8"))
                p.drawEllipse(QPointF(x,y),3,3)
        p.restore()

    def draw_room_items(self, p):
        p.save()
        p.scale(self.width()/1254,self.height()/1254)
        self.draw_duty_note(p)
        self.draw_memory_album(p)
        p.restore()

    @staticmethod
    def draw_duty_note(p):
        r = NOTE_RECT
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(93, 62, 25, 46))
        p.drawRoundedRect(r.translated(0, 5), 11, 11)
        p.save()
        p.translate(r.center().x(), r.top() + 1)
        p.rotate(-3)
        p.setBrush(QColor(246, 206, 120, 235))
        p.drawRoundedRect(QRectF(-22, -10, 44, 18), 4, 4)
        p.restore()
        paper = QPainterPath()
        paper.addRoundedRect(r, 10, 10)
        p.setBrush(QColor("#fff7d1"))
        p.setPen(QPen(QColor("#e5c15b"), 2))
        p.drawPath(paper)
        fold = QPainterPath()
        fold.moveTo(r.right() - 22, r.bottom())
        fold.lineTo(r.right(), r.bottom() - 22)
        fold.lineTo(r.right(), r.bottom() - 4)
        fold.quadTo(r.right() - 4, r.bottom(), r.right() - 22, r.bottom())
        fold.closeSubpath()
        p.setBrush(QColor("#efd894"))
        p.setPen(QPen(QColor("#d9b34a"), 1.5))
        p.drawPath(fold)
        p.setPen(QColor("#2f6653"))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(18)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(r.left() + 8, r.top() + 8, r.width() - 16, 24), Qt.AlignCenter, "今日值日")
        p.setPen(QPen(QColor("#e9c96a"), 2, Qt.DashLine))
        p.drawLine(QPointF(r.left() + 12, r.top() + 34), QPointF(r.right() - 12, r.top() + 34))
        for i in range(2):
            x = r.left() + 13
            y = r.top() + 43 + i * 18
            p.setPen(QPen(QColor("#6f9b85"), 1.6))
            p.setBrush(QColor("#fffdf0"))
            p.drawRoundedRect(QRectF(x, y, 11, 11), 2.5, 2.5)
            if i == 0:
                p.setPen(QPen(QColor("#3f8168"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawLine(QPointF(x + 2.5, y + 5.5), QPointF(x + 4.8, y + 8.2))
                p.drawLine(QPointF(x + 4.8, y + 8.2), QPointF(x + 8.8, y + 2.8))
            p.setPen(QPen(QColor("#d8c48c"), 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x + 18, y + 5.5), QPointF(r.right() - 23 - i * 10, y + 5.5))
        leaf = QPainterPath()
        leaf.moveTo(r.left() + 24, r.bottom() - 10)
        leaf.quadTo(r.left() + 31, r.bottom() - 21, r.left() + 43, r.bottom() - 18)
        leaf.quadTo(r.left() + 39, r.bottom() - 7, r.left() + 24, r.bottom() - 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#96c17f"))
        p.drawPath(leaf)

    @staticmethod
    def draw_memory_album(p):
        r = ALBUM_RECT
        cx = r.center().x()
        p.setPen(QPen(QColor("#c8a66b"), 2))
        p.drawLine(QPointF(cx, r.top() - 16), QPointF(r.left() + 10, r.top() + 4))
        p.drawLine(QPointF(cx, r.top() - 16), QPointF(r.right() - 10, r.top() + 4))
        p.setPen(QPen(QColor("#b88c4d"), 1.5))
        p.setBrush(QColor("#f2c45f"))
        p.drawEllipse(QPointF(cx, r.top() - 16), 4, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(76, 55, 24, 45))
        p.drawRoundedRect(r.translated(0, 5), 11, 11)
        p.setBrush(QColor("#7fa878"))
        p.setPen(QPen(QColor("#4e7759"), 2))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#678f63"))
        p.drawRoundedRect(QRectF(r.left() + 3, r.top() + 3, 14, r.height() - 6), 5, 5)
        for i in range(4):
            p.setPen(QPen(QColor("#f7e6ac"), 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(r.left() + 10, r.top() + 18 + i * 30), 4, 6)
        frame = QRectF(r.left() + 24, r.top() + 12, r.width() - 38, r.height() - 38)
        p.setPen(QPen(QColor("#e2d3a3"), 1.5))
        p.setBrush(QColor("#fffdf1"))
        p.drawRoundedRect(frame, 5, 5)
        photo = frame.adjusted(5, 5, -5, -25)
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(photo, 3, 3)
        p.setClipPath(clip)
        sky = QLinearGradient(photo.left(), photo.top(), photo.left(), photo.bottom())
        sky.setColorAt(0, QColor("#aee0dd"))
        sky.setColorAt(0.55, QColor("#f7f0c7"))
        sky.setColorAt(1, QColor("#8fc3a4"))
        p.setPen(Qt.NoPen)
        p.setBrush(sky)
        p.drawRect(photo)
        p.setBrush(QColor("#ffe27a"))
        p.drawEllipse(QPointF(photo.right() - 12, photo.top() + 12), 5, 5)
        p.setBrush(QColor("#8fc9b0"))
        p.drawEllipse(QPointF(photo.center().x(), photo.bottom() - 8), photo.width() * 0.46, 10)
        pad = QPainterPath()
        pad.addEllipse(QPointF(photo.center().x() - 8, photo.bottom() - 12), 19, 7)
        p.setBrush(QColor("#9ccc78"))
        p.drawPath(pad)
        for fx, fy, s in ((photo.center().x() - 9, photo.bottom() - 16, 1.0),
                          (photo.center().x() + 12, photo.bottom() - 14, .8)):
            p.setBrush(QColor("#6c9560"))
            p.drawEllipse(QPointF(fx, fy), 6 * s, 4 * s)
            p.setBrush(QColor("#fff8cf"))
            p.drawEllipse(QPointF(fx - 2 * s, fy - 4 * s), 1.6 * s, 1.6 * s)
            p.drawEllipse(QPointF(fx + 2 * s, fy - 4 * s), 1.6 * s, 1.6 * s)
        p.restore()
        p.setPen(QColor("#4f6f5b"))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(14)
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.drawText(QRectF(frame.left(), frame.bottom() - 20, frame.width(), 18), Qt.AlignCenter, "寝室回忆")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#f3b56d"))
        ribbon = QPainterPath()
        ribbon.moveTo(r.right() - 22, r.top() + 5)
        ribbon.lineTo(r.right() - 12, r.top() + 5)
        ribbon.lineTo(r.right() - 12, r.bottom() - 4)
        ribbon.lineTo(r.right() - 17, r.bottom() - 10)
        ribbon.lineTo(r.right() - 22, r.bottom() - 4)
        ribbon.closeSubpath()
        p.drawPath(ribbon)

    def draw_theme(self, p):
        # Same 1254-square coordinates as the furniture and its hit regions.
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        key = self.character
        tint, floor = {
            "milk_egg": ("#ffdf67", "#fff1aa"),
            "milk_dog": ("#ff942f", "#ffab54"),
            "milk_capy": ("#45cfff", "#85f1ef"),
            "milk_mouse": ("#ffe8bc", "#ffc490"),
            "soy_milk": ("#8556d9", "#c397ff"),
        }[key]
        wash = QLinearGradient(960, 0, 560, 1254)
        wash.setColorAt(0, QColor("#58" + tint[1:]))
        wash.setColorAt(1, QColor("#29" + floor[1:]))
        p.fillRect(QRectF(0, 0, 1254, 1254), wash)
        self.glow(p, 1010, 204, 520, QColor(255, 251, 197, 95))

        def oval(x, y, rx, ry, color, edge=None):
            p.setPen(QPen(QColor(edge), 3) if edge else Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(x, y), rx, ry)

        def cord(x, y, end_x, end_y, color="#996534"):
            p.setPen(QPen(QColor(color), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, y), QPointF(end_x, end_y))

        if key in ("milk_egg", "milk_dog", "soy_milk"):
            for i in range(11):
                x, y = 20 + i*62, 12 + 60*sin(pi*i/10)
                if i:
                    cord(px, py, x, y)
                px, py = x, y
                if key == "milk_dog":
                    flag = QPainterPath(QPointF(x-23, y))
                    flag.lineTo(x+23, y)
                    flag.lineTo(x, y+57)
                    flag.closeSubpath()
                    p.fillPath(flag, QColor(("#ff9851", "#fff1bc", "#e57454")[i%3]))
                else:
                    color = "#ffe476" if key == "milk_egg" else ("#ffc1ea", "#ffdf75", "#c5dfff")[i%3]
                    self.glow(p, x, y+14, 44, QColor(color))
                    oval(x, y+14, 10, 14, "#fffbe0", color)

        if key == "milk_egg":
            cord(330, 72, 330, 154)
            self.glow(p, 330, 180, 138, QColor("#fff79e"))
            for x in (302, 358, 330):
                oval(x, 171 if x == 330 else 186, 23, 31, "#fffde3", "#dda354")
            oval(330, 208, 71, 23, "#e5a455", "#ad723f")
            for x in range(285, 380, 22):
                cord(x, 211, x+14, 200, "#ffe19a")
        elif key == "milk_dog":
            p.save()
            p.translate(995, 1090)
            p.rotate(-16)
            oval(0, 22, 102, 29, "#446f3521")
            bone = QPainterPath()
            bone.setFillRule(Qt.WindingFill)
            bone.addRect(QRectF(-69, -21, 138, 42))
            for x in (-69, 69):
                for y in (-19, 19):
                    bone.addEllipse(QPointF(x, y), 26, 26)
            p.setPen(QPen(QColor("#c57746"), 5))
            p.setBrush(QColor("#fff3ce"))
            p.drawPath(bone.simplified())
            for x in range(-42, 43, 15):
                cord(x, 10, x+6, 10, "#e6ac73")
            p.restore()
            for x, y in ((164, 1170), (235, 1082), (333, 1060), (410, 977)):
                oval(x, y, 20, 15, "#aaac5530")
                for dx in (-20, 0, 20):
                    oval(x+dx, y-29+abs(dx)*.4, 7, 10, "#aaac5530")
        elif key == "milk_capy":
            for x, y, r in ((70, 390, 28), (130, 302, 16), (1020, 400, 48),
                            (1110, 300, 25), (1056, 252, 13), (1160, 520, 37)):
                oval(x, y, r, r, "#408effff", "#c9ffff")
                oval(x-r*.38, y-r*.5, r*.2, r*.12, "#ffffff")
            for i in range(4):
                oval(920+i*62, 630-i*25, 91, 6, "#80deffff")
            cord(329, 0, 329, 148, "#508eaa")
            p.save()
            p.translate(329, 186)
            for angle in (-60, -30, 0, 30, 60):
                p.save()
                p.rotate(angle)
                oval(0, -35, 19, 44, "#ffe4d4", "#d89081")
                p.restore()
            oval(0, 0, 18, 10, "#fff3dc")
            p.restore()
        elif key == "milk_mouse":
            cord(250, 108, 330, 44)
            cord(330, 44, 410, 108)
            p.setPen(QPen(QColor("#aa693d"), 10))
            p.setBrush(QColor("#fffae6"))
            p.drawRoundedRect(QRectF(227, 104, 206, 151), 16, 16)
            cheese = QPainterPath(QPointF(261, 211))
            cheese.lineTo(261, 173)
            cheese.lineTo(359, 135)
            cheese.lineTo(395, 173)
            cheese.lineTo(395, 211)
            cheese.closeSubpath()
            p.fillPath(cheese, QColor("#ffcc50"))
            cord(264, 173, 391, 173, "#ffed96")
            for x, y, r in ((292, 192, 10), (344, 155, 7), (368, 190, 13)):
                oval(x, y, r, r, "#e69232")
            # Pinecone hideaway with overlapping scales and a soft threshold.
            oval(1000, 1104, 109, 23, "#446f3521")
            cord(1000, 953, 1012, 929)
            oval(1000, 1026, 82, 88, "#ad673c", "#895232")
            for row, count in enumerate((2, 3, 4, 3)):
                for i in range(count):
                    oval(1000+40*(i-(count-1)/2), 969+row*32, 25, 24, "#d6965b", "#a56136")
            oval(1000, 1065, 44, 53, "#764536", "#ffdc9f")
            oval(1000, 1101, 62, 15, "#ffedca", "#cd935e")
        else:
            oval(621, 1010, 331, 72, "#38ffe798", "#88ffebac")
            for x, y, size in ((172, 183, 35), (406, 229, 51), (584, 151, 27),
                               (953, 172, 41), (1120, 255, 52)):
                cord(x, 0, x, y, "#ffdc93")
                self.glow(p, x, y, size*2, QColor("#ffdc93"))
                star = QPainterPath(QPointF(x, y-size))
                for dx, dy in ((.2,-.2),(1,0),(.2,.2),(0,1),(-.2,.2),(-1,0),(-.2,-.2)):
                    star.lineTo(x+dx*size, y+dy*size)
                p.fillPath(star, QColor("#fffde0"))
        p.restore()

    def build_background(self):
        ratio = self.devicePixelRatioF()
        pixels = self.size() * ratio
        self.background = QPixmap(pixels)
        self.background.setDevicePixelRatio(ratio)
        self.background.fill(Qt.transparent)
        with QPainter(self.background) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(self.rect()), 22, 22)
            p.setClipPath(clip)
            scaled = self.scene.scaled(pixels, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            scaled.setDevicePixelRatio(ratio)
            p.drawPixmap(0, 0, scaled)
            if self.character != "milk_frog":
                self.draw_theme(p)
            self.draw_room_items(p)
            self.draw_light(p)

    def paintEvent(self, event):
        # Render once at physical resolution, including after a monitor change.
        ratio = self.devicePixelRatioF()
        pixels = self.size() * ratio
        if self.background.size() != pixels or self.background.devicePixelRatioF() != ratio:
            self.build_background()
        now = clock()
        t = now-self.start
        x,y,scale = self.position()
        with QPainter(self) as p:
            p.setClipRect(event.rect())
            p.drawPixmap(0, 0, self.background)
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            seat = self.seat_fraction(t)
            if self.phase == "watch":
                self.draw_pond(p,t)
            if self.phase == "playing":
                self.draw_monitor(p,t)
            p.save()
            if self.phase in ("tuck","sleep","wake"):
                visible = QPainterPath()
                visible.addRect(QRectF(self.rect()))
                p.setClipPath(visible.subtracted(self.cover))
            p.translate(x,y)
            p.scale(scale,scale)
            p.setPen(Qt.NoPen)
            shadow = QRadialGradient(0,0,93)
            shadow.setColorAt(0,QColor(44,43,13,98))
            shadow.setColorAt(1,Qt.transparent)
            p.setBrush(shadow)
            p.scale(1,.19)
            if self.phase not in BED_PHASES:
                p.drawEllipse(QPointF(),93,93)
            p.scale(1,1/.19)
            if self.phase == "pickup":
                dip = curve([0,0,300,1,760,0],t)
                p.shear(.16*dip,0)
                p.scale(1+.08*dip,1-.27*dip)
            if self.action == "walk":
                # Keep the gait and turn timing independent of travel distance.
                t = min(t,150) + max(0,min(t-150,self.duration-300))*1770/(self.duration-300) + max(0,t-self.duration+150)
            p.scale(.305, .305)
            p.translate(-290, -715)
            if self.phase in ("climb","descend"):
                progress = self.ladder_progress(t)
                beat = sin(pi*progress)
                reach = .68*min(1,progress*3)
                limbs = (reach+.38*beat,reach-.38*beat,max(0,-beat),max(0,beat))
                frame = self.pet.art.carried_frame(self.pet.art.back,limbs,compact=True)
                p.translate(290,715)
                p.rotate(4*beat)
                p.drawImage(-379,-715,frame)
            elif self.phase in ("tuck","wake") and self.tuck_progress(t) < .75:
                # Turn through the profile as the frog vaults over the rail.
                u = self.tuck_progress(t)
                p.translate(290,715)
                if u < .1:
                    frame = self.pet.art.carried_frame(self.pet.art.back,(.68,.68,0,0),compact=True)
                else:
                    frame = self.pet.art.walking_frame(t,-1 if self.phase=="tuck" else 1)
                    p.rotate(-9*sin(pi*u))
                p.drawImage(-379,-715,frame)
            elif self.phase == "watch" and 115 < t < self.duration-115:
                p.translate(290,715)
                if t < 610 or t > self.duration-610:
                    frame = self.pet.art.walking_frame(t,1 if t < 610 else -1)
                else:
                    p.rotate(3*sin((t-610)/540))
                    p.scale(1,1+.014*sin(t/440))
                    frame = self.pet.art.back
                p.drawImage(-379,-715,frame)
            elif seat > .25:
                p.translate(290,715)
                # Rotate through the existing side pose, then settle on the stool.
                if seat < .65:
                    frame = self.pet.art.walking_frame(0,-1)
                else:
                    frame = self.pet.art.back
                    beat = sin(pi*(t%750)/750) if self.phase=="playing" else 0
                    p.shear(.105+.022*beat,0)
                    p.scale(1+.07*seat,1-.18*seat+.04*beat)
                if seat < .65:
                    p.drawImage(-379,-715,frame)
                else:
                    # Tuck the legs behind the desk. The rear silhouette rests on the cushion.
                    p.translate(-379,-638)
                    p.save()
                    p.setClipPath(self.pet.art.torso, Qt.IntersectClip)
                    p.drawImage(0,0,frame)
                    p.restore()
                    for side in (-1, 1):
                        p.save()
                        p.translate(379+side*175,400)
                        p.rotate(-side*(115+10*sin(t/90+side)))
                        p.scale(1,.46 if side<0 else .26)
                        p.scale(-side,1)
                        p.translate(-198,-380)
                        p.setClipPath(self.pet.art.arm, Qt.IntersectClip)
                        p.drawImage(0,0,frame)
                        p.restore()
            else:
                self.pose = self.pet.art.render(p,self.action,t,now,0.,(0,0),self.direction,
                                                curve([0,1,85,0,125,0,240,1],now%4400),self.previous,
                                                walk_time=now-self.start)
            p.restore()
            self.draw_ball(p,now-self.start,x,y,scale)
            # One common layer keeps the moving character and ball in the room light.
            if self.light and self.light[0]:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(20,30,76,round(71*self.light[0])))
                p.drawRoundedRect(QRectF(self.rect()),22,22)
            if self.speaker:
                self.draw_invitation(p,x,y,scale)
