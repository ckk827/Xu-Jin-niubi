"""A mirrored fan of floating controls, anchored beside the desktop pet."""
from functools import lru_cache

from PySide6.QtCore import Qt, QSize, QTimer, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QLabel


# Simple rounded silhouettes stay legible at desktop scale.
GLYPHS = {
    'chat': 'M4 17Q2 15 2 11A10 8 0 1 1 12 19H9L4 22Z M8 10Q12 15 16 10',
    'home': 'M2 11L12 3 22 11H20V21H14V14H10V21H4V11Z',
    'list': 'M8 5H5V21H19V5H16 M9 3H15V7H9Z M8 13L11 16 16 11',
    'play': 'M12 2L15 8 22 10 17 15 18 22 12 18 6 22 7 15 2 10 9 8Z',
    'prefs': 'M3 7H8M13 7H21M3 17H14M19 17H21 M8 7a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M14 17a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
    'back': 'M20 12H4L11 5M4 12L11 19',
    'bell': 'M4 17H20Q18 15 18 10A6 6 0 0 0 6 10Q6 15 4 17Z M10 21H14',
    'mail': 'M3 5H21V19H3Z M3 6L12 13 21 6',
    'heart': 'M12 21L4 13C-3 5 7 0 12 7C17 0 27 5 20 13Z',
    'moon': 'M12 3A9 9 0 1 0 21 14A8 8 0 0 1 12 3Z',
    'face': 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M9 9V10M15 9V10M9 14Q12 18 15 14',
    'eye': 'M2 12Q12 -2 22 12Q12 26 2 12Z M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
    'size': 'M4 10V4H10M14 20H20V14M4 4L20 20',
    'right': 'M4 12H20L13 5M20 12L13 19',
    'sound': 'M3 9H7L12 4V20L7 15H3Z M16 9Q19 12 16 15M19 6Q25 12 19 18',
    'hide': 'M3 8Q12 21 21 8M7 13L4 17M12 15V20M17 13L20 17',
    'exit': 'M12 2V11M7 5A9 9 0 1 0 17 5',
}


@lru_cache(None)
def glyph(name):
    stroke = '#a54c3e' if name == 'exit' else '#205949'
    fill = {'play':'#ffd865','heart':'#ffa997','moon':'#ffdf83','bell':'#ffcf77',
            'chat':'#fffbea','home':'#b3e4cb','mail':'#ffde99'}.get(name,'none')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path stroke="{stroke}" stroke-width="1.9" stroke-linejoin="round" '
           f'stroke-linecap="round" fill="{fill}" d="{GLYPHS[name]}"/></svg>')
    pix = QPixmap(66,66)
    pix.fill(Qt.transparent)
    with QPainter(pix) as painter:
        QSvgRenderer(svg.encode()).render(painter)
    return QIcon(pix)


