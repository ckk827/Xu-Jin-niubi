"""The room uses the pet's original articulated artwork and its own motion clock."""
from pathlib import Path
from typing import NamedTuple
import random
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap, QPainterPath
from math import hypot, sin, cos, pi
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


class RoomLayout(NamedTuple):
    image: str
    note: QRectF
    album: QRectF


POND = RoomLayout("pond-room.png", QRectF(696, 30, 124, 102), QRectF(708, 190, 118, 132))
BAKERY = RoomLayout("egg-room.png", QRectF(410, 120, 130, 108), QRectF(568, 112, 124, 136))
CABIN = RoomLayout("dog-room.png", QRectF(418, 138, 130, 108), QRectF(582, 130, 124, 136))
REEF = RoomLayout("capy-room.png", QRectF(452, 165, 130, 108), QRectF(614, 158, 124, 136))
BURROW = RoomLayout("mouse-room.png", QRectF(475, 130, 130, 108), QRectF(642, 122, 124, 136))
LOUNGE = RoomLayout("soy-room.png", QRectF(476, 155, 130, 108), QRectF(642, 147, 124, 136))
ROOMS = {"soy_milk": LOUNGE, "milk_mouse": BURROW, "milk_capy": REEF, "milk_frog": POND, "milk_egg": BAKERY, "milk_dog": CABIN}
ROOM_NAMES = {
    "milk_frog": "奶蛙的荷塘小屋", "milk_egg": "奶蛋的烘焙蛋窝",
    "milk_dog": "奶狗的阳光木屋", "milk_capy": "奶豚的蔚蓝贝壳屋",
    "milk_mouse": "奶鼠的墙洞小窝", "soy_milk": "豆奶的黑胶酒廊",
}


