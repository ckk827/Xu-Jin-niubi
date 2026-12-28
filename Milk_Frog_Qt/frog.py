"""Standalone Qt trial. Frog can also share the host's existing QApplication."""
import sys, os
import random
from time import monotonic
from math import hypot, exp, radians, sin, cos
from PySide6.QtCore import Qt, QPoint, QPointF, QTimer, QSettings, QUrl, QRectF
from PySide6.QtGui import QPainter, QCursor, QPainterPath, QFont, QColor, QPen, QLinearGradient
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtMultimedia import QSoundEffect, QMediaDevices
if __package__:
    from .family_art import FAMILY
    from .bubble_menu import BubbleMenu
    from .art import Artwork, ASSETS, HERE, curve, STEP_MS
else:
    from family_art import FAMILY
    from bubble_menu import BubbleMenu
    from art import Artwork, ASSETS, HERE, curve, STEP_MS

DURATION = dict(nod=1320,pat=1050,nuzzle=1650,tickle=1300,protest=1650,nap=5600,
                tilt=1650,glance=1900,stretch=2240,wave=1650,dance=23000,land=420,walk=2070)
SIGNATURES = {action: ms for _, action, _, ms in FAMILY.values()}
DURATION.update(SIGNATURES)
GRAVITY, AIR_DRAG, RESTITUTION = .0024, .00025, .80  # pixels and milliseconds
BOUNCE_POWERS = (('轻柔', .75), ('标准', 1.0), ('强劲', 1.45), ('超强', 1.95))


def clock():
    return int(monotonic()*1000)


