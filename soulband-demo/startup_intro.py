"""Desktop wordmark, painted in logical pixels while the web view loads."""
from pathlib import Path

from PySide6.QtCore import QUrl, Qt, QRectF, QPointF, QElapsedTimer, QTimer, Signal, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QWidget, QGraphicsOpacityEffect, QStackedLayout


def ease(ms, start, duration):
    t = min(1., max(0., (ms - start) / duration))
    return t * t * (3 - 2 * t)


def draw_intro(p, width, height, ms):
    p.fillRect(0, 0, width, height, QColor("#f8f7ef"))
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.translate(width / 2, height / 2)
    scale = min(width / 900, height / 560, 1.22)
    p.scale(scale, scale)
    font = QFont("Segoe UI")
    font.setWeight(QFont.Black)
    font.setPixelSize(116)
    p.setFont(font)
    advance = QFontMetricsF(font).horizontalAdvance
    s, oul, b, and_ = map(advance, ("S", "oul", "B", "and"))
    half = (s + oul + b + and_) / 2
    move = ease(ms, 520, 620)
    # Centre SB first, then SoulB, and finally the entire word.
    gap = 8 + (oul - 8) * move
    reveal = ease(ms, 1070, 410)
    x_s = -(s + gap + b + and_ * reveal) / 2
    x_b = x_s + s + gap
    p.setPen(QColor("#21594c"))
    p.setOpacity(ease(ms, 0, 390))
    p.drawText(QPointF(x_s, 4), "S")
    p.drawText(QPointF(x_b, 4), "B")
    p.setOpacity(reveal)
    p.drawText(QPointF(x_s + s, 4), "oul")
    p.drawText(QPointF(x_b + b, 4), "and")
    # Switch the composition during the fully opaque part of one white flash.
    if ms >= 1760:
        length = half - 6
        p.setPen(QPen(QColor("#dcae43"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(-length, 32), QPointF(length, 32))
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(24)
        font.setWeight(QFont.DemiBold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(font)
        p.setPen(QColor("#365f52"))
        caption = "宿伴--寝室中的第五人"
        p.drawText(QPointF(-QFontMetricsF(font).horizontalAdvance(caption)/2, 86), caption)
    flash = ease(ms, 1640, 100) - ease(ms, 1780, 180)
    if flash:
        p.resetTransform()
        p.setOpacity(flash)
        p.fillRect(0, 0, width, height, Qt.white)



class StartupIntro(QWidget):
    finished = Signal()
    duration = 3350
    hold_ms = 300
    fade_ms = 450

    def __init__(self):
        super().__init__()
        self.sound = None
        self.skipped = False
        self.ms = 0
        self.clock = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.setFocusPolicy(Qt.StrongFocus)
        self.progress = self.target = 0
        self.loader = QTimer(self)
        self.loader.setInterval(16)
        self.loader.timeout.connect(self.advance_progress)
        self.setAccessibleName("宿伴启动进度")

    def page_progress(self, percent):
        # The web load signal precedes the first usable application state.
        self.target = max(self.target, round(percent * .9))
        if self.progress < self.target and not self.loader.isActive():
            self.loader.start()

    def page_ready(self):
        self.target = 100
        self.loader.start()
        self.setFocus()

    def advance_progress(self):
        self.progress = min(self.progress + 2, self.target)
        if self.progress == self.target:
            self.loader.stop()
        if self.progress == 100:
            self.setAccessibleName("按任意键进入宿伴 Soulband")
            self.setCursor(Qt.PointingHandCursor)
        self.update()

    def draw_progress(self, painter):
        painter.fillRect(self.rect(), QColor("#f8f7ef"))
        painter.setRenderHint(QPainter.Antialiasing)
        painter.translate(self.width()/2, self.height()/2)
        width = min(370, self.width()*.62)
        font = QFont("Segoe UI")
        font.setWeight(QFont.DemiBold)
        font.setPixelSize(32)
        painter.setFont(font)
        painter.setPen(QColor("#21594c"))
        painter.drawText(QRectF(-100,-69,200,54), Qt.AlignCenter, f"{self.progress}%")
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#dce8de"))
        painter.drawRoundedRect(QRectF(-width/2,-5,width,10),5,5)
        if self.progress:
            end = width*self.progress/100
            painter.setBrush(QColor("#21644f"))
            painter.drawRoundedRect(QRectF(-width/2,-5,end,10),5,5)
            painter.setBrush(QColor("#ffdb70"))
            painter.drawEllipse(QPointF(end-width/2,0),7,7)
        if self.progress == 100:
            font.setFamily("Microsoft YaHei UI")
            font.setPixelSize(17)
            painter.setFont(font)
            painter.setPen(QColor("#21594c"))
            painter.drawText(QRectF(-200,24,400,40), Qt.AlignCenter, self.accessibleName())

    def enable_sound(self):
        # Preload before showing the window. Audio must never block startup.
        path = Path(__file__).parent / "static" / "milk" / "startup.wav"
        if not path.is_file():
            return
        try:
            from PySide6.QtMultimedia import QSoundEffect
            effect = QSoundEffect(self)
            effect.setVolume(.42)
            effect.setSource(QUrl.fromLocalFile(str(path)))
            self.sound = effect
        except (ImportError, RuntimeError, OSError):
            self.sound = None

    def begin(self):
        # Wait for the first exposed foreground frame, including hidden launches.
        if self.clock.isValid() or self.skipped:
            return
        window = self.window()
        if not (window.isActiveWindow() and window.windowHandle() and window.windowHandle().isExposed() and not window.isMinimized()):
            QTimer.singleShot(80, self.begin)
            return
        self.unsetCursor()
        self.setAccessibleName("宿伴--寝室中的第五人，点击或按 Esc 跳过")
        self.clock.start()
        self.last_tick = 0
        self.timer.start(16)
        if self.sound:
            self.sound.play()
        self.setFocus()

    def tick(self):
        # Do not skip whole phases after a stalled compositor frame.
        now = self.clock.elapsed()
        self.ms += min(42, now - self.last_tick)
        self.last_tick = now
        self.update()
        if self.ms >= self.duration + self.hold_ms:
            self.finish()

    def reveal_page(self, stack, page):
        # The page is already painted underneath the intro in StackAll mode.
        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(1.0)
        self.setGraphicsEffect(effect)
        self.fade = QPropertyAnimation(effect, b"opacity", self)
        self.fade.setDuration(self.fade_ms)
        self.fade.setStartValue(1.0)
        self.fade.setEndValue(0.0)
        self.fade.setEasingCurve(QEasingCurve.InOutSine)

        def complete():
            stack.setCurrentWidget(page)
            stack.layout().setStackingMode(QStackedLayout.StackOne)
            self.hide()
            page.setFocus()

        self.fade.finished.connect(complete)
        self.fade.start()

    def finish(self):
        if not self.skipped:
            self.loader.stop()
            self.skipped = True
            self.timer.stop()
            if self.sound:
                self.sound.stop()
            self.update()
            self.finished.emit()

    def mousePressEvent(self, event):
        if self.clock.isValid():
            self.finish()
        elif self.progress == 100:
            self.begin()

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            return
        if not self.clock.isValid():
            if self.progress == 100:
                self.begin()
        elif event.key() in (Qt.Key_Escape, Qt.Key_Space, Qt.Key_Return):
            self.finish()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event):
        with QPainter(self) as painter:
            if not self.clock.isValid() and not self.skipped:
                self.draw_progress(painter)
                return
            draw_intro(painter, self.width(), self.height(),
                       self.duration if self.skipped else self.ms)