class BubbleMenu(QDialog):
    def __init__(self, pet, point):
        super().__init__(pet, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint |
                         Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoMouseReplay)
        self.setAccessibleName(pet.profile[0]+'互动菜单')
        self.pet = pet
        self.area = (QApplication.screenAt(point) or pet.screen()).availableGeometry()
        self.left = pet.geometry().center().x() > self.area.center().x()
        self.motion = QVariantAnimation(self)
        self.motion.setStartValue(0.)
        self.motion.setEndValue(1.)
        self.motion.setDuration(170)
        self.motion.setEasingCurve(QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.arrange)
        self.level = QLabel(self, Qt.ToolTip | Qt.FramelessWindowHint |
                            Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.level.setAttribute(Qt.WA_ShowWithoutActivating)
        self.level.setAttribute(Qt.WA_TranslucentBackground)
        self.level.setStyleSheet('QLabel {background:#fff8d9;color:#215949;border:2px solid #ffdc75;'
                                 'border-radius:19px;padding:7px 17px;font:600 15px "Microsoft YaHei UI"}')
        self.level.setAlignment(Qt.AlignCenter)
        self.level_timer = QTimer(self)
        self.level_timer.setInterval(150)
        self.level_timer.timeout.connect(self.update_level)
        self.items = []
        self.result_action = None
        self.page = ''
        self.show_page('play' if pet.resume_play_menu and pet.action!='bounce' else 'main')

    def showEvent(self, event):
        super().showEvent(event)
        if self.pet.companion:
            self.update_level()
            self.level_timer.start()

    def hideEvent(self, event):
        self.level_timer.stop()
        self.level.hide()
        super().hideEvent(event)

    def set_level_visible(self, enabled):
        self.pet.show_level = enabled
        if self.pet.settings:
            self.pet.settings.setValue('showLevel', enabled)
        self.update_level()

    def update_level(self):
        growth = self.pet.active_growth
        if not self.show_level or not growth or not self.isVisible():
            self.level.hide()
            return
        label = f"{self.pet.profile[0]}  Lv.{growth.get('level', 1)}   ·   {growth.get('xp', 0)} 经验"
        if self.level.text() != label:
            self.level.setText(label)
            self.level.adjustSize()
        a, pet = self.area, self.pet.geometry()
        w, h = self.level.width(), self.level.height()
        x = max(a.left(), min(pet.center().x()-w//2, a.right()+1-w))
        y = pet.top()+round(pet.height()*.08)-h-10
        if y < a.top():
            y = min(pet.bottom()+4, a.bottom()+1-h)
        self.level.move(x, y)
        if not self.level.isVisible():
            self.level.show()

    @property
    def show_level(self):
        if not hasattr(self.pet, 'show_level'):
            settings = self.pet.settings
            self.pet.show_level = settings.value('showLevel', True, type=bool) if settings else True
        return self.pet.show_level

    def add(self, label, symbol, target, *, state=None, primary=False, cycle=False):
        item = QPushButton(glyph(symbol), ' '+label, self)
        item.setAccessibleName(label)
        item.setIconSize(QSize(22,22))
        item.setAutoDefault(False)
        item.setCursor(Qt.PointingHandCursor)
        item.setCheckable(state is not None)
        if state is not None:
            item.setChecked(state)
        item.setProperty('group', isinstance(target,str) and symbol!='back')
        item.setProperty('cycle', cycle)
        item.setProperty('tone','sun' if primary else 'rose' if symbol=='exit' else 'milk')
        item.clicked.connect(lambda checked: self.select(item,target,checked))
        self.items.append(item)

    def select(self, item, target, checked):
        if isinstance(target,str):
            self.show_page(target)
        elif item.property('cycle'):
            label = target()
            item.setAccessibleName(label)
            item.setText(' '+label)
        elif item.isCheckable() and self.page=='prefs':
            target(checked)
            self.decorate(item)
        else:
            self.result_action = target
            self.accept()

    def show_page(self, page):
        self.motion.stop()
        for item in self.items:
            item.hide()
            item.deleteLater()
        self.items.clear()
        self.page = page
        self.pet.resume_play_menu = page == 'play'
        pet, host = self.pet, self.pet.companion
        character = pet.profile[0]
        if page != 'main':
            self.add('返回','back','prefs' if page=='size' else 'main')
        if page=='main':
            if host:
                self.add(f'和{character}聊聊','chat',host.open_chat,primary=True)
                self.add('打开宿伴','home',host.open_window)
                self.add('寝室事务','list','dorm')
            self.add('陪我玩','play','play',primary=not host)
            self.add_bounce_toggle()
            self.add(character+'偏好','prefs','prefs')
            if host:
                self.add('隐藏'+character,'hide',lambda p=pet: host.hide_pet(p))
        elif page=='dorm':
            for label,symbol,key in [('我的提醒','bell','inbox'),('公共待办','list','affairs'),
                                     ('寝室公约','heart','agreement'),('室友留言','mail','private')]:
                self.add(label,symbol,lambda k=key:host.navigate(k))
        elif page=='play':
            self.add(pet.profile[2],'play',lambda:pet.act(pet.profile[1]),primary=True)
            self.add_bounce_toggle()
            self.add('起身' if pet.sitting else '坐下','face',pet.toggle_sitting)
            for label,symbol,name,d in [('打个盹','moon','nap',1),('歪头','heart','tilt',-1),
                    ('左右张望','eye','glance',1),('伸懒腰','play','stretch',1),
                    ('往左走','back','walk',-1),('往右走','right','walk',1)]:
                self.add(label,symbol,lambda n=name,side=d:pet.act(n,side))
        elif page=='prefs':
            for label,symbol,key in [('自主散步','right','stroll'),('视线跟随','eye','follow'),
                                     ('自主互动','heart','play'),('互动音效','sound','sound')]:
                if key=='sound' and pet.quiet:
                    label='音效·公约静音'
                self.add(label,symbol,lambda value,k=key:setattr(pet,k,value),state=getattr(pet,key))
            if host:
                self.add('显示等级','play',self.set_level_visible,state=self.show_level)
                self.add('主动陪伴','bell',host.set_care,state=host.care_enabled)
            self.add(pet.bounce_power_label,'play',pet.cycle_bounce_power,cycle=True)
            self.add('弹跳重力','right',pet.set_bounce_gravity,state=pet.bounce_gravity)
            self.add(character+'大小','size','size')
            self.add(('退出宿伴和' if host else '退出')+character,'exit',host.quit if host else pet.close)
        elif page=='size':
            for size in (50,75,100,125,150):
                self.add(f'{size}%','size',lambda n=size:pet.zoom(n),state=pet.percent==size)
        self.layout_fan()
        self.items[0].setFocus(Qt.OtherFocusReason)
        self.arrange(0)
        self.motion.start()

    def add_bounce_toggle(self):
        pet=self.pet
        if pet.can_bounce:
            self.add('退出弹跳' if pet.bounce_mode else '弹跳模式','play',pet.toggle_bounce)
            self.items[-1].setEnabled(not pet.quiet)

    def decorate(self,item):
        tone = item.property('tone')
        bg = {'sun':'#ffdf7c','rose':'#fff0eb','milk':'#fffdf4'}[tone]
        color = '#963f35' if tone=='rose' else '#174c40'
        hover = '#ffce52' if tone=='sun' else '#ffd8ca' if tone=='rose' else '#e4f6e9'
        if item.isCheckable():
            value = ('开' if item.isChecked() else '关') if self.page=='prefs' else ('✓' if item.isChecked() else '')
            item.setText(' '+item.accessibleName()+'    '+value)
        elif item.property('group'):
            item.setText(' '+item.accessibleName()+'    ›')
        item.setStyleSheet(f"""
            QPushButton {{background:{bg};color:{color};border:2px solid #ffffff;
              border-radius:{self.h//2}px;font:600 15px "Microsoft YaHei UI";}}
            QPushButton:checked {{background:#c5efdc;border-color:#ebfff5;}}
            QPushButton:hover {{background:{hover};border-color:#9ed8be;}}
            QPushButton:focus:!hover {{border-color:#78b49c;}}
            QPushButton:pressed {{background:#a9dfc7;}}
        """)

    def layout_fan(self):
        a, pet, count = self.area, self.pet.geometry(), len(self.items)
        self.h = min(48,(a.height()-24)//count-9)
        self.step = self.h+9
        self.w = min(176,a.width()-64)
        width,height = self.w+84,count*self.step+8
        x = pet.left()-width+23 if self.left else pet.right()-22
        y = pet.center().y()-height//2
        self.setGeometry(max(a.left(),min(x,a.right()+1-width)),
                         max(a.top(),min(y,a.bottom()+1-height)),width,height)
        for item in self.items:
            full = item.isCheckable() or item.property('cycle') or item.property('tone')!='milk'
            item.resize(self.w if full else 142 if not item.property('group') else 162,self.h)
            self.decorate(item)
            item.show()

    def arrange(self,t):
        for i,item in enumerate(self.items):
            offset = round(42*(2*i/(len(self.items)-1)-1)**2)
            x = 8+offset+self.w-item.width() if self.left else 76-offset
            item.move(x+round((1-t)*(10 if self.left else -10)),6+i*self.step)
        self.update()

    def paintEvent(self,event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            if self.page == 'main' and self.pet.companion:
                first = self.items[0].geometry()
                sign = 1 if self.left else -1
                edge = first.right() if self.left else first.left()
                p.setBrush(QColor('#ffdf7c'))
                for distance, drop, radius in [(9,12,6),(23,20,3)]:
                    p.drawEllipse(edge+sign*distance-radius,first.center().y()+drop-radius,
                                  2*radius,2*radius)
            for item in self.items:
                for delta in (1,3,5):
                    p.setBrush(QColor(27,54,39,22))
                    r=item.geometry().translated(0,2).adjusted(-delta,-delta,delta,delta)
                    p.drawRoundedRect(r,r.height()/2,r.height()/2)

    def mousePressEvent(self,event):
        self.reject()

    def keyPressEvent(self,event):
        key=event.key()
        if key in (Qt.Key_Backspace,Qt.Key_Left) and self.page!='main':
            self.show_page('prefs' if self.page=='size' else 'main')
        elif key in (Qt.Key_Up,Qt.Key_Down):
            self.focusNextPrevChild(key==Qt.Key_Down)
        elif key in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Right):
            item=self.focusWidget()
            if item in self.items and (key!=Qt.Key_Right or item.property('group')):
                item.click()
        else:
            super().keyPressEvent(event)

    def exec(self):
        super().exec()
        if self.result_action:
            self.result_action()