class PetSpeechBubble(QWidget):
    text = '本小姐就是豆奶啦'

    def __init__(self, pet):
        super().__init__(pet, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        for attr in (Qt.WA_TranslucentBackground, Qt.WA_ShowWithoutActivating, Qt.WA_DeleteOnClose):
            self.setAttribute(attr)
        self.setAccessibleName(self.text)
        self.setFixedSize(192, 66)
        font = QFont('Microsoft YaHei UI')
        font.setPixelSize(16)
        font.setBold(True)
        self.setFont(font)
        self.shape = QPainterPath()
        self.shape.addRoundedRect(QRectF(10, 5, 172, 43), 19, 19)
        tail = QPainterPath()
        tail.moveTo(85, 46)
        tail.quadTo(91, 53, 94, 59)
        tail.quadTo(96, 62, 98, 59)
        tail.lineTo(107, 46)
        tail.closeSubpath()
        self.shape = self.shape.united(tail)
        self.fill = QLinearGradient(0, 5, 0, 58)
        self.fill.setColorAt(0, QColor('#FFF6D4'))
        self.fill.setColorAt(1, QColor('#FFEFA8'))
        self.border = QPen(QColor('#8AA87E'), 1.6)
        self.born = clock()
        self.advance(self.born)
        self.show()

    def advance(self, now):
        pet = self.parentWidget()
        self.age = now-self.born
        if self.age >= 2360:
            pet.close_speech()
            return
        area = pet.screen().availableGeometry()
        x = pet.x() + (pet.width()-self.width())//2
        y = pet.y() + pet.height()//12 - self.height()
        self.move(max(area.left(), min(x, area.right()+1-self.width())),
                  max(area.top(), min(y, area.bottom()+1-self.height())))
        if self.age < 320 or self.age >= 2100:
            self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setOpacity(curve((0,.15,115,1,2100,1,2360,0), self.age))
            scale = curve((0,.79,150,1.045,280,1), self.age)
            p.translate(96, 60)
            p.scale(scale, scale)
            p.translate(-96, -60)
            p.setPen(self.border)
            p.setBrush(self.fill)
            p.drawPath(self.shape)
            p.setPen(QColor('#27493E'))
            p.drawText(10, 5, 172, 43, Qt.AlignCenter, self.text)


class StretchToast(QWidget):
    def __init__(self, pet, point, area):
        super().__init__(pet, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        for attr in (Qt.WA_TranslucentBackground, Qt.WA_ShowWithoutActivating, Qt.WA_DeleteOnClose):
            self.setAttribute(attr)
        font = QFont('Microsoft YaHei UI')
        font.setPixelSize(25)
        font.setWeight(QFont.Black)
        self.path = QPainterPath()
        self.path.addText(0, 0, font, '拉伸 + 8')
        bounds = self.path.boundingRect()
        self.path.translate(-bounds.center())
        self.resize(round(bounds.width()*1.2)+16, 90)
        self.move(max(area.left(), min(point.x()-self.width()//2, area.right()+1-self.width())),
                  max(area.top(), min(point.y()-66, area.bottom()+1-self.height())))
        self.start = clock()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(16)
        self.show()

    def advance(self):
        if clock()-self.start >= 750:
            self.close()
        else:
            self.update()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)

    def paintEvent(self, event):
        t = min(1., (clock()-self.start)/750)
        fade = max(0., (t-.42)/.58)
        scale = 1 + .12*sin(min(1., t/.32)*3.14159)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setOpacity(1-fade*fade*(3-2*fade))
            p.translate(self.width()/2, 66-42*t*(2-t))
            p.scale(scale, scale)
            p.strokePath(self.path, QPen(QColor('#2E7D4F'), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.fillPath(self.path, QColor('#FFE875'))


class TouchSequence:
    def __init__(self):
        self.last_kind = None
        self.last_tap = self.count = 0

    @staticmethod
    def region(point, seat=0):
        if point.y() <= 330+58*seat:
            return "pat"
        if point.y() < 650 and abs(point.x()-379) < 193:
            return "tickle"

    def tap(self, kind, now):
        repeated = self.last_kind == kind and now-self.last_tap <= 1450
        self.count = self.count+1 if repeated else 1
        self.last_kind, self.last_tap = kind, now
        if self.count >= (2 if kind=="pat" else 3):
            self.count = 0
            return "nuzzle" if kind=="pat" else "protest"
        return kind


class Footsteps:
    def __init__(self):
        self.last = -1

    def update(self, elapsed, duration, pet, *, force=False):
        # The alternating feet meet the floor halfway through each stride.
        index = (elapsed - STEP_MS//2)//STEP_MS
        if index > self.last and elapsed < duration-70:
            self.last = index
            pet.play_effect("step"+str(index % 2), force=force)


class Frog(QWidget):
    _shared_clips = {}
    _shared_sources = {}
    _shared_stale = set()
    _shared_play_counts = {}
    _shared_last_at = {}
    _shared_order = []
    _shared_audio_device_id = b""
    _shared_outputs = None
    _MAX_CACHED_CLIPS = 4

    def __init__(self, trial=False, companion=None):
        super().__init__(None,Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.companion=companion
        self._growth=None
        self.setWindowTitle('奶蛙小家 · Qt 移植试用')
        self.setCursor(Qt.OpenHandCursor)
        self.art=Artwork()
        self.settings=None if trial else QSettings(os.getenv('SOULBAND_PET_CONFIG',str(HERE/'preferences.ini')),QSettings.IniFormat)
        self._sound=not trial and self.settings.value('audio',True,type=bool)
        self.bounce_power=1.0
        self.bounce_gravity=True
        if self.settings is not None:
            power=self.settings.value('bounce_power',1.0,type=float)
            if any(power==value for _,value in BOUNCE_POWERS):
                self.bounce_power=power
            self.bounce_gravity=self.settings.value('bounce_gravity',True,type=bool)
        self.speech = self.transition = None
        self.pending_effect = self.waiting_signature = None
        self._trial = trial
        if trial:
            self.clips = {}
            self.sources = {}
            self.stale_effects = set()
            self._effect_play_counts = {}
            self._effect_last_at = {}
            self._effect_order = []
            self._audio_device_id = b""
        else:
            # Share one lazy-loaded LRU audio pool across all desktop pets instead of
            # preloading all 26 QSoundEffect pipelines per pet (~53 MB each).
            self.clips = Frog._shared_clips
            self.sources = Frog._shared_sources
            self.stale_effects = Frog._shared_stale
            self._effect_play_counts = Frog._shared_play_counts
            self._effect_last_at = Frog._shared_last_at
            self._effect_order = Frog._shared_order
            if not self.sources:
                for file in (ASSETS/'sounds').glob('*.wav'):
                    self.sources[file.stem] = QUrl.fromLocalFile(str(file))
            if Frog._shared_outputs is None:
                Frog._shared_outputs = QMediaDevices(QApplication.instance())
                Frog._shared_outputs.audioOutputsChanged.connect(Frog._on_shared_audio_outputs_changed)
                default_out = QMediaDevices.defaultAudioOutput()
                if not default_out.isNull():
                    Frog._shared_audio_device_id = bytes(default_out.id())
            self._audio_device_id = Frog._shared_audio_device_id
        self.audio_shown = False
        self.follow=self.play=True
        self._quiet=False
        self.bounce_mode=False
        self._hits={}
        self.quiet_bounce_stop=False
        self.stroll=self.menu_open=self.sitting=False
        self.resume_play_menu=False
        self.seat=self.seat_progress=0.
        self.pose=self.previous=None
        self.look=(0.,0.)
        self.down=self.glide=self.hover=None
        self.velocity=QPointF()
        self.direction=1
        self.touch = TouchSequence()
        self.steps = Footsteps()
        self.action='idle'
        self.start=self.last=clock()
        self.next_idle=self.start+10000
        self.nap_at=self.start+55000
        size=self.settings.value('size',100,type=int) if self.settings else 100
        self.zoom(size if size in (50,75,100,125,150) else 100)
        area=self.screen().availableGeometry()
        # Leave the lower-right handbook button accessible in Soulband.
        margin = 152 if companion else 28
        self.move(self.bounded(area.bottomRight()-QPoint(self.width()+margin,self.height()+10)))
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(16)

    @property
    def quiet(self):
        return self._quiet

    @quiet.setter
    def quiet(self, value):
        self._quiet=value
        if value:
            self.close_speech()
            self.stop_signature()
            if self.action=='bounce':
                self.quiet_bounce_stop=True
            self.exit_bounce()

    @property
    def sound(self):
        return self._sound

    @sound.setter
    def sound(self, value):
        self._sound=value
        if not value:
            self.stop_signature(cancel_start=False)

    @property
    def character(self):
        return self.art.character

    def set_character(self, key):
        old = self.character
        snapshot = self.grab() if self.isVisible() and key != old else None
        self.art.set_character(key)
        if old != self.character:
            self.exit_bounce()
            if self.action in SIGNATURES or self.action == 'bounce':
                self.act('idle')
            self.pose = self.previous = None
            if snapshot is not None:
                self.transition = snapshot, clock()
                self.set_cadence(16)
            self.update()

    @property
    def growth(self):
        return self._growth

    @growth.setter
    def growth(self, value):
        self._growth = value
        if value and 'active_character' in value:
            active = value['active_character']
            self.set_character(active.get('key') if isinstance(active, dict) else active)
        if self.bounce_mode and not self.can_bounce:
            self.exit_bounce()

    @property
    def profile(self):
        return FAMILY[self.character]

    @property
    def active_growth(self):
        growth = self.growth or {}
        if 'characters' not in growth:
            return growth if growth.get('key', self.character) == self.character else {}
        return next((c for c in growth['characters'] if c.get('key') == self.character), {})

    @property
    def frog_growth(self):
        growth=self.growth or {}
        return next((c for c in growth.get('characters', []) if c['key']=='milk_frog'), growth)

    @property
    def can_bounce(self):
        growth=self.active_growth
        return bool(growth.get('max_level') and growth.get('level',0)>=growth['max_level'])

    @property
    def bounce_power_index(self):
        return next(i for i,(_,value) in enumerate(BOUNCE_POWERS) if value==self.bounce_power)

    @property
    def bounce_power_label(self):
        return '弹跳力度：'+BOUNCE_POWERS[self.bounce_power_index][0]

    def cycle_bounce_power(self):
        self.bounce_power=BOUNCE_POWERS[(self.bounce_power_index+1)%len(BOUNCE_POWERS)][1]
        if self.settings is not None:
            self.settings.setValue('bounce_power',self.bounce_power)
        return self.bounce_power_label

    def set_bounce_gravity(self,enabled):
        self.bounce_gravity=enabled
        if self.settings is not None:
            self.settings.setValue('bounce_gravity',enabled)

    def toggle_bounce(self):
        if self.bounce_mode:
            self.exit_bounce()
        elif self.can_bounce and not self.quiet and self.isVisible():
            self.glide=self.down=None
            self.act('idle')
            self.bounce_mode=True

    def exit_bounce(self):
        if self.bounce_mode:
            self.velocity=QPointF()
        if self.action=='bounce' or (self.bounce_mode and self.action=='carry'):
            self.down=self.glide=None
            self.setCursor(Qt.OpenHandCursor)
            self.act('idle')
        self.bounce_mode=False
        self._hits.clear()
        for toast in self.findChildren(StretchToast):
            toast.close()

    def impact_at(self, edge, now, area):
        self.impact=now
        self.impact_side=edge in ('left','right')
        if now-self._hits.get(edge, -120)>=120:
            self._hits[edge]=now
            self.play_effect('pat')
            point=self.geometry().center()
            if self.impact_side:
                point.setX(self.x() if edge=='left' else self.geometry().right())
            else:
                point.setY(self.y() if edge=='top' else self.geometry().bottom())
            StretchToast(self, point, area)

    def bounce_step(self, now, dt):
        area=self.screen().availableGeometry()
        if (self.quiet or not self.can_bounce or self.width()>=area.width()
                or self.height()>=area.height()):
            self.exit_bounce()
            return
        dt=max(0,min(40,dt))
        left,top=area.left(),area.top()
        right=area.right()+1-self.width()
        bottom=area.bottom()+1-self.height()
        drag=exp(-AIR_DRAG*dt)
        vx=self.velocity.x()*drag
        vy=(self.velocity.y()+(GRAVITY*dt if self.bounce_gravity else 0.))*drag
        x=self._phys_pos.x()+vx*dt
        y=self._phys_pos.y()+vy*dt
        hits=[]
        if (x<=left and vx<0) or (x>=right and vx>0):
            if not self.bounce_gravity or abs(vx)>.03:
                hits.append('left' if vx<0 else 'right')
            vx=-vx*RESTITUTION
        if y<=top and vy<0:
            vy=-vy*RESTITUTION
            hits.append('top')
        elif y>=bottom and not self.bounce_gravity and vy>0:
            vy=-vy*RESTITUTION
            hits.append('bottom')
        elif y>=bottom and self.bounce_gravity and vy>=0:
            if vy>.22:
                vy=-vy*RESTITUTION
                vx*=.90
                hits.append('bottom')
            else:
                vy=0.
                vx*=exp(-.005*dt)
        self.velocity=QPointF(vx,vy)
        self._phys_pos=QPointF(max(left,min(x,right)),max(top,min(y,bottom)))
        self.move(self._phys_pos.toPoint())
        for edge in hits:
            self.impact_at(edge,now,area)
        if not self.bounce_gravity:
            if hypot(vx,vy)<.08:
                self.act('idle')
        elif self._phys_pos.y()==bottom and vy==0 and abs(vx)<.025:
            self.act('land')

    def bounded(self,pos,screen=None):
        screen=screen or QApplication.screenAt(pos+self.rect().center()) or self.screen()
        a=screen.availableGeometry()
        return QPoint(max(a.left(),min(pos.x(),a.right()+1-self.width())),
                      max(a.top(),min(pos.y(),a.bottom()+1-self.height())))

    def zoom(self,size):
        old_pos=self.pos()
        screen=self.screen() if self.action=='bounce' else None
        feet=self.pos()+QPoint(self.width()//2,round(self.height()*715/760))
        self.percent=size
        self.resize(round(2.32*size),round(3.04*size))
        pos=feet-QPoint(self.width()//2,round(self.height()*715/760))
        self.move(self.bounded(pos,screen))
        if self.action=='bounce':
            self._phys_pos=QPointF(self.pos())
        if self.action=='walk':
            self.walk_start+=self.pos()-old_pos
        if self.settings:
            self.settings.setValue('size',size)

    def stop_dance(self):
        music=self.clips.get("dance")
        if music is not None:
            music.stop()

    def close_speech(self):
        bubble, self.speech = self.speech, None
        if bubble is not None:
            bubble.close()

    def stop_signature(self, cancel_start=True):
        self.pending_effect = None
        if cancel_start:
            self.waiting_signature = None
        for clip in self.clips.values():
            if clip.isPlaying():
                clip.stop()

    def start_signature(self):
        self.waiting_signature = None
        if self.isVisible() and not self.quiet:
            self.play_effect(self.action)
            if self.action == 'boss_spin' and self.character == 'soy_milk':
                self.speech = PetSpeechBubble(self)

    def set_cadence(self, interval):
        desired_type = Qt.CoarseTimer if interval >= 40 else Qt.PreciseTimer
        if self.timer.timerType() != desired_type:
            self.timer.setTimerType(desired_type)
        if self.timer.interval() != interval:
            self.timer.setInterval(interval)

    def showEvent(self,event):
        self.resume_audio()
        if not self.timer.isActive():
            self.timer.start(50 if self.action=="idle" else 25)
        super().showEvent(event)

    def hideEvent(self,event):
        self.timer.stop()
        self.close_speech()
        self.stop_signature()
        self.transition = self.previous = self.pose = None
        self.touch = TouchSequence()
        self.exit_bounce()
        self.down=self.glide=None
        self.setCursor(Qt.OpenHandCursor)
        if self.action in SIGNATURES or self.action=='carry':
            self.action="idle"
        super().hideEvent(event)

    def act(self,name,side=1,*,launch=None):
        if name=='bounce':
            if self.quiet or not self.can_bounce or not self.isVisible():
                return
            area=self.screen().availableGeometry()
            if self.width()>=area.width() or self.height()>=area.height():
                return
            self.glide=self.down=None
            self.bounce_mode=True
            self.velocity=QPointF(1.35*side,-1.15) if launch is None else launch
            self.impact,self.impact_side=clock()-235,False
            self.resume_play_menu=False
        elif self.action=='bounce':
            self.velocity=QPointF()
            self.nap_at=clock()+55000
            self.hover=None
        elif name=='nap' and self.quiet and self.quiet_bounce_stop:
            # Companion requests a nap synchronously when it enables quiet mode.
            return
        self.close_speech()
        self.stop_signature()
        self.previous=self.pose
        self.set_cadence(16)
        self.action,self.start,self.direction=name,clock(),side
        if name=='bounce':
            self.move(self.bounded(self.pos(),self.screen()))
            self._phys_pos=QPointF(self.pos())
            self.last=self.start
        self.next_idle=self.start+random.randint(10500,15000)
        if name=='nap':
            self.nap_at=self.start+55000
        if name=='land':
            self.restore_seat=self.sitting
        if name=='carry':
            self.start+=round(self.seat_progress*240)
        if name in SIGNATURES:
            self.start+=round(self.seat_progress*440)
        if name=='walk':
            self.steps.last = -1
            self.sitting=False
            self.walk_start=self.pos()
            self.start+=round(self.seat_progress*440)
        if self.start > clock():
            # While standing up, seat_progress already interpolates the pose.
            self.previous = None
        if name in SIGNATURES:
            if self.start > clock():
                self.waiting_signature = name
            else:
                self.start_signature()
        else:
            self.play_effect(name)
        self.update()

    @classmethod
    def _on_shared_audio_outputs_changed(cls):
        cls._shared_stale.update(cls._shared_clips.keys())
        default_out = QMediaDevices.defaultAudioOutput()
        if not default_out.isNull():
            cls._shared_audio_device_id = bytes(default_out.id())

    def resume_audio(self):
        # Mark currently loaded clips stale lazily; they reload on next playback without RAM spikes.
        if self.audio_shown and self.clips:
            self.stale_effects.update(self.clips.keys())
        self.audio_shown = True
        self.refresh_audio()

    def _on_audio_outputs_changed(self):
        self.stale_effects.update(self.clips.keys())
        self.refresh_audio()

    def _evict_unused_clips(self, keep=None):
        while len(self.clips) >= self._MAX_CACHED_CLIPS:
            victim = next(
                (k for k in self._effect_order if k != keep and k in self.clips and not self.clips[k].isPlaying()),
                None,
            )
            if victim is None:
                break
            old = self.clips.pop(victim, None)
            self.stale_effects.discard(victim)
            if victim in self._effect_order:
                self._effect_order.remove(victim)
            if old is not None:
                try:
                    old.stop()
                    old.deleteLater()
                except RuntimeError:
                    pass

    def load_effect(self, name):
        self.stale_effects.discard(name)
        old = self.clips.pop(name, None)
        if old is not None:
            try:
                old.stop()
                old.deleteLater()
            except RuntimeError:
                pass
        if name in self._effect_order:
            self._effect_order.remove(name)
        self._evict_unused_clips(keep=name)
        parent = self if self._trial else QApplication.instance()
        clip = QSoundEffect(parent)
        output = QMediaDevices.defaultAudioOutput()
        if not output.isNull():
            clip.setAudioDevice(output)
            out_id = bytes(output.id())
            self._audio_device_id = out_id
            if not self._trial:
                Frog._shared_audio_device_id = out_id
        clip.setVolume(.85 if name == "splash_wave" else .24 if name.startswith("step") else .45)
        clip.statusChanged.connect(self.effect_ready)
        clip.setSource(self.sources[name])
        self.clips[name] = clip
        self._effect_order.append(name)
        self._effect_play_counts[name] = 0
        self._effect_last_at[name] = clock()
        return clip

    def refresh_audio(self):
        if not self.clips:
            return
        output = QMediaDevices.defaultAudioOutput()
        if output.isNull():
            return
        out_id = bytes(output.id())
        cur_id = self._audio_device_id if self._trial else Frog._shared_audio_device_id
        device_changed = bool(cur_id and out_id != cur_id)
        self._audio_device_id = out_id
        if not self._trial:
            Frog._shared_audio_device_id = out_id
        for name, clip in list(self.clips.items()):
            device = clip.audioDevice()
            if (device_changed
                    or clip.status() in (QSoundEffect.Status.Error, QSoundEffect.Status.Null)
                    or (not device.isNull() and bytes(device.id()) != out_id)):
                self.stale_effects.add(name)

    def effect_ready(self):
        name = self.pending_effect
        clip = self.sender()
        if name and clip is self.clips.get(name) and clip.status() == QSoundEffect.Status.Ready:
            self.pending_effect = None
            if self.sound and not self.quiet and (self.isVisible() or getattr(self, "_force_pending_effect", False)):
                self._force_pending_effect = False
                if clip.isPlaying():
                    clip.stop()
                clip.play()
                self._effect_play_counts[name] = self._effect_play_counts.get(name, 0) + 1
                self._effect_last_at[name] = clock()

    def play_effect(self, name, *, force=False):
        if not ((self.isVisible() or force) and self.sound and not self.quiet):
            return
        clip = self.clips.get(name)
        if clip is None and name not in self.sources:
            return
        now_ms = clock()
        output = QMediaDevices.defaultAudioOutput()
        cur_id = self._audio_device_id if self._trial else Frog._shared_audio_device_id
        out_id = bytes(output.id()) if not output.isNull() else cur_id
        device_changed = bool(out_id and cur_id and out_id != cur_id)
        if device_changed:
            self._audio_device_id = out_id
            if not self._trial:
                Frog._shared_audio_device_id = out_id
            self.stale_effects.update(self.clips.keys())
        plays = self._effect_play_counts.get(name, 0)
        idle_ms = now_ms - self._effect_last_at.get(name, now_ms)
        need_reload = (
            clip is None
            or name in self.stale_effects
            or (name in self.sources and clip.status() in (QSoundEffect.Status.Error, QSoundEffect.Status.Null))
            or (name in self.sources and not clip.isPlaying() and (plays >= 16 or idle_ms >= 90000))
        )
        if need_reload:
            clip = self.load_effect(name)
        elif name in self._effect_order:
            self._effect_order.remove(name)
            self._effect_order.append(name)
        if name in self.sources and clip.status() == QSoundEffect.Status.Loading:
            self.pending_effect = name
            self._force_pending_effect = bool(force)
            return
        if clip.status() != QSoundEffect.Status.Ready:
            return
        if clip.isPlaying():
            clip.stop()
        clip.play()
        self._effect_play_counts[name] = self._effect_play_counts.get(name, 0) + 1
        self._effect_last_at[name] = now_ms

    def tick(self):
        self.quiet_bounce_stop=False
        now=clock()
        if self.speech is not None:
            self.speech.advance(now)
        if self.waiting_signature and now >= self.start:
            self.start_signature()
        settled = self.action == "idle" and self.transition is None and now-self.start >= 160
        self.set_cadence(55 if settled else 16)
        dt=min(80,now-self.last)
        self.last=now
        # Unfold a seated frog in the air, then return to the user's chosen posture.
        airborne=self.action in ('carry','bounce') or (self.action=='land' and self.restore_seat and now-self.start<125)
        sit=self.action not in SIGNATURES and (self.sitting or (self.quiet and self.action in ('idle','nap'))) and not airborne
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
        if self.action=='bounce':
            self.bounce_step(now,dt)
            if self.action!='bounce':
                elapsed=0
        if self.action=='walk':
            if self.seat_progress>0:
                self.start=now
            if self.isVisible():
                self.steps.update(now-self.start, DURATION['walk'], self)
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
        if elapsed>=DURATION.get(self.action,float('inf')):
            self.stop_signature()
            self.close_speech()
            self.previous = self.pose
            self.action, self.start = 'idle', now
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
                if self.stroll and not self.sitting and not self.bounce_mode:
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
            if self.transition:
                snapshot, began = self.transition
                mix = curve((0,0,150,1),now-began)
                if mix < 1:
                    p.setOpacity(1-mix)
                    p.drawPixmap(self.rect(),snapshot)
                    p.setOpacity(mix)
                else:
                    self.transition = None
            p.scale(self.width()/580,self.height()/760)
            if self.action=='bounce':
                squash=curve((0,.18,95,-.08,235,0),now-self.impact)
                if self.character == 'milk_capy':
                    squash *= .5
                sx,sy=1-squash,1+squash*.45
                p.translate(290,380)
                if self.impact_side:
                    p.scale(sx,sy)
                else:
                    p.scale(sy,sx)
                p.translate(-290,-380)
            self.pose=self.art.render(p,self.action,max(0,now-self.start),now,self.seat,
                                      self.look,self.direction,
                                      curve((0,1,85,0,125,0,240,1),now%4400),self.previous)

    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            self.popup(e.globalPosition().toPoint())
            return
        if e.button()!=Qt.LeftButton:
            return
        if self.action=='bounce':
            self.act('idle')
        self.glide=None
        if self.action in ('walk','nap','carry'):
            self.act('idle')
        self.nap_at=clock()+55000
        pos=e.globalPosition().toPoint()
        self.down=(pos,self.pos(),clock(),self.local(e.position()))
        self.sample=(pos,self.down[2])
        self.samples=[(e.globalPosition(),self.down[2])]
        self.velocity=QPointF()
        self.setCursor(Qt.ClosedHandCursor)

    mouseDoubleClickEvent=mousePressEvent

    def sample_drag(self, pos, now):
        previous=self.samples[-1][0]
        self.samples=[sample for sample in self.samples if now-sample[1]<=90]
        if not self.samples:
            # A long stationary hold can be followed by just one coalesced move.
            self.samples.append((previous,now-90))
        self.samples.append((pos,now))
        old,stamp=self.samples[0]
        self.velocity=(pos-old)/max(8,now-stamp)

    def mouseMoveEvent(self,e):
        if not self.down:
            return
        pos=e.globalPosition().toPoint()
        delta=pos-self.down[0]
        if delta.manhattanLength()>5 and self.action!='carry':
            self.act('carry')
        if self.action=='carry':
            self.move(self.bounded(self.down[1]+delta))
            now=clock()
            if self.bounce_mode:
                self.sample_drag(e.globalPosition(),now)
            else:
                old,stamp=self.sample
                self.velocity=self.velocity*.5+QPointF(pos-old)*(.5/max(8,now-stamp))
                self.sample=pos,now

    def mouseReleaseEvent(self,e):
        if not self.down or e.button()!=Qt.LeftButton:
            return
        now=clock()
        point=self.down[3]
        self.down=None
        self.setCursor(Qt.OpenHandCursor)
        if self.action=='carry':
            if self.bounce_mode:
                self.sample_drag(e.globalPosition(),now)
            speed=hypot(self.velocity.x(),self.velocity.y())
            if self.bounce_mode:
                power=self.bounce_power
                limit=min(5.,3.2*max(1.,power))
                launch=self.velocity*min(1.3*power,limit/speed) if speed>.15 else QPointF()
                self.act('bounce',-1 if launch.x()<0 else 1,launch=launch)
                if self.action=='carry':
                    self.act('land')
            elif now-self.sample[1]<90 and speed>.35:
                self.glide=(now,self.pos(),self.velocity*min(160,200/speed))
            else:
                self.act('land')
            return
        kind = self.touch.region(point, self.seat)
        if kind:
            self.act(self.touch.tap(kind, now), 1 if point.x()>379 else -1)
            self.record_play()

    def record_play(self):
        if self.companion:
            self.companion.record_interaction("play")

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
            if menu.page=="play" and menu.result_action and menu.result_action!=self.toggle_bounce:
                self.record_play()
        finally:
            self.menu_open=False
            menu.deleteLater()
            if self.settings:
                self.settings.setValue('audio',self.sound)

    def closeEvent(self,e):
        if self.companion and not self.companion.stopping:
            e.ignore()
            self.companion.hide_pet(self)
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
