"""Standalone Qt trial. Frog can also share the host's existing QApplication."""
import sys, os
import random
from time import monotonic
from math import hypot, exp, radians, sin, cos
from PySide6.QtCore import Qt, QPoint, QPointF, QTimer, QSettings, QUrl
from PySide6.QtGui import QPainter, QCursor
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtMultimedia import QSoundEffect
if __package__:
    from .bubble_menu import BubbleMenu
    from .art import Artwork, ASSETS, HERE, curve
else:
    from bubble_menu import BubbleMenu
    from art import Artwork, ASSETS, HERE, curve

DURATION = dict(nod=1320,pat=1050,nuzzle=1650,tickle=1300,protest=1650,nap=5600,
                tilt=1650,glance=1900,stretch=2240,wave=1650,dance=23000,land=420,walk=2070)


def clock():
    return int(monotonic()*1000)


class Frog(QWidget):
    def __init__(self, trial=False, companion=None):
        super().__init__(None,Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.companion=companion
        self.setWindowTitle('奶蛙小家 · Qt 移植试用')
        self.setCursor(Qt.OpenHandCursor)
        self.art=Artwork()
        self.settings=None if trial else QSettings(os.getenv('SOULBAND_PET_CONFIG',str(HERE/'preferences.ini')),QSettings.IniFormat)
        self.sound=not trial and self.settings.value('audio',True,type=bool)
        self.clips={}
        if not trial:
            for file in (ASSETS/'sounds').glob('*.wav'):
                clip=QSoundEffect(self)
                clip.setSource(QUrl.fromLocalFile(str(file)))
                clip.setVolume(.45)
                self.clips[file.stem]=clip
        self.follow=self.play=True
        self.quiet=False
        self.stroll=self.menu_open=self.sitting=False
        self.resume_play_menu=False
        self.seat=self.seat_progress=0.
        self.pose=self.previous=None
        self.look=(0.,0.)
        self.down=self.glide=self.hover=None
        self.velocity=QPointF()
        self.direction=1
        self.last_kind=''
        self.last_tap=self.taps=0
        self.action='idle'
        self.start=self.last=clock()
        self.next_idle=self.start+10000
        self.nap_at=self.start+55000
        size=self.settings.value('size',100,type=int) if self.settings else 100
        self.zoom(size if size in (50,75,100,125,150) else 100)
        area=self.screen().availableGeometry()
        self.move(area.bottomRight()-QPoint(self.width()+28,self.height()+10))
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(16)

    def bounded(self,pos):
        screen=QApplication.screenAt(pos+self.rect().center()) or self.screen()
        a=screen.availableGeometry()
        return QPoint(max(a.left(),min(pos.x(),a.right()+1-self.width())),
                      max(a.top(),min(pos.y(),a.bottom()+1-self.height())))

    def zoom(self,size):
        old_pos=self.pos()
        feet=self.pos()+QPoint(self.width()//2,round(self.height()*715/760))
        self.percent=size
        self.resize(round(2.32*size),round(3.04*size))
        self.move(self.bounded(feet-QPoint(self.width()//2,round(self.height()*715/760))))
        if self.action=='walk':
            self.walk_start+=self.pos()-old_pos
        if self.settings:
            self.settings.setValue('size',size)

    def stop_dance(self):
        music=self.clips.get("dance")
        if music is not None:
            music.stop()

    def hideEvent(self,event):
        if self.action=="dance":
            self.stop_dance()
            self.action="idle"
        super().hideEvent(event)

    def act(self,name,side=1):
        if self.action=="dance":
            self.stop_dance()
        self.previous=self.pose
        self.timer.setInterval(16)
        self.action,self.start,self.direction=name,clock(),side
        self.next_idle=self.start+random.randint(10500,15000)
        if name=='nap':
            self.nap_at=self.start+55000
        if name=='land':
            self.restore_seat=self.sitting
        if name=='carry':
            self.start+=round(self.seat_progress*240)
        if name=='dance':
            self.start+=round(self.seat_progress*440)
        if name=='walk':
            self.sitting=False
            self.walk_start=self.pos()
            self.start+=round(self.seat_progress*440)
        if name=="dance" and self.start>clock():
            start=self.start
            QTimer.singleShot(start-clock(), lambda: self.play_effect(name)
                              if self.action==name and self.start==start and self.isVisible() else None)
        else:
            self.play_effect(name)
        self.update()

    def play_effect(self,name):
        clip=self.clips.get(name)
        if self.sound and not self.quiet and clip is not None:
            if clip.isPlaying():
                clip.stop()
            clip.play()

    def tick(self):
        interval = 40 if self.action=="idle" else 16
        if self.timer.interval()!=interval:
            self.timer.setInterval(interval)
        now=clock()
        dt=min(80,now-self.last)
        self.last=now
        # Unfold a seated frog in the air, then return to the user's chosen posture.
        airborne=self.action=='carry' or (self.action=='land' and self.restore_seat and now-self.start<125)
        sit=self.action!='dance' and (self.sitting or (self.quiet and self.action in ('idle','nap'))) and not airborne
        self.seat_progress=max(0,min(1,self.seat_progress+(1 if sit else -1)*dt/(240 if airborne else 440)))
        self.seat=curve([0,0,1,1],self.seat_progress)
        angle=radians(self.pose[3]) if self.pose else 0
        height=144-16*self.seat
        center=QPoint(round(self.width()*(.5+height*sin(angle)/580)),
                      round(self.height()*(345+32*self.seat-height*cos(angle))/760))
        chat=getattr(self.companion, "chat", None)
        chatting=chat is not None and chat.isVisible() and not chat.isMinimized()
        listening=chatting and chat.queue is not None and not self.quiet and not self.down and self.action=='idle'
        focus=chat.frameGeometry().center() if listening else QCursor.pos()
        offset=focus-self.mapToGlobal(center)
        distance=max(100,hypot(offset.x(),offset.y()))
        target=(7*offset.x()/distance,6*offset.y()/distance) if self.follow else (0,0)
        self.look=tuple(b+(a-b)*exp(-dt/55) for a,b in zip(self.look,target))
        if self.down and self.action!='carry' and now-self.down[2]>=350:
            self.act('carry')
        if self.glide:
            start,pos,offset=self.glide
            u=min(1,(now-start)/420)
            self.move(self.bounded(pos+(offset*(2*u-u*u)).toPoint()))
            if u>=1:
                self.glide=None
                self.act('land')
        elapsed=now-self.start
        if self.action=='walk':
            if self.seat_progress>0:
                self.start=now
            u=max(0,min(1,(now-self.start)/DURATION['walk']))
            # Constant stride with short acceleration and deceleration ramps.
            ramp=.08
            if u<ramp:
                u=u*u/(2*ramp*(1-ramp))
            elif u>1-ramp:
                u=1-(1-u)**2/(2*ramp*(1-ramp))
            else:
                u=(u-ramp/2)/(1-ramp)
            self.move(self.bounded(self.walk_start+QPoint(round(self.direction*240*u),0)))
        if self.action=="dance" and (self.quiet or not self.sound or elapsed>=DURATION["dance"]):
            self.stop_dance()
        if elapsed>=DURATION.get(self.action,float('inf')):
            self.previous=None
            self.action='idle'
        if self.action=='idle' and not self.down:
            if self.quiet:
                if now>=self.nap_at:
                    self.act('nap')
                self.update()
                return
            point=self.local(self.mapFromGlobal(QCursor.pos()))
            if self.follow and 235<point.x()<523 and 105+60*self.seat<point.y()<310+60*self.seat:
                if self.hover is None:
                    self.hover=now
                elif now-self.hover>1100:
                    self.hover=float('inf')
                    self.act('tilt',1 if point.x()>379 else -1)
            else:
                self.hover=None
            if chatting:
                self.nap_at=now+55000
                self.next_idle=now+12000
            elif now>=self.nap_at:
                self.act('nap')
            elif now>=self.next_idle:
                if self.stroll and not self.sitting:
                    self.act('walk',random.choice([-1,1]))
                elif self.play:
                    self.act(random.choice(['glance','stretch','tilt']),random.choice([-1,1]))
        self.update()

    def local(self,point):
        return QPointF(89+point.x()*580/self.width(),point.y()*760/self.height())

    def paintEvent(self,event):
        now=clock()
        with QPainter(self) as p:
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.fillRect(self.rect(),Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.scale(self.width()/580,self.height()/760)
            self.pose=self.art.render(p,self.action,max(0,now-self.start),now,self.seat,
                                      self.look,self.direction,
                                      curve([0,1,85,0,125,0,240,1],now%4400),self.previous)

    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            self.popup(e.globalPosition().toPoint())
            return
        if e.button()!=Qt.LeftButton:
            return
        self.glide=None
        if self.action in ('walk','nap','carry'):
            self.act('idle')
        self.nap_at=clock()+55000
        pos=e.globalPosition().toPoint()
        self.down=(pos,self.pos(),clock(),self.local(e.position()))
        self.sample=(pos,clock())
        self.velocity=QPointF()
        self.setCursor(Qt.ClosedHandCursor)

    mouseDoubleClickEvent=mousePressEvent

    def mouseMoveEvent(self,e):
        if not self.down:
            return
        pos=e.globalPosition().toPoint()
        delta=pos-self.down[0]
        if delta.manhattanLength()>5 and self.action!='carry':
            self.act('carry')
        if self.action=='carry':
            self.move(self.bounded(self.down[1]+delta))
            old,stamp=self.sample
            now=clock()
            self.velocity=self.velocity*.5+QPointF(pos-old)*(0.5/max(8,now-stamp))
            self.sample=pos,now

    def mouseReleaseEvent(self,e):
        if not self.down or e.button()!=Qt.LeftButton:
            return
        now=clock()
        point=self.down[3]
        self.down=None
        self.setCursor(Qt.OpenHandCursor)
        if self.action=='carry':
            speed=hypot(self.velocity.x(),self.velocity.y())
            if now-self.sample[1]<90 and speed>.35:
                self.glide=(now,self.pos(),self.velocity*min(160,200/speed))
            else:
                self.act('land')
            return
        if point.y()<=330+58*self.seat:
            kind='pat'
        elif point.y()<650 and abs(point.x()-379)<193:
            kind='tickle'
        else:
            return
        self.taps=self.taps+1 if kind==self.last_kind and now-self.last_tap<=1450 else 1
        self.last_kind,self.last_tap=kind,now
        if self.taps>=(2 if kind=='pat' else 3):
            kind='nuzzle' if kind=='pat' else 'protest'
            self.taps=0
        self.act(kind,1 if point.x()>379 else -1)

    def toggle_sitting(self):
        self.act('idle')
        self.sitting=not self.sitting

    def popup(self,pos):
        self.down=None
        self.setCursor(Qt.OpenHandCursor)
        if self.action=='carry' and not self.glide:
            self.act('land')
        self.menu_open=True
        menu=BubbleMenu(self,pos)
        try:
            menu.exec()
        finally:
            self.menu_open=False
            menu.deleteLater()
            if self.settings:
                self.settings.setValue('audio',self.sound)

    def closeEvent(self,e):
        if self.companion and not self.companion.stopping:
            e.ignore()
            self.companion.hide_pet()
            return
        self.timer.stop()
        super().closeEvent(e)

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.close()


if __name__=='__main__':
    app=QApplication(sys.argv)
    frog=Frog()
    frog.show()
    frog.destroyed.connect(app.quit)
    frog.setAttribute(Qt.WA_DeleteOnClose)
    sys.exit(app.exec())
