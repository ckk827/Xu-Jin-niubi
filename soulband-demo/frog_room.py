"""The room uses the pet's original articulated artwork and its own motion clock."""
from pathlib import Path
import random
from PySide6.QtCore import Qt, QTimer, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPixmap, QPainterPath
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QPushButton
from Milk_Frog_Qt.frog import clock, DURATION, curve


class FrogRoom(QWidget):
    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setMinimumSize(300, 310)
        self.setAccessibleName("奶蛙的小房间，点奶蛙互动，点地毯让它走过去")
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点奶蛙摸摸它，点地毯让它走过去")
        self.dance_button = QPushButton("♫  跳支舞", self)
        self.dance_button.setStyleSheet("QPushButton {color:#205a49;background:#fffdf2;border-radius:15px;padding:7px 14px} QPushButton:hover {background:#ffdf80}")
        self.dance_button.move(14,14)
        self.dance_button.clicked.connect(lambda: self.react("dance"))
        self.scene = QSvgRenderer(str(Path(__file__).parent / "static/milk/room.svg"))
        self.background = QPixmap()
        self.x = self.target = self.origin = 300
        self.direction = 1
        self.pose = None
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.step)
        self.react("wave")

    def showEvent(self, event):
        self.timer.start()

    def hideEvent(self, event):
        self.timer.stop()
        if self.action=="dance":
            self.react("idle")

    def react(self, action):
        if getattr(self,"action",None)=="dance":
            self.pet.stop_dance()
        self.previous = self.pose
        self.timer.setInterval(16)
        self.action = action if action in DURATION else "idle"
        self.start = clock()
        self.pet.play_effect(self.action)
        self.next_move = self.start + DURATION.get(self.action, 0) + random.randint(2400, 4800)
        self.update()

    def walk(self, target):
        self.origin, self.target = self.x, max(135, min(target, 465))
        self.direction = 1 if self.target > self.x else -1
        self.react("walk")

    def step(self):
        interval = 40 if self.action=="idle" else 16
        if self.timer.interval()!=interval:
            self.timer.setInterval(interval)
        now = clock()
        if self.action == "walk":
            u = max(0, min(1, (now - self.start - 125) / 1820))
            self.x = self.origin + (self.target - self.origin) * u
        if self.action != "idle" and now - self.start >= DURATION[self.action]:
            self.previous = self.pose
            self.action = "idle"
            self.start = now
        if self.action=="dance" and (self.pet.quiet or not self.pet.sound):
            self.pet.stop_dance()
        chat = self.pet.companion.chat
        listening = chat is not None and chat.queue is not None
        if listening and not self.pet.quiet:
            self.next_move = now + 2500
            if self.action == "idle":
                self.direction = 1
                self.react("tilt")
        elif now >= self.next_move:
            if self.pet.quiet:
                self.react("nap")
            elif random.random() < .55:
                self.walk(random.randint(355, 455) if self.x < 300 else random.randint(145, 245))
            else:
                self.react(random.choice(["glance", "tilt", "stretch"]))
        # Invalidate the moving character and its shadow, not the entire room.
        scale = min(self.width(),self.height()) / 600
        left = self.x*self.width()/600
        self.update(QRectF(left-116*scale,self.height()*.81-240*scale,232*scale,266*scale).toAlignedRect())

    def mousePressEvent(self, event):
        x = event.position().x() * 600 / self.width()
        if abs(self.x-x) < 75:
            height = (self.height()*.81-event.position().y()) / (min(self.width(),self.height())/600)
            self.react("pat" if height>114 else "tickle" if height>20 else "nuzzle")
        else:
            self.walk(x)

    def paintEvent(self, event):
        if self.background.size() != self.size():
            self.background = QPixmap(self.size())
            self.background.fill(Qt.transparent)
            self.background.fill(Qt.transparent)
            with QPainter(self.background) as p:
                p.setRenderHint(QPainter.Antialiasing)
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(self.rect()), 22, 22)
                p.setClipPath(clip)
                self.scene.render(p, QRectF(self.rect()))
        now = clock()
        scale = min(self.width(), self.height()) / 600
        with QPainter(self) as p:
            p.drawPixmap(0, 0, self.background)
            p.translate(self.x*self.width()/600, self.height()*.81)
            p.scale(scale, scale)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(29, 67, 53, 65))
            p.drawEllipse(QPointF(0, 0), 84, 13)
            p.scale(.305, .305)
            p.translate(-290, -715)
            self.pose = self.pet.art.render(p, self.action, now-self.start, now, 0.,
                                            (0, 0), self.direction,
                                            curve([0,1,85,0,125,0,240,1],now%4400), self.previous)