def bay_window(bottom, sill=0):
    path = QPainterPath(QPointF(1185, bottom))
    path.lineTo(885, bottom - sill)
    path.lineTo(885, 360)
    path.cubicTo(885, 215, 1030, 95, 1185, 75)
    path.closeSubpath()
    return path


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
        self.room_clips = {}
        self.character = "milk_frog"
        self.touch = TouchSequence()
        self.steps = Footsteps()
        self.setMinimumSize(300, 310)
        self.update_room_description()
        self.setMouseTracking(True)
        self.load_scene()
        self.speaker = None
        self.dance_button = RoomItem(self, "拿篮球跳舞", "陪我打球？", self.start_game)
        self.computer = RoomItem(self, "奶蛙的电脑", "想看我跳荷叶吗？", self.visit_computer)
        self.bed = RoomItem(self, "奶蛙的床铺", "陪我打个盹？", self.visit_bed)
        self.balcony = RoomItem(self, "阳台", "陪我看看荷塘？", self.visit_balcony)
        self.duty_note = RoomItem(self, "今日值日便签", "看看今天谁值日？", self.open_duty_note)
        self.memory_album = RoomItem(self, "寝室回忆相册", "翻翻我们的寝室回忆？", self.open_memory_album)
        self.egg_nest = RoomItem(self, "破壳奶油窝", "钻进蛋壳窝孵个盹？", self.visit_egg_nest)
        self.egg_oven = RoomItem(self, "迷你烘焙烤箱", "等等香喷喷的小蛋挞？", self.visit_egg_oven)
        self.egg_roly = RoomItem(self, "彩绘蛋壳不倒翁", "一起玩不倒翁摇摇乐？", self.visit_egg_roly)
        self.egg_chime = RoomItem(self, "星星风铃飘窗", "顶一下星星风铃晒太阳？", self.visit_egg_chime)
        self.pond_items = (self.bed, self.computer, self.dance_button, self.balcony)
        self.egg_items = (self.egg_nest, self.egg_oven, self.egg_roly, self.egg_chime)
        self.dog_house = RoomItem(self, "原木犬舍软窝", "钻进木屋软窝打个盹？", self.visit_dog_house)
        self.dog_bowl = RoomItem(self, "狗粮碗与零食罐", "咔哧咔哧炫点小零食？", self.visit_dog_bowl)
        self.dog_toy = RoomItem(self, "网球飞盘玩具篮", "陪我玩弹力网球？", self.visit_dog_toy)
        self.dog_door = RoomItem(self, "阳光庭院宠物门", "去小门洞看看院子里的蝴蝶？", self.visit_dog_door)
        self.dog_items = (self.dog_house, self.dog_bowl, self.dog_toy, self.dog_door)
        self.capy_shell = RoomItem(self, "巨型珍珠大贝壳床", "滑进大贝壳里打个盹？", self.visit_capy_shell)
        self.capy_jelly = RoomItem(self, "发光水母珊瑚吧台", "点亮小水母吹泡泡？", self.visit_capy_jelly)
        self.capy_ball = RoomItem(self, "冲浪板与海滩球", "拍拍肚皮掀个小浪花？", self.visit_capy_ball)
        self.capy_window = RoomItem(self, "海底全景穹顶窗", "去海底窗边看小鱼游过？", self.visit_capy_window)
        self.capy_items = (self.capy_shell, self.capy_jelly, self.capy_ball, self.capy_window)
        self.mouse_bed = RoomItem(self, "拼布小床与复古油灯", "钻进拼布被窝打个盹？", self.visit_mouse_bed)
        self.mouse_cheese = RoomItem(self, "线轴芝士圆桌", "咔滋咔滋啃口大芝士？", self.visit_mouse_cheese)
        self.mouse_wheel = RoomItem(self, "复古黄铜小跑轮", "上跑轮呼哧呼哧冲刺？", self.visit_mouse_wheel)
        self.mouse_door = RoomItem(self, "杰瑞圆拱墙洞门口", "去墙洞口探头侦察一下客厅？", self.visit_mouse_door)
        self.soy_sofa = RoomItem(self, "酒红真皮沙发与落地灯", "靠真皮沙发闭目养神？", self.visit_soy_sofa)
        self.soy_vinyl = RoomItem(self, "复古黄铜黑胶留声机", "放张黑胶听首爵士乐？", self.visit_soy_vinyl)
        self.soy_stage = RoomItem(self, "立麦聚光小圆台", "登台发表大姐头宣言？", self.visit_soy_stage)
        self.soy_window = RoomItem(self, "不夜城摩天楼落地窗", "去落地窗前俯瞰城市夜景？", self.visit_soy_window)
        self.soy_items = (self.soy_sofa, self.soy_vinyl, self.soy_stage, self.soy_window)
        self.mouse_items = (self.mouse_bed, self.mouse_cheese, self.mouse_wheel, self.mouse_door)
        self.shared_items = (self.duty_note, self.memory_album)
        for item in self.pond_items + self.egg_items + self.dog_items + self.capy_items + self.mouse_items + self.soy_items:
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

    def load_scene(self):
        self.layout_spec = ROOMS.get(self.character, POND)
        self.scene = QPixmap(str(Path(__file__).parent / "static/milk" / self.layout_spec.image))

    def sync_items(self):
        furniture = {"milk_egg": self.egg_items, "milk_dog": self.dog_items,
                     "milk_capy": self.capy_items, "milk_mouse": self.mouse_items,
                     "soy_milk": self.soy_items}.get(self.character, self.pond_items)
        self.items = tuple(item for item in furniture + self.shared_items
                           if item is not self.dance_button or self.character == "milk_frog")
        for item in self.pond_items + self.egg_items + self.dog_items + self.capy_items + self.mouse_items + self.soy_items + self.shared_items:
            active = self.phase is None and item in self.items
            item.setEnabled(active)
            item.setVisible(active)

    def update_room_description(self):
        name = ROOM_NAMES[self.character]
        pet = name.split("的")[0]
        if self.character == "milk_egg":
            actions = "点蛋壳窝打盹，点烤箱等蛋挞，点不倒翁摇摇乐，点风铃晒太阳"
        elif self.character == "soy_milk":
            actions = "点沙发闭目养神，再点沙发或地毯醒来，点留声机听爵士，点立麦登台宣言，点落地窗看夜景"
        elif self.character == "milk_mouse":
            actions = "点拼布小床打盹，再点床或地毯醒来，点圆桌啃芝士，点跑轮冲刺，点墙洞门口探头侦察"
        elif self.character == "milk_capy":
            actions = "点贝壳床打盹，再点贝壳或地毯醒来，点水母吹泡泡，点海滩球拍肚皮玩水，点穹顶窗看小鱼"
        elif self.character == "milk_dog":
            actions = "点犬舍打盹，再点犬舍或地毯醒来，点狗粮碗吃零食，点玩具篮玩网球，点宠物门看蝴蝶"
        else:
            ball = "点篮球跳舞，" if self.character == "milk_frog" else ""
            actions = f"{ball}点电脑看{pet}玩游戏，点床铺打盹，点阳台看荷塘"
        self.setAccessibleName(f"{name}，点{pet}互动，点地毯走动，{actions}，点便签看今日值日，点相册看寝室回忆")

    def set_character(self, key):
        key = key if key in SIGNATURES else "milk_frog"
        if self.character == key:
            return
        self.stop_room_effects()
        if isinstance(getattr(self.pet, "character", None), str) and self.pet.character != key:
            self.pet.set_character(key)
        self.character = key
        self.update_room_description()
        self.load_scene()
        self.phase = self.pending = self.last_visit = None
        self.pose = self.previous = None
        self.x = self.target = 300
        self.y = 470
        self.layout_items()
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
        self.stop_room_effects()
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
        self.layout_items()

    def layout_items(self):
        transform = QTransform.fromScale(self.width()/1254, self.height()/1254)
        for item, rect in zip(self.shared_items, (self.layout_spec.note, self.layout_spec.album)):
            shape = QPainterPath()
            shape.addRoundedRect(rect, 10, 10)
            item.set_shape(transform.map(shape))
        if self.layout_spec is LOUNGE:
            self.layout_lounge(transform)
            return
        if self.layout_spec is BURROW:
            self.layout_burrow(transform)
            return
        if self.layout_spec is REEF:
            self.layout_reef(transform)
            return
        if self.layout_spec is BAKERY:
            self.layout_bakery(transform)
            return
        if self.layout_spec is CABIN:
            self.layout_cabin(transform)
            return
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

    @staticmethod
    def reef_arch(left, top, bottom):
        path = QPainterPath(QPointF(left, bottom-61))
        path.lineTo(left, 325)
        path.cubicTo(left, 190, 1000, top, 1120, top)
        path.quadTo(1195, top, 1254, top+46)
        path.lineTo(1254, bottom)
        path.lineTo(left+26, bottom-33)
        path.quadTo(left, bottom-36, left, bottom-61)
        path.closeSubpath()
        return path

    @staticmethod
    def mouse_arch(left, top, right, bottom):
        radius = (right-left)/2
        arch = QPainterPath(QPointF(left, bottom))
        arch.lineTo(left, top+radius)
        arch.arcTo(QRectF(left, top, 2*radius, 2*radius), 180, -180)
        arch.lineTo(right, bottom)
        arch.closeSubpath()
        return arch

    def layout_lounge(self, transform):
        sofa = QPainterPath(QPointF(16, 697))
        sofa.cubicTo(16, 527, 72, 520, 221, 520)
        sofa.cubicTo(426, 520, 468, 542, 468, 692)
        sofa.quadTo(468, 780, 389, 780)
        sofa.lineTo(72, 780)
        sofa.quadTo(16, 780, 16, 697)
        mic = QPainterPath()
        mic.addRect(QRectF(146, 665, 96, 243))
        self.soy_sofa.set_shape(transform.map(sofa.subtracted(mic)))
        vinyl = QPainterPath()
        vinyl.addRoundedRect(QRectF(492, 390, 336, 362), 26, 26)
        self.soy_vinyl.set_shape(transform.map(vinyl))
        stage = QPainterPath()
        stage.addEllipse(QRectF(0, 815, 298, 250))
        stage.addRect(QRectF(146, 668, 96, 240))
        stage.setFillRule(Qt.WindingFill)
        self.soy_stage.set_shape(transform.map(stage))
        self.soy_window.set_shape(transform.map(self.mouse_arch(895, 108, 1205, 735)))

    def layout_burrow(self, transform):
        bed = QPainterPath(QPointF(48, 680))
        bed.lineTo(48, 506)
        bed.cubicTo(48, 425, 131, 388, 243, 388)
        bed.cubicTo(321, 388, 337, 405, 395, 431)
        bed.cubicTo(524, 466, 572, 512, 572, 603)
        bed.lineTo(572, 710)
        bed.quadTo(572, 755, 516, 755)
        bed.lineTo(360, 755)
        bed.cubicTo(320, 755, 335, 720, 310, 720)
        bed.lineTo(86, 720)
        bed.quadTo(48, 720, 48, 680)
        self.mouse_bed.set_shape(transform.map(bed))
        for item, rect, radius in (
            (self.mouse_cheese, QRectF(598, 472, 182, 266), 24),
            (self.mouse_wheel, QRectF(78, 725, 232, 282), 82),
        ):
            path = QPainterPath()
            path.addRoundedRect(rect, radius, radius)
            item.set_shape(transform.map(path))
        self.mouse_door.set_shape(transform.map(self.mouse_arch(815, 296, 1195, 760)))
        quilt = QPainterPath(QPointF(170, 580))
        quilt.cubicTo(246, 612, 343, 556, 440, 579)
        quilt.lineTo(440, 745)
        quilt.lineTo(170, 745)
        quilt.closeSubpath()
        self.quilt_front = transform.map(quilt)

    def layout_reef(self, transform):
        shell = QPainterPath(QPointF(288, 365))
        shell.cubicTo(326, 365, 340, 378, 353, 404)
        shell.cubicTo(390, 380, 442, 401, 442, 453)
        shell.cubicTo(505, 446, 532, 500, 506, 555)
        shell.cubicTo(532, 584, 532, 645, 532, 671)
        shell.cubicTo(532, 748, 432, 775, 323, 775)
        shell.cubicTo(230, 775, 190, 750, 185, 710)
        shell.cubicTo(111, 695, 98, 633, 98, 559)
        shell.cubicTo(98, 505, 110, 460, 154, 461)
        shell.cubicTo(145, 419, 185, 379, 228, 403)
        shell.cubicTo(239, 375, 261, 365, 288, 365)
        self.capy_shell.set_shape(transform.map(shell))
        console = QPainterPath()
        console.addRoundedRect(QRectF(528, 495, 275, 240), 28, 28)
        self.capy_jelly.set_shape(transform.map(console))
        board, ball = QPainterPath(), QPainterPath()
        board.addRect(QRectF(20, 560, 82, 232))
        ball.addRect(QRectF(84, 725, 102, 98))
        self.capy_ball.set_shape(transform.map(board.united(ball)))
        self.capy_window.set_shape(transform.map(self.reef_arch(835, 75, 735)))

    def layout_cabin(self, transform):
        house = QPainterPath(QPointF(310, 355))
        house.cubicTo(370, 355, 455, 462, 492, 520)
        for x, y in ((464, 539), (460, 760), (214, 785), (214, 690),
                     (65, 690), (65, 537), (30, 505)):
            house.lineTo(x, y)
        house.cubicTo(170, 334, 192, 370, 310, 355)
        house.closeSubpath()
        self.dog_house.set_shape(transform.map(house))
        bowl, shelf, basket = QPainterPath(), QPainterPath(), QPainterPath()
        bowl.addRoundedRect(QRectF(476, 650, 148, 106), 36, 36)
        shelf.addRoundedRect(QRectF(584, 582, 202, 140), 20, 20)
        basket.addRoundedRect(QRectF(28, 690, 186, 146), 30, 30)
        self.dog_bowl.set_shape(transform.map(bowl.united(shelf)))
        self.dog_toy.set_shape(transform.map(basket))
        door = QPainterPath(QPointF(875, 666))
        door.lineTo(875, 370)
        door.cubicTo(885, 185, 1020, 90, 1195, 90)
        door.lineTo(1195, 740)
        door.closeSubpath()
        flap = QPainterPath(QPointF(968, 705))
        flap.lineTo(968, 630)
        flap.cubicTo(968, 550, 1078, 550, 1078, 630)
        flap.lineTo(1078, 720)
        flap.closeSubpath()
        self.dog_door.set_shape(transform.map(door.united(flap)))

    def layout_bakery(self, transform):
        nest = QPainterPath(QPointF(238, 308))
        nest.cubicTo(120, 308, 52, 463, 52, 562)
        nest.quadTo(52, 635, 79, 672)
        nest.cubicTo(125, 653, 170, 693, 173, 752)
        nest.cubicTo(228, 787, 375, 778, 447, 738)
        nest.quadTo(490, 670, 490, 555)
        nest.cubicTo(489, 530, 471, 558, 461, 547)
        nest.lineTo(401, 460)
        nest.cubicTo(416, 407, 326, 308, 238, 308)
        self.egg_nest.set_shape(transform.map(nest))
        rim = QPainterPath(QPointF(100, 571))
        rim.cubicTo(176, 545, 148, 647, 202, 626)
        rim.cubicTo(254, 603, 254, 696, 329, 678)
        rim.quadTo(354, 674, 427, 605)
        rim.lineTo(427, 770)
        rim.lineTo(100, 770)
        rim.closeSubpath()
        self.egg_nest_cover = transform.map(rim)
        oven = QPainterPath()
        oven.addRoundedRect(QRectF(500, 442, 246, 154), 26, 26)
        self.egg_oven.set_shape(transform.map(oven))
        toy = QPainterPath()
        toy.addEllipse(QRectF(36, 672, 136, 158))
        self.egg_roly.set_shape(transform.map(toy))
        self.egg_chime.set_shape(transform.map(bay_window(730, 40)))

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
        if self.character in ("milk_egg", "milk_dog", "milk_capy", "milk_mouse", "soy_milk"):
            self.pending = None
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
        self.sync_items()
        self.begin(action)

    def begin(self, action):
        if getattr(self, "action", None) == "dance":
            self.pet.stop_dance()
        self.previous = self.pose
        self.timer.setInterval(16)
        self.action = action if action in DURATION or action in ("doze", "yard") else "idle"
        self.start = clock()
        scene_sound = {"capy_bubbles": "capy_bubbles", "capy_splash": "capy_splash",
                       "capy_reef": "capy_reef",
                       "mouse_nibble": "mouse_nibble", "mouse_run": "mouse_wheel",
                       "soy_jazz": "soy_jazz", "soy_skyline": "soy_skyline",
                       "soy_declare": "boss_spin",
                       "mouse_peek": "mouse_peek",
                       "dog_eat": "dog_crunch", "dog_play": "dog_bounce",
                       "dog_watch": "dog_yard"}.get(self.phase)
        if scene_sound:
            self.play_room_effect(scene_sound)
        elif self.action == "wobble_hatch":
            self.play_room_effect(self.action)
        else:
            self.play_room_effect(self.action)
        self.duration = DURATION.get(self.action, 0)
        self.next_move = self.start + self.duration + random.randint(2400, 4800)
        self.update()

    def walk(self, target, depth=470):
        self.origin, self.from_y = self.x, self.y
        self.target = max(60 if self.phase == "soy_stage" else 100, min(target, 500))
        self.to_y = max(385 if self.phase == "dog_door" else 392, min(depth, 540))
        self.direction = 1 if self.target > self.x else -1
        self.steps.last = -1
        self.begin("walk")
        distance = hypot(self.target-self.x, self.to_y-self.y)
        self.duration = max(420, round(260 + distance * 6.4))
        self.next_move = self.start + self.duration + random.randint(2400, 4800)

    def approach(self, phase, x, depth=392):
        layout = LOUNGE if phase.startswith("soy_") else ROOMS.get("milk_" + phase.partition("_")[0], POND)
        if self.phase or self.layout_spec is not layout:
            return
        self.next_visit = clock() + random.randint(55000,85000)
        self.phase = phase
        self.sync_items()
        self.walk(x, depth)

    def visit_soy_sofa(self):
        if self.phase == "soy_sleep":
            self.advance()
            return
        self.approach("soy_sofa", 175, 405)

    def visit_soy_vinyl(self):
        self.approach("soy_vinyl", 385, 396)

    def visit_soy_stage(self):
        self.approach("soy_stage", 60, 440)

    def visit_soy_window(self):
        self.approach("soy_window", 448, 395)

    def visit_mouse_bed(self):
        if self.phase == "mouse_sleep":
            self.advance()
            return
        self.approach("mouse_bed", 195, 395)

    def visit_mouse_cheese(self):
        self.approach("mouse_cheese", 368, 396)

    def visit_mouse_wheel(self):
        self.approach("mouse_wheel", 174, 465)

    def visit_mouse_door(self):
        self.approach("mouse_door", 455, 392)

    def visit_capy_shell(self):
        if self.phase == "capy_sleep":
            self.advance()
        else:
            self.approach("capy_shell", 195, 410)

    def visit_capy_jelly(self):
        self.approach("capy_jelly", 368, 396)

    def visit_capy_ball(self):
        self.approach("capy_ball", 145, 415)

    def visit_capy_window(self):
        self.approach("capy_window", 442, 392)

    def visit_dog_house(self):
        if self.phase == "dog_sleep":
            self.advance()
        else:
            self.approach("dog_house", 190, 405)

    def visit_dog_bowl(self):
        self.approach("dog_bowl", 275, 392)

    def visit_dog_toy(self):
        self.approach("dog_toy", 145, 412)

    def visit_dog_door(self):
        self.approach("dog_door", 442, 385)


    def visit_egg_nest(self):
        if self.phase == "egg_sleep":
            self.advance()
        else:
            self.approach("egg_nest", 215, 420)

    def visit_egg_oven(self):
        self.approach("egg_oven", 295, 405)

    def visit_egg_roly(self):
        self.approach("egg_roly", 132, 418)

    def visit_egg_chime(self):
        self.approach("egg_chime", 438, 402)

    def stop_room_effects(self):
        if getattr(self.pet, "pending_effect", None) in self.room_clips:
            self.pet.pending_effect = None
        for clip in self.room_clips.values():
            try:
                clip.stop()
            except RuntimeError:
                pass  # Qt may have disposed of a replaced effect.
        self.room_clips.clear()

    def play_room_effect(self, name):
        if not self.pet.sound or self.pet.quiet:
            return
        if self.pet.isVisible():
            self.pet.play_effect(name)
            clip = self.pet.clips.get(name)
            if clip is not None:
                self.room_clips[name] = clip
        elif self.isVisible():
            # Opening chat hides the desktop pet, whose play_effect checks visibility.
            clip = self.pet.clips.get(name)
            if clip is not None:
                if name in self.pet.stale_effects:
                    clip = self.pet.load_effect(name)
                self.room_clips[name] = clip
                clip.play()

    def advance_custom(self):
        transitions = {
            "soy_sofa": ("soy_settle", "idle", 780),
            "soy_settle": ("soy_sleep", "doze", DURATION["nap"]),
            "soy_sleep": ("soy_wake", "idle", 700),
            "soy_vinyl": ("soy_jazz", "idle", 4800),
            "soy_stage": ("soy_declare", "boss_spin", DURATION["boss_spin"]),
            "soy_window": ("soy_skyline", "idle", 5200),
            "mouse_bed": ("mouse_settle", "idle", 850),
            "mouse_settle": ("mouse_sleep", "doze", DURATION["nap"]),
            "mouse_sleep": ("mouse_wake", "idle", 780),
            "mouse_cheese": ("mouse_nibble", "nibble_cheese", DURATION["nibble_cheese"]),
            "mouse_wheel": ("mouse_mount", "idle", 580),
            "mouse_mount": ("mouse_run", "idle", 3600),
            "mouse_run": ("mouse_dismount", "idle", 620),
            "mouse_door": ("mouse_peek", "glance", DURATION["glance"]),
            "mouse_peek": ("mouse_scout", "tilt", DURATION["tilt"]),
            "capy_shell": ("capy_settle", "idle", 1050),
            "capy_settle": ("capy_sleep", "doze", DURATION["nap"]),
            "capy_sleep": ("capy_wake", "idle", 850),
            "capy_jelly": ("capy_bubbles", "idle", 4200),
            "capy_ball": ("capy_splash", "splash_wave", DURATION["splash_wave"]),
            "capy_window": ("capy_reef", "yard", 5100),
            "dog_house": ("dog_settle", "idle", 1150),
            "dog_settle": ("dog_sleep", "doze", DURATION["nap"]),
            "dog_sleep": ("dog_wake", "idle", 730),
            "dog_bowl": ("dog_eat", "nod", 2520),
            "dog_eat": ("dog_happy", "wag_hop", DURATION["wag_hop"]),
            "dog_toy": ("dog_play", "wag_hop", DURATION["wag_hop"]),
            "dog_door": ("dog_watch", "yard", 4200),
            "egg_nest": ("egg_roll", "idle", 1150),
            "egg_roll": ("egg_sleep", "nap", DURATION["nap"]),
            "egg_sleep": ("egg_wake", "idle", 1150),
            "egg_oven": ("egg_wait", "tilt", DURATION["tilt"]),
            "egg_wait": ("egg_baked", "idle", 2250),
            "egg_roly": ("egg_wobble", "wobble_hatch", DURATION["wobble_hatch"]),
            "egg_chime": ("egg_hop", "idle", 420),
            "egg_hop": ("egg_bask", "idle", 3500),
        }
        if self.phase in transitions:
            self.phase, action, duration = transitions[self.phase]
            if self.phase in ("capy_bubbles", "capy_reef"):
                self.direction = -1 if self.phase == "capy_bubbles" else 1
            if self.phase in ("soy_jazz", "soy_skyline", "soy_declare"):
                self.direction = -1 if self.phase == "soy_jazz" else 1
            if self.phase in ("mouse_nibble", "mouse_scout"):
                self.direction = -1
            self.begin(action)
            self.duration = duration
            if self.phase == "egg_baked":
                self.play_room_effect("egg_ding")
            elif self.phase == "egg_bask":
                self.play_room_effect("egg_chime")
        else:
            target = self.pending or (300, 470)
            self.pending = None
            self.phase = "return"
            self.walk(*target)

    def nest_fraction(self, t):
        if self.phase == "egg_sleep":
            return 1.
        u = curve([0, 0, self.duration, 1], t)
        return 1-u if self.phase == "egg_wake" else u

    def egg_motion(self, t):
        # Vertical displacement in room units and rotation about the body centre.
        if self.phase in ("egg_roll", "egg_wake"):
            u = self.nest_fraction(t)
            return -58*sin(pi*u), -42*sin(pi*u)
        if self.phase == "egg_sleep":
            return 0, 3*sin(t/480)
        if self.phase == "egg_wait":
            return -7*abs(sin(3*pi*t/self.duration)), 0
        if self.phase == "egg_baked":
            u = min(1, max(0, (t-450)/1800))
            return -45*abs(sin(3*pi*u)), 360*curve([0, 0, 1/3, 1], u)
        if self.phase == "egg_hop":
            return -114*sin(pi/2*min(1, t/420)), 0
        if self.phase == "egg_bask":
            return -114*max(0, 1-(t/420)**2), 5*sin(t/390)
        return 0, 0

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
        if self.phase and self.phase.startswith(("egg_", "dog_", "capy_", "mouse_", "soy_")):
            self.advance_custom()
        elif self.phase == "door":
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
                self.play_room_effect("land")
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
            if self.character == "milk_egg":
                random.choice((self.visit_egg_nest, self.visit_egg_oven,
                               self.visit_egg_roly, self.visit_egg_chime))()
                self.autonomous = True
                return
            if self.character == "soy_milk":
                random.choice((self.visit_soy_sofa, self.visit_soy_vinyl,
                               self.visit_soy_stage, self.visit_soy_window))()
                self.autonomous = True
                return
            if self.character == "milk_mouse":
                random.choice((self.visit_mouse_bed, self.visit_mouse_cheese,
                               self.visit_mouse_wheel, self.visit_mouse_door))()
                self.autonomous = True
                return
            if self.character == "milk_capy":
                random.choice((self.visit_capy_shell, self.visit_capy_jelly,
                               self.visit_capy_ball, self.visit_capy_window))()
                self.autonomous = True
                return
            if self.character == "milk_dog":
                random.choice((self.visit_dog_house, self.visit_dog_bowl,
                               self.visit_dog_toy, self.visit_dog_door))()
                self.autonomous = True
                return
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
                    self.play_room_effect(f"step{rung%2}")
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
        if self.character in ("milk_egg", "milk_dog", "milk_capy", "milk_mouse", "soy_milk") and self.phase:
            bounds = self.rect()
        if self.layout_spec is BURROW and any(self.light or ()):
            bounds = bounds.united(QRectF(0, self.height()*.4, self.width()*.21, self.height()*.29).toAlignedRect())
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

    def bowl_lean(self, t):
        return curve([0, 0, 260, 1, self.duration-260, 1, self.duration, 0], t)

    def position(self):
        if self.phase in BED_PHASES:
            return self.bed_position(clock()-self.start)
        scale = min(self.width(), self.height())/600 * (1 + (self.y-470)*.0023)
        x,y = self.x*self.width()/600, self.y*self.height()/600
        if self.layout_spec is LOUNGE:
            unit = min(self.width(), self.height())/600
            near_stage = curve([0, 1, 150, 0], hypot(self.x-60, self.y-440))
            scale += (.66*unit-scale)*near_stage
            if self.phase in ("soy_settle", "soy_sleep", "soy_wake"):
                u = curve([0, 0, self.duration, 1], clock()-self.start)
                if self.phase == "soy_sleep":
                    u = 1
                elif self.phase == "soy_wake":
                    u = 1-u
                x += (265*self.width()/1254-x)*u
                y += (705*self.height()/1254-y)*u - 29*unit*sin(pi*u)
                scale += (.62*unit-scale)*u
        if self.layout_spec is BURROW:
            # Keep the ears below the wedge as the mouse approaches and leaves.
            distance = hypot(self.x-368, self.y-396)
            scale *= curve([0, .73, 78, 1], distance)
        if self.phase in ("mouse_settle", "mouse_sleep", "mouse_wake",
                          "mouse_mount", "mouse_run", "mouse_dismount"):
            unit = min(self.width(), self.height())/600
            bed = self.phase in ("mouse_settle", "mouse_sleep", "mouse_wake")
            cx, feet, size = (302, 646, .58) if bed else (195, 950, .55)
            u = self.mouse_fraction(clock()-self.start)
            x += (cx*self.width()/1254-x)*u
            y += (feet*self.height()/1254-y)*u - 43*unit*sin(pi*u)
            scale += (size*unit-scale)*u
        if self.phase in ("capy_settle", "capy_sleep", "capy_wake"):
            u = self.shell_fraction(clock()-self.start)
            unit = min(self.width(), self.height())/600
            x += (325*self.width()/1254-x)*u
            y += (695*self.height()/1254-y)*u - 18*unit*sin(pi*u)
            scale += (.62*unit-scale)*u
        if self.phase == "capy_reef":
            scale *= 1-.23*curve([0, 0, 540, 1, self.duration-540, 1, self.duration, 0], clock()-self.start)
        if self.phase == "dog_eat":
            # Move the shadow and the paws together as the dog steps beside the bowl.
            x += 78*scale*self.bowl_lean(clock()-self.start)
        if self.phase in ("dog_settle", "dog_sleep", "dog_wake"):
            u = curve([0, 0, self.duration, 1], clock()-self.start)
            if self.phase == "dog_sleep":
                u = 1
            elif self.phase == "dog_wake":
                u = 1-u
            unit = min(self.width(), self.height())/600
            x += (302*self.width()/1254-x)*u
            y += (738*self.height()/1254-y)*u
            if self.phase == "dog_settle":
                x += 30*unit*sin(2*pi*u)
                y -= 26*unit*sin(pi*u)**2
            scale += (.60*unit-scale)*u
            return x, y, scale
        if self.character == "milk_egg":
            t = clock()-self.start
            unit = min(self.width(), self.height())/600
            if self.phase in ("egg_roll", "egg_sleep", "egg_wake"):
                u = self.nest_fraction(t)
                x += (265*self.width()/1254-x)*u
                y += (668*self.height()/1254-y)*u
                scale += (.68*unit-scale)*u
            return x, y+self.egg_motion(t)[0]*unit, scale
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
        if self.phase == "soy_sleep" and self.soy_sofa.outline.contains(pos-self.soy_sofa.pos()):
            return "wake"
        if self.phase == "mouse_sleep" and self.mouse_bed.outline.contains(pos-self.mouse_bed.pos()):
            return "wake"
        if self.phase == "capy_sleep" and self.capy_shell.outline.contains(pos-self.capy_shell.pos()):
            return "wake"
        if self.phase == "dog_sleep" and self.dog_house.outline.contains(pos-self.dog_house.pos()):
            return "wake"
        if self.phase == "egg_sleep" and self.egg_nest.outline.contains(pos-self.egg_nest.pos()):
            return "wake"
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
        if self.phase in ("egg_sleep", "dog_sleep", "capy_sleep", "mouse_sleep", "soy_sleep") and action:
            if action == "walk":
                self.pending = (pos.x()*600/self.width(), pos.y()*600/self.height())
            self.advance()
            return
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
        if self.layout_spec is LOUNGE:
            p.save()
            p.scale(self.width()/1254, self.height()/1254)
            area = QRectF(0, 0, 1254, 1254)
            p.fillRect(area, QColor(255, 184, 70, round(9*(1-night)+17*warm)))
            if night:
                shade = QRadialGradient(620, 595, 856)
                shade.setColorAt(0, Qt.transparent)
                shade.setColorAt(1, QColor(18, 7, 37, round(112*night)))
                p.fillRect(area, shade)
                self.glow(p, 376, 405, 215, QColor(255, 172, 55, round(137*night)))
            p.restore()
            return
        if not night and not warm:
            return
        p.save()
        p.scale(self.width()/1254,self.height()/1254)
        area = QRectF(0,0,1254,1254)
        p.fillRect(area,QColor(247,106,38,round(54*warm)))
        p.fillRect(area,QColor(20,30,76,round(119*night)))
        if self.layout_spec is BURROW:
            tint = QLinearGradient(0, 355, 0, 705)
            tint.setColorAt(0, QColor(46, 64, 153, round(195*night)) if night else QColor(255, 147, 61, round(124*warm)))
            tint.setColorAt(1, QColor(139, 196, 255, round(105*night)))
            p.fillPath(self.mouse_arch(875, 355, 1138, 705), tint)
            p.restore()
            return
        if self.layout_spec is REEF:
            self.draw_reef_light(p, night, warm)
            p.restore()
            return
        if self.layout_spec is CABIN:
            self.draw_cabin_light(p, night, warm)
            p.restore()
            return
        if self.layout_spec is BAKERY:
            tint = QLinearGradient(0, 75, 0, 520)
            tint.setColorAt(0, QColor(32, 40, 105, round(178*night)) if night else QColor(255, 125, 78, round(148*warm)))
            tint.setColorAt(1, QColor(255, 179, 90, round(85*warm)))
            p.fillPath(bay_window(520), tint)
            self.glow(p, 639, 527, 225, QColor(255, 158, 42, round(190*night)))
            p.restore()
            return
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

    def draw_duty_note(self, p):
        r = self.layout_spec.note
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

    def draw_memory_album(self, p):
        r = self.layout_spec.album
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
        tint, floor = "#8556d9", "#c397ff"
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

        for i in range(11):
            x, y = 20 + i*62, 12 + 60*sin(pi*i/10)
            if i:
                cord(px, py, x, y)
            px, py = x, y
            color = ("#ffc1ea", "#ffdf75", "#c5dfff")[i%3]
            self.glow(p, x, y+14, 44, QColor(color))
            oval(x, y+14, 10, 14, "#fffbe0", color)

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
            if self.layout_spec is POND and self.character != "milk_frog":
                self.draw_theme(p)
            self.draw_room_items(p)
            self.draw_light(p)

    @staticmethod
    def sparkle(p, x, y, r, color):
        star = QPainterPath(QPointF(x, y-r))
        for dx, dy in ((.23,-.23),(1,0),(.23,.23),(0,1),(-.23,.23),(-1,0),(-.23,-.23)):
            star.lineTo(x+dx*r, y+dy*r)
        p.fillPath(star, color)

    def draw_soy_effects(self, p, t):
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        if self.phase == "soy_sleep":
            self.glow(p, 376, 405, 195+14*sin(t/490), QColor(255, 186, 54, 154))
            self.soy_symbols(p, t, "Zzz", 330, 526, 115)
        elif self.phase == "soy_jazz":
            p.setBrush(Qt.NoBrush)
            for i in range(3):
                u = (t/1800+i/3)%1
                r = 52+109*u
                p.setPen(QPen(QColor(255, 224, 121, round(190*sin(pi*u))), 4))
                p.drawEllipse(QPointF(625, 455), r, r)
            self.soy_symbols(p, t, "♪♫♪♫", 624, 438, 109)
        elif self.phase == "soy_declare":
            cone = QPainterPath(QPointF(352, 0))
            cone.lineTo(-38, 935)
            cone.quadTo(111, 1020, 306, 935)
            cone.lineTo(414, 0)
            light = QLinearGradient(365, 0, 135, 950)
            light.setColorAt(0, QColor(255, 244, 153, 35))
            light.setColorAt(.65, QColor(255, 160, 168, 88))
            light.setColorAt(1, QColor(255, 218, 124, 118))
            p.fillPath(cone, light)
            self.glow(p, 127, 930, 180, QColor(255, 144, 147, 129))
            self.draw_soy_speech(p)
        elif self.phase == "soy_skyline":
            self.draw_soy_skyline(p, t)
        p.restore()

    def soy_symbols(self, p, t, symbols, x, y, rise):
        for i, symbol in enumerate(symbols):
            u = (t/2400+i/len(symbols))%1
            p.setOpacity(sin(pi*u)**.6)
            pos = QPointF(x+110*u+23*sin(7*u+i), y-rise*u)
            font = QFont("Segoe UI Symbol", -1, QFont.Bold)
            font.setPixelSize(46 if self.phase == "soy_jazz" else 32)
            p.setFont(font)
            p.setPen(QColor("#672914"))
            p.drawText(pos+QPointF(2, 3), symbol)
            p.setPen(QColor("#fff097"))
            p.drawText(pos, symbol)

    def draw_soy_speech(self, p):
        bubble = QPainterPath()
        box = QRectF(24, 509, 410, 98)
        bubble.addRoundedRect(box, 38, 38)
        tail = QPainterPath(QPointF(160, 598))
        tail.lineTo(124, 645)
        tail.lineTo(222, 598)
        tail.closeSubpath()
        green = QColor("#123f33")
        p.setPen(QPen(green, 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor("#fff2ae"))
        p.drawPath(bubble.united(tail))
        font = QFont("Microsoft YaHei UI", -1, QFont.Bold)
        font.setPixelSize(44)
        p.setFont(font)
        p.drawText(box, Qt.AlignCenter, "本小姐就是豆奶啦")

    def draw_soy_skyline(self, p, t):
        p.setClipPath(self.mouse_arch(895, 108, 1205, 735), Qt.IntersectClip)
        for i, x in enumerate((948, 1158)):
            tip = x+155*sin(t/1450+i*pi)
            beam = QPainterPath(QPointF(x, 554))
            beam.lineTo(tip-63, 137)
            beam.lineTo(tip+63, 137)
            light = QLinearGradient(x, 554, tip, 137)
            light.setColorAt(0, QColor(255, 216, 112, 125))
            light.setColorAt(1, QColor(255, 232, 161, 0))
            p.fillPath(beam, light)
            u = (t/2450+i*.5)%1
            if u < .45:
                x, y = 1240-856*u, 178+i*76+343*u
                trail = QLinearGradient(x, y, x+75, y-30)
                trail.setColorAt(0, QColor("#fff9cb"))
                trail.setColorAt(1, Qt.transparent)
                p.setPen(QPen(trail, 3))
                p.drawLine(QPointF(x, y), QPointF(x+75, y-30))
                self.sparkle(p, x, y, 9, QColor("#fffde0"))
        windows = ((977, 428), (982, 451), (964, 479), (990, 488), (1002, 533),
                   (1031, 511), (1042, 553), (1076, 485), (1084, 556), (1107, 495),
                   (1127, 454), (1143, 500), (1153, 537), (1129, 626), (1091, 610))
        for i, (x, y) in enumerate(windows):
            strength = max(0, sin(t/350+i*7))
            self.glow(p, x, y, 12, QColor(255, 200, 76, round(160*strength)))
            p.fillRect(QRectF(x-2, y-4, 5, 8), QColor(255, 244, 158, round(235*strength)))

    def mouse_fraction(self, t):
        if self.phase in ("mouse_sleep", "mouse_run"):
            return 1
        u = curve([0, 0, self.duration, 1], t)
        return 1-u if self.phase in ("mouse_wake", "mouse_dismount") else u

    def draw_mouse_effects(self, p, t, now):
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        gold = QColor("#ffdf79")
        sun = QColor("#fff8ca")
        power = max(*(self.light or (0, 0)), float(self.phase == "mouse_sleep"))
        if power:
            flicker = sin(now/123) + .55*sin(now/57)
            self.glow(p, 86, 682, 151+8*flicker, QColor(255, 151, 31, round(172*power)))
            self.glow(p, 86, 682, 62+5*flicker, QColor(255, 244, 142, round(212*power)))
        if self.phase == "mouse_sleep":
            p.setPen(gold)
            for i in range(3):
                u = (t/2550+i/3)%1
                p.setOpacity(sin(pi*u)**.6)
                font = QFont("Georgia", 24, QFont.Bold)
                font.setPixelSize(round(30+24*u))
                p.setFont(font)
                p.drawText(QPointF(393+53*u+12*sin(u*7), 501-148*u), "Z" if i == 0 else "z")
        elif self.phase == "mouse_nibble":
            p.setPen(Qt.NoPen)
            p.setBrush(gold)
            for i in range(12):
                u = (t/690+i*.31)%1
                p.setOpacity(sin(pi*u))
                x, y = 685+sin(i*4)*96*u, 502-(72+i*6)*u
                if i%3:
                    p.drawEllipse(QPointF(x, y), 5, 4)
                else:
                    self.sparkle(p, x, y, 14, sun)
        elif self.phase == "mouse_run":
            p.setBrush(Qt.NoBrush)
            for i in range(3):
                p.setPen(QPen(gold, 5, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(QRectF(82, 731, 223, 235), round((i*120-t*.43)*16), 59*16)
                x = 286+28*sin(t/85+i)
                p.setPen(QPen(sun, 4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, 835+i*29), QPointF(x+45+i*8, 829+i*29))
            for i in range(10):
                angle = t/195+i*2*pi/10
                self.sparkle(p, 195+127*cos(angle), 849+133*sin(angle), 7+4*sin(i+t/87), sun)
        elif self.phase in ("mouse_peek", "mouse_scout"):
            p.setPen(Qt.NoPen)
            p.setBrush(sun)
            for i in range(30):
                u = (t/3100+i*.137)%1
                p.setOpacity(sin(pi*u))
                p.drawEllipse(QPointF(890+i*83%222+12*sin(u*6), 688-242*u), 3, 3)
            p.setOpacity(1)
            p.translate(1080, 573+9*sin(t/168))
            size = curve([0, .1, 230, 1.12, 350, 1, self.duration-220, 1, self.duration, .1], t)
            p.scale(size, size)
            p.drawEllipse(QPointF(-31, 45), 9, 9)
            p.drawEllipse(QPointF(), 41, 41)
            p.setPen(QColor("#a45125"))
            font = QFont("Georgia", 30, QFont.Bold)
            font.setPixelSize(61)
            p.setFont(font)
            p.drawText(QRectF(-41, -44, 82, 82), Qt.AlignCenter, "?" if self.phase == "mouse_peek" else "!")
            self.sparkle(p, 43, -37, 15, gold)
        p.restore()

    def shell_fraction(self, t):
        if self.phase == "capy_sleep":
            return 1
        u = curve([0, 0, self.duration, 1], t)
        return 1-u if self.phase == "capy_wake" else u

    def draw_reef_light(self, p, night, warm):
        p.save()
        p.setClipPath(self.reef_arch(885, 105, 695), Qt.IntersectClip)
        tint = QLinearGradient(0, 105, 0, 695)
        tint.setColorAt(0, QColor(27, 90, 174, round(158*night+46*warm)))
        tint.setColorAt(1, QColor(7, 22, 105, round(193*night+76*warm)))
        p.fillRect(QRectF(885, 105, 369, 590), tint)
        for i in range(55):
            x, y = 885+i*i*137%369, 105+i*83%590
            self.glow(p, x, y, 9, QColor(68, 247, 255, round(130*night)))
            p.setBrush(QColor(191, 255, 252, round(230*night)))
            p.drawEllipse(QPointF(x, y), 2, 2)
        p.restore()
        self.glow(p, 596, 540, 182, QColor(22, 192, 255, round(125*night+65*warm)))
        self.glow(p, 596, 540, 78, QColor(149, 255, 255, round(132*night+88*warm)))

    @staticmethod
    def bubbles(p, t, x, y, height, count):
        for i in range(count):
            u = (t/2900+i/count)%1
            cx = x+33*sin(i*17+u*5)+16*sin(i*11)
            cy = y-height*u
            r = (7+i*7%15)*sin(pi*u)**.5
            sheen = QLinearGradient(cx-r, cy-r, cx+r, cy+r)
            sheen.setColorAt(0, QColor(255, 255, 255, 210))
            sheen.setColorAt(.5, QColor(84, 240, 255, 45))
            sheen.setColorAt(1, QColor(252, 179, 255, 180))
            p.setBrush(sheen)
            p.setPen(QPen(QColor(217, 255, 255, 210), 2))
            p.drawEllipse(QPointF(cx, cy), r, r)
            p.setBrush(Qt.white)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx-r*.36, cy-r*.42), r*.22, r*.16)

    def draw_reef_effects(self, p, t):
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        if self.phase in ("capy_settle", "capy_sleep", "capy_wake"):
            p.setOpacity(self.shell_fraction(t))
            self.glow(p, 325, 626, 224, QColor(255, 222, 251, round(155+34*sin(t/630))))
            self.bubbles(p, t, 394, 620, 225, 6)
            if self.phase == "capy_sleep":
                p.setPen(QColor(222, 251, 255, 225))
                font = QFont("Segoe UI", 22, QFont.Bold)
                font.setPixelSize(35)
                p.setFont(font)
                p.drawText(QPointF(207, 514+8*sin(t/510)), "Zzz")
        elif self.phase == "capy_bubbles":
            self.glow(p, 596, 540, 134+24*sin(t/300), QColor(0, 231, 255, 180))
            self.glow(p, 596, 540, 58, QColor(194, 255, 255, 215))
            self.bubbles(p, t, 596, 516, 216, 11)
        elif self.phase == "capy_splash":
            u = (t%710)/710
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(224, 255, 255, round(240*(1-u))), 5))
            p.drawEllipse(QPointF(136, 820), 40+67*u, 9+15*u)
            p.setPen(QPen(Qt.white, 3))
            p.setBrush(QColor(53, 223, 245, 205))
            for i in range(12):
                v = (u+i*.31)%1
                x = 182+(i-6)*24*v
                y = 840-4*v*(1-v)*(66+i*43%132)
                p.drawEllipse(QPointF(x, y), 6, 11)
        elif self.phase == "capy_reef":
            p.setClipPath(self.reef_arch(885, 105, 695), Qt.IntersectClip)
            p.setPen(Qt.NoPen)
            for i in range(4):
                x = 1050+i*74+14*sin(t/880+i)
                ray = QPainterPath(QPointF(x, 105))
                ray.lineTo(x+22, 105)
                ray.lineTo(x-160, 650)
                ray.lineTo(x-278, 650)
                p.fillPath(ray, QColor(255, 255, 214, round(34+15*sin(t/560+i))))
            self.bubbles(p, t, 1170, 668, 474, 9)
            for i in range(5):
                p.save()
                p.translate(845+(t*.105+i*103)%467, 256+i*53+16*sin(t/360+i))
                p.scale(.74+.12*(i%3), 1)
                p.setBrush(QColor("#267ba4" if i%2 else "#3879a1"))
                tail = QPainterPath(QPointF(-13, 0))
                tail.lineTo(-34, -13)
                tail.lineTo(-34, 13)
                p.drawPath(tail)
                p.drawEllipse(QPointF(), 22, 13)
                p.setBrush(Qt.white)
                p.drawEllipse(QPointF(11, -3), 3, 3)
                p.restore()
        p.restore()

    def draw_cabin_light(self, p, night, warm):
        glass = QPainterPath(QPointF(886, 662))
        glass.lineTo(886, 372)
        glass.cubicTo(890, 194, 1008, 98, 1168, 79)
        glass.lineTo(1168, 706)
        glass.closeSubpath()
        bars = QPainterPath()
        bars.setFillRule(Qt.WindingFill)
        bars.addRect(QRectF(1012, 90, 20, 490))
        for y, end in ((301, 282), (450, 456)):
            rail = QPainterPath(QPointF(878, y))
            rail.lineTo(1195, end)
            rail.lineTo(1195, end+17)
            rail.lineTo(878, y+17)
            rail.closeSubpath()
            bars.addPath(rail)
        bars.addRoundedRect(QRectF(967, 572, 112, 190), 56, 56)
        glass = glass.subtracted(bars)
        glass.addRoundedRect(QRectF(993, 596, 60, 95), 30, 30)
        tint = QLinearGradient(0, 75, 0, 720)
        tint.setColorAt(0, QColor(255, 107, 68, round(184*warm)))
        tint.setColorAt(1, QColor(255, 204, 80, round(62*warm)))
        p.fillPath(glass, tint)
        if night:
            tint.setColorAt(0, QColor(25, 36, 94, round(224*night)))
            tint.setColorAt(1, QColor(49, 56, 114, round(116*night)))
            p.fillPath(glass, tint)
            moon = QPainterPath()
            moon.addEllipse(QPointF(1096, 187), 38, 38)
            cut = QPainterPath()
            cut.addEllipse(QPointF(1114, 172), 34, 34)
            gold = QColor(255, 244, 183, round(255*night))
            self.glow(p, 1096, 187, 86, QColor(255, 222, 149, round(100*night)))
            p.fillPath(moon.subtracted(cut), gold)
            for x, y, size in ((986,213,10),(948,267,6),(1136,127,7),(1057,251,8),(1131,239,11)):
                self.sparkle(p, x, y, size, gold)
            self.glow(p, 305, 650, 203, QColor(255, 169, 50, round(210*night)))

    def draw_dog_effects(self, p, t):
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        p.setPen(Qt.NoPen)
        if self.phase == "dog_sleep":
            self.glow(p, 302, 641, 146, QColor(255, 201, 84, 145))
            p.setPen(QColor("#ffedb1"))
            for i, letter in enumerate("Zzz"):
                u = (t/2450+i/3)%1
                p.setOpacity(sin(pi*u)**.5)
                font = QFont("Segoe UI")
                font.setBold(True)
                font.setPixelSize(round(24+15*u))
                p.setFont(font)
                p.drawText(QPointF(352+32*u+8*sin(2*pi*u), 624-122*u), letter)
        elif self.phase == "dog_eat":
            for i in range(12):
                u = (t/840+i/12)%1
                x = 545+(-1 if i%2 else 1)*(28+85*u)
                y = 684-(80+24*(i%4))*u
                p.setOpacity(sin(pi*u)**.5)
                p.setBrush(QColor("#e99127"))
                p.drawEllipse(QPointF(x, y), 8, 7)
                self.sparkle(p, x-9, y-9, 16 if i%3 else 23, QColor("#fff39a"))
        elif self.phase == "dog_play":
            self.draw_tennis_ball(p, t)
        elif self.phase == "dog_watch":
            self.draw_butterfly(p, t)
        p.restore()

    def draw_tennis_ball(self, p, t):
        u = min(1, t/self.duration)
        arc = (3*u)%1
        height = 4*arc*(1-arc)*(320-170*u)
        x = 476+207*sin(pi*u)
        p.setBrush(QColor(94, 56, 18, round(98-height*.24)))
        p.drawEllipse(QPointF(x, 892), 48-height*.065, 11)
        stretch = 1+.14*abs(2*arc-1)-.42*max(0, 1-14*min(arc, 1-arc))
        p.translate(x, 892-height-39*stretch)
        p.scale(1/stretch, stretch)
        p.rotate(720*u)
        ball = QRadialGradient(-13, -16, 58)
        ball.setColorAt(0, QColor("#fffca6"))
        ball.setColorAt(.63, QColor("#d7e736"))
        ball.setColorAt(1, QColor("#97ad22"))
        p.setBrush(ball)
        p.setPen(QPen(QColor("#9ca321"), 2))
        p.drawEllipse(QPointF(), 39, 39)
        p.setPen(QPen(QColor("#fffce3"), 5))
        p.setBrush(Qt.NoBrush)
        for side in (-1, 1):
            seam = QPainterPath(QPointF(side*29, -24))
            seam.cubicTo(side*8, -16, side*8, 16, side*29, 24)
            p.drawPath(seam)

    def draw_butterfly(self, p, t):
        for x in (1005, 1090, 1150):
            ray = QPainterPath(QPointF(x, 289))
            ray.lineTo(x-203, 876)
            ray.lineTo(x-314, 858)
            p.fillPath(ray, QColor(255, 242, 165, 58))
        p.translate(1086+49*sin(t/470), 509+102*sin(t/565)+16*sin(t/110))
        self.glow(p, 0, 0, 103, QColor(255, 246, 153, 181))
        p.rotate(17*sin(t/250))
        p.scale(.42+.58*abs(sin(t/84)), 1)
        for side in (-1, 1):
            p.setPen(QPen(QColor("#a76731"), 3))
            p.drawLine(QPointF(0, -12), QPointF(side*11, -30))
            p.setBrush(QColor("#aff3ce"))
            p.drawEllipse(QPointF(side*16, 12), 15, 15)
            p.setBrush(QColor("#fff594"))
            p.drawEllipse(QPointF(side*20, -12), 18, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#fffdeb"))
            p.drawEllipse(QPointF(side*24, -19), 6, 7)
        p.setBrush(QColor("#905434"))
        p.drawEllipse(QPointF(), 5, 19)

    def draw_egg_effects(self, p, t):
        p.save()
        p.scale(self.width()/1254, self.height()/1254)
        gold = QColor("#ffbe42")
        if self.phase == "egg_sleep":
            self.glow(p, 265, 561, 198, QColor(255, 239, 158, 160))
            p.setPen(QColor("#fff5c7"))
            for i, letter in enumerate("Zzz"):
                u = (t/2600 + i/3) % 1
                p.setOpacity(sin(pi*u))
                font = QFont("Georgia", -1, QFont.Bold)
                font.setPixelSize(round(21+24*u))
                p.setFont(font)
                p.drawText(QPointF(340+42*u+9*sin(7*u), 495-126*u), letter)
        elif self.phase == "egg_baked":
            self.glow(p, 639, 526, 155, QColor(255, 160, 22, 200))
            p.setBrush(QColor(255, 192, 60, 120))
            p.drawRoundedRect(QRectF(582, 488, 114, 78), 14, 14)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 251, 231), 6, Qt.SolidLine, Qt.RoundCap))
            for i in range(3):
                u = (t/1550+i/3)%1
                x, y = 601+38*i, 490-148*u
                p.setOpacity(.85*sin(pi*u))
                steam = QPainterPath(QPointF(x, y))
                steam.cubicTo(x-36, y-35, x+38, y-42, x, y-79)
                p.drawPath(steam)
        elif self.phase == "egg_wobble":
            p.translate(104, 751)
            p.rotate(24*sin(t*pi/420))
            p.setBrush(Qt.NoBrush)
            for i in range(2):
                u = (t/840+i/2)%1
                r = 74+24*u
                p.setOpacity(sin(pi*u))
                p.setPen(QPen(gold, 6, Qt.SolidLine, Qt.RoundCap))
                for a in (-27, 153):
                    p.drawArc(QRectF(-r, -r-9, 2*r, 2*r+18), a*16, 54*16)
                p.setPen(QPen(QColor("#fffbd0"), 4))
                for side in (-1, 1):
                    p.drawEllipse(QPointF(side*48, -r-8), 8*u, 8*u)
        elif self.phase == "egg_bask":
            self.glow(p, 1045, 295, 180, QColor(255, 230, 98, 205))
            for i in range(3):
                x = 835+i*88+30*sin(t/760+i)
                beam = QPainterPath(QPointF(1045, 295))
                beam.lineTo(x-72, 900)
                beam.lineTo(x+72, 900)
                beam.closeSubpath()
                p.fillPath(beam, QColor(255, 244, 157, 43))
            p.setPen(QPen(gold, 3))
            p.setBrush(QColor("#fffac4"))
            for i in range(12):
                u = (t/2400+i*.37)%1
                x, y = 1045+u*(190*sin(i*4)-83)+14*sin(8*u+i), 295+533*u
                r = 18*sin(pi*u)
                star = QPainterPath(QPointF(x, y-r))
                for dx, dy in ((.23,-.23),(1,0),(.23,.23),(0,1),(-.23,.23),(-1,0),(-.23,-.23)):
                    star.lineTo(x+dx*r, y+dy*r)
                star.closeSubpath()
                p.drawPath(star)
        p.restore()

    def render_pet(self, p, t, now):
        look = (0, 0)
        if self.phase in ("capy_bubbles", "capy_reef"):
            look = (10*self.direction, -9+4*sin(t/420))
        if self.phase == "dog_watch":
            look = (10, -7+5*sin(t/565))
        elif self.phase == "dog_eat":
            look = (-5, 7)
        action, walk_time = self.action, now-self.start
        if self.phase == "soy_jazz":
            look = (-12, -6)
        elif self.phase == "soy_skyline":
            look = (13, -10+3*sin(t/730))
        if self.phase == "mouse_run":
            # Loop the stride without invoking the room's walk-to-target logic.
            action, walk_time = "walk", t*1.75
            t = min(t, 1000)
        elif self.phase == "mouse_nibble":
            look = (-12, -5)
        elif self.phase == "mouse_scout":
            look = (-10, -8)
        self.pose = self.pet.art.render(p, action, t, now, 0., look, self.direction,
                                       curve([0,1,85,0,125,0,240,1], now%4400), self.previous,
                                       walk_time=walk_time)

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
            if self.layout_spec is LOUNGE and self.phase:
                self.draw_soy_effects(p, t)
            if self.layout_spec is BURROW:
                self.draw_mouse_effects(p, t, now)
            if self.character == "milk_egg" and self.phase:
                self.draw_egg_effects(p, t)
            if self.character == "milk_capy" and self.phase:
                self.draw_reef_effects(p, t)
            if self.character == "milk_dog" and self.phase:
                self.draw_dog_effects(p, t)
            p.save()
            if self.phase in ("mouse_settle", "mouse_sleep", "mouse_wake") and self.mouse_fraction(t) > .78:
                visible = QPainterPath()
                visible.addRect(QRectF(self.rect()))
                p.setClipPath(visible.subtracted(self.quilt_front), Qt.IntersectClip)
            if self.phase in ("egg_roll", "egg_sleep", "egg_wake") and self.nest_fraction(t) > .7:
                visible = QPainterPath()
                visible.addRect(QRectF(self.rect()))
                p.setClipPath(visible.subtracted(self.egg_nest_cover), Qt.IntersectClip)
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
            if self.character == "milk_egg":
                p.translate(0, -80)
                p.rotate(self.egg_motion(t)[1])
                p.translate(0, 80)
            if self.phase == "soy_jazz":
                p.rotate(6*sin(2*pi*t/1200))
                p.scale(1, 1-.035*sin(pi*t/600)**2)
            if self.phase == "mouse_nibble":
                p.rotate(-7*sin(pi*t/self.duration))
            if self.phase == "capy_bubbles":
                p.rotate(-3 + 4*sin(t/390))
            if self.phase == "dog_eat":
                bite = sin(pi*t/420)**2
                # Plant the paws beside the bowl so the muzzle can dip over its rim.
                lean = self.bowl_lean(t)
                p.shear(lean*(.12+.28*bite), 0)
                p.rotate(-6*lean*bite)
                p.scale(1+.05*bite, 1-.33*bite)
            elif self.phase == "dog_watch":
                p.rotate(6+4*sin(t/330))
            if self.phase == "pickup":
                dip = curve([0,0,300,1,760,0],t)
                p.shear(.16*dip,0)
                p.scale(1+.08*dip,1-.27*dip)
            if self.action == "walk":
                # Keep the gait and turn timing independent of travel distance.
                t = min(t,150) + max(0,min(t-150,self.duration-300))*1770/(self.duration-300) + max(0,t-self.duration+150)
            p.scale(.305, .305)
            p.translate(-290, -715)
            if self.character != "milk_frog":
                self.render_pet(p, t, now)
            elif self.phase in ("climb","descend"):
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
                self.render_pet(p, t, now)
            p.restore()
            self.draw_ball(p,now-self.start,x,y,scale)
            # One common layer keeps the moving character and ball in the room light.
            if self.light and self.light[0]:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(20,30,76,round(71*self.light[0])))
                p.drawRoundedRect(QRectF(self.rect()),22,22)
            if self.speaker:
                self.draw_invitation(p,x,y,scale)
