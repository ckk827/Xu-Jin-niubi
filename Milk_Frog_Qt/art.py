"""Qt renderer. Artwork coordinates and motion curves from Milk_Frog_Family/frog.ps1."""
import json, re
from pathlib import Path
from math import sin, pi, cos, radians
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QColor, QImage, QPainter, QPainterPath, QPen,
                           QRadialGradient, QLinearGradient, QFont)

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / 'Milk_Frog_Family'
DATA = json.loads((HERE/'motion.json').read_text())
TRACKS = DATA['tracks']
STEP_MS = 345


def curve(keys, t):
    for i in range(2, len(keys), 2):
        if t <= keys[i]:
            u = max(0, (t-keys[i-2])/(keys[i]-keys[i-2]))
            return keys[i-1]+(keys[i+1]-keys[i-1])*u*u*(3-2*u)
    return keys[-1]


def path(code):
    tokens = iter(re.findall(r'[MLCQZ]|-?\d+(?:\.\d+)?', code))
    shape = QPainterPath()
    for op in tokens:
        if op not in 'MLCQZ':
            shape.lineTo(float(op),float(next(tokens)))
            continue
        count, draw = {'M':(2,shape.moveTo),'L':(2,shape.lineTo),'C':(6,shape.cubicTo),
                       'Q':(4,shape.quadTo),'Z':(0,shape.closeSubpath)}[op]
        draw(*(float(next(tokens)) for _ in range(count)))
    return shape


class Artwork:
    character = 'milk_frog'
    _shared_base = None
    _shared_chars = {}

    def set_character(self, key):
        if __package__:
            from .family_art import FAMILY, render_family
        else:
            from family_art import FAMILY, render_family
        self.character = key if key in FAMILY else 'milk_frog'
        if self.character == 'milk_dog' and not hasattr(self, '_dog'):
            if 'milk_dog' not in Artwork._shared_chars:
                if __package__:
                    from .dog_art import MilkDogArtwork
                else:
                    from dog_art import MilkDogArtwork
                Artwork._shared_chars['milk_dog'] = MilkDogArtwork()
            self._dog = Artwork._shared_chars['milk_dog']
        if self.character == 'milk_egg' and not hasattr(self, '_egg'):
            if 'milk_egg' not in Artwork._shared_chars:
                if __package__:
                    from .egg_art import MilkEggArtwork
                else:
                    from egg_art import MilkEggArtwork
                Artwork._shared_chars['milk_egg'] = MilkEggArtwork()
            self._egg = Artwork._shared_chars['milk_egg']
        if self.character == 'milk_mouse' and not hasattr(self, '_mouse'):
            if 'milk_mouse' not in Artwork._shared_chars:
                if __package__:
                    from .mouse_art import MilkMouseArtwork
                else:
                    from mouse_art import MilkMouseArtwork
                Artwork._shared_chars['milk_mouse'] = MilkMouseArtwork()
            self._mouse = Artwork._shared_chars['milk_mouse']
        if self.character == 'milk_capy' and not hasattr(self, '_capy'):
            if 'milk_capy' not in Artwork._shared_chars:
                if __package__:
                    from .capy_art import MilkCapyArtwork
                else:
                    from capy_art import MilkCapyArtwork
                Artwork._shared_chars['milk_capy'] = MilkCapyArtwork()
            self._capy = Artwork._shared_chars['milk_capy']
        if self.character == 'soy_milk' and not hasattr(self, '_soy'):
            if 'soy_milk' not in Artwork._shared_chars:
                if __package__:
                    from .soy_art import SoyMilkArtwork
                else:
                    from soy_art import SoyMilkArtwork
                Artwork._shared_chars['soy_milk'] = SoyMilkArtwork()
            self._soy = Artwork._shared_chars['soy_milk']
        self._family = render_family

    @classmethod
    def _build_shared_base(cls):
        front, seat, foot, side = map(path, DATA['paths'])
        sheet = QImage(str(ASSETS/'milk-frog-turnaround-v2.png'))
        sitting = QImage(str(ASSETS/'milk-frog-sitting-v1.2.png'))
        if sheet.isNull() or sitting.isNull():
            raise FileNotFoundError('请保留相邻 Milk_Frog_Family 目录中的两张角色原图')
        heart = path('M27 49 C-33 9 13 -12 27 9 C41 -12 87 9 27 49 Z')

        back = cls.canvas()
        with QPainter(back) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setClipPath(front)
            p.drawImage(-1263,0,sheet)
        bodies = []
        for i, outline in enumerate((front,seat)):
            body = cls.canvas()
            with QPainter(body) as p:
                p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                p.setClipPath(outline)
                if i:
                    p.drawImage(QRectF(42,107,677,621),sitting)
                else:
                    p.drawImage(0,0,sheet)
            bodies.append(body)
        # Release full-size sitting source once cropped into bodies[1].
        del sitting
        # Blend the back into the shared lower body once, outside the animation loop.
        with QPainter(back) as p:
            for y in range(320,391):
                p.setOpacity((y-320)/70)
                row=QRectF(0,y,758,1)
                p.drawImage(row,bodies[0],row)
        # Isolate the original forelimb and foot behind a continuous belly.
        torso=path('M379 74 C300 74 233 128 221 211 C210 285 218 308 184 363 '
                   'C192 415 186 452 175 500 Q176 557 202 595 '
                   'C258 678 500 678 556 595 Q582 557 583 500 '
                   'C572 452 566 415 574 363 C540 308 548 285 537 211 C525 128 458 74 379 74 Z')
        arm=path('M184 363 Q229 383 185 444 Q177 474 174 506 L170 542 L121 542 L121 365 Z')
        leg=path('M210 564 L338 564 L338 720 L205 720 Z')
        # Remove the original fixed belly shadow from the rotating thigh.
        thigh=bodies[0].copy()
        with QPainter(thigh) as p:
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            for x in range(205,339):
                g=QLinearGradient(0,605,0,694)
                top=bodies[0].pixelColor(max(x,212),606)
                base=bodies[0].pixelColor(max(x,213),674)
                g.setColorAt(0,top)
                g.setColorAt(.6,base)
                base.setAlpha(0)
                g.setColorAt(1,base)
                p.fillRect(x,605,1,89,g)
        # Feather only the overlap with the thighs. Keep the free belly edge opaque.
        belly=cls.canvas()
        with QPainter(belly) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setClipPath(torso)
            p.drawImage(0,0,bodies[0])
            solid_belly=belly.copy()
            p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
            for x in (246,512):
                fade=QRadialGradient(x,662,75)
                fade.setColorAt(0,QColor(0,0,0,255))
                fade.setColorAt(.52,QColor(0,0,0,174))
                fade.setColorAt(1,Qt.transparent)
                p.fillRect(x-75,587,150,80,fade)
        half_widths=[]
        postures={0:bodies[0],32:bodies[1]}
        gaps=[]
        for body in bodies:
            alpha=bytes(body.constBits())[3::4]
            gaps.append([379-len(alpha[y*758:y*758+379].rstrip(b"\0")) for y in range(760)])
            half_widths.append([len(alpha[y*758:y*758+379].lstrip(b'\0')) for y in range(760)])
        return dict(
            front=front, seat=seat, foot=foot, side=side, sheet=sheet, heart=heart,
            back=back, bodies=bodies, torso=torso, arm=arm, leg=leg, thigh=thigh,
            belly=belly, solid_belly=solid_belly, half_widths=half_widths,
            postures=postures, gaps=gaps,
        )

    def __init__(self):
        if Artwork._shared_base is None:
            Artwork._shared_base = Artwork._build_shared_base()
        for k, v in Artwork._shared_base.items():
            setattr(self, k, v)

    @staticmethod
    def canvas():
        img=QImage(758,760,QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        return img

    def posture(self,seat):
        # Match the silhouettes row by row, including the widening gap between feet.
        lines=[(74,135),(201,249),(284,316),(510,555),(657,689),(716,713)]
        targets=[round(a+(b-a)*seat) for a,b in lines]
        layers=[self.canvas(),self.canvas()]
        with QPainter(layers[0]) as left, QPainter(layers[1]) as right:
            for p in (left,right):
                p.setRenderHint(QPainter.SmoothPixmapTransform)
            for k,(top,bottom) in enumerate(zip(targets,targets[1:])):
                step=3 if k<4 else 1
                for y in range(top,bottom,step):
                    h=min(step,bottom-y)
                    u=(y-top)/(bottom-top)
                    rows=[lines[k][i]*(1-u)+lines[k+1][i]*u for i in (0,1)]
                    edges=[self.half_widths[i][int(row)] for i,row in enumerate(rows)]
                    edge=edges[0]*(1-seat)+edges[1]*seat
                    gaps=[self.gaps[i][int(row)] for i,row in enumerate(rows)]
                    gap=gaps[0]*(1-seat)+gaps[1]*seat
                    for i,p in enumerate((left,right)):
                        source_h=h*(lines[k+1][i]-lines[k][i])/(bottom-top)
                        if not edges[i] or edges[i]<=gaps[i]:
                            continue
                        if k<4:
                            width=edge/edges[i]*758
                            p.drawImage(QRectF(379-width/2,y,width,h),self.bodies[i],
                                        QRectF(0,rows[i],758,source_h))
                        else:
                            for sign in (-1,1):
                                x=379-edge if sign<0 else 379+gap
                                src=379-edges[i] if sign<0 else 379+gaps[i]
                                p.drawImage(QRectF(x,y,edge-gap,h),self.bodies[i],
                                            QRectF(src,rows[i],edges[i]-gaps[i],source_h))
            for i,p in enumerate((left,right)):
                p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                p.fillRect(layers[i].rect(),QColor(0,0,0,round(255*(seat if i else 1-seat))))
        with QPainter(layers[0]) as p:
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.drawImage(0,0,layers[1])
        return layers[0]

    def compose(self,seat,opening,look,action,laugh):
        # Breathing transforms the painter, so the fully open face is reusable.
        key_face = (seat,look) if seat in (0,1) and opening==1 and not laugh else None
        if key_face and getattr(self,"cached_face_key",None)==key_face:
            return self.cached_face
        # Align eye lines and floor before blending premultiplied pixels.
        if seat in (0,1):
            frame=self.bodies[int(seat)].copy()
        else:
            key=round(seat*32)
            if key not in self.postures:
                if len(self.postures) >= 8:
                    evict = next((k for k in self.postures if k not in (0, 32)), None)
                    if evict is not None:
                        self.postures.pop(evict, None)
                self.postures[key]=self.posture(key/32)
            frame=self.postures[key].copy()
        with QPainter(frame) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            # Keep the face inside the original alpha silhouette.
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            p.translate(379,201+48*seat)
            p.scale(1-.112*seat,1-.166*seat)
            p.translate(-379,-201)
            self.face(p,opening,look,action,laugh)
        if key_face:
            self.cached_face_key,self.cached_face=key_face,frame
        return frame

    @staticmethod
    def struggle(t):
        # Stagger the strokes and vary their strength between bursts.
        seconds=t/1000
        phase=seconds*15+.46*sin(seconds*4)
        effort=.78+.22*cos(seconds*3.7)
        arms=sin(phase)
        legs=sin(phase*1.12+1.1)
        return tuple(effort*(.5+side*wave*.5) for wave in (arms,legs) for side in (-1,1))

    def carried_frame(self,frame,limbs,cross=0,compact=False):
        # Match typical room/desktop targets without allocating a full-size layer.
        if compact:
            out=QImage(379,380,QImage.Format_ARGB32_Premultiplied)
            out.setDevicePixelRatio(0.5)
            out.fill(Qt.transparent)
        else:
            out=self.canvas()
        with QPainter(out) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            for i in range(2):
                hand,kick=limbs[i],limbs[i+2]
                p.save()
                if i:
                    p.translate(758,0)
                    p.scale(-1,1)
                p.save()
                base=p.transform()
                p.translate(197,403)
                p.rotate(66*hand)
                p.scale(1,1-.31*hand)
                p.translate(-197,-403)
                p.setClipPath(self.arm)
                p.drawImage(0,0,self.bodies[0])
                # Join the neck to the moving upper arm along its tangent.
                arm=p.transform()*base.inverted()[0]
                p.restore()
                shoulder=QPainterPath(QPointF(211,315))
                shoulder.cubicTo(QPointF(184,357-14*hand),arm.map(QPointF(172,378)),
                                 arm.map(QPointF(147,420)))
                shoulder.lineTo(arm.map(QPointF(169,434)))
                shoulder.quadTo(QPointF(191,412),QPointF(185,449))
                shoulder.lineTo(218,393)
                shoulder.closeSubpath()
                blend=QLinearGradient(200,338,165,410)
                blend.setColorAt(0,QColor('#fee585'))
                blend.setColorAt(1,QColor('#fee382'))
                p.setCompositionMode(QPainter.CompositionMode_DestinationOver)
                p.fillPath(shoulder,blend)
                p.setCompositionMode(QPainter.CompositionMode_SourceOver)
                p.translate(273+90*cross,595)
                p.rotate(32*kick-7*limbs[3-i]-48*cross)
                p.scale(1,1-.28*kick+.19*limbs[3-i])
                p.translate(-273,-595)
                p.setClipPath(self.leg)
                p.drawImage(0,0,self.thigh)
                p.restore()
            # Contact shadow stays under the belly as either foot swings forward.
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            p.save()
            p.translate(379,561)
            p.scale(1,.47)
            shade=QRadialGradient(0,0,244)
            shade.setColorAt(.76,QColor(143,70,12,54))
            shade.setColorAt(1,QColor(143,70,12,0))
            p.fillRect(QRectF(-244,0,488,244),shade)
            p.restore()
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.drawImage(QRectF(0,390,758,370),self.belly,QRectF(0,390,758,370))
            if cross:
                p.setOpacity(cross)
                p.drawImage(QRectF(0,580,758,180),self.solid_belly,QRectF(0,580,758,180))
                p.setOpacity(1)
            p.setClipPath(self.torso)
            p.drawImage(QRectF(0,0,758,391),frame,QRectF(0,0,758,391))
        return out

    def walking_frame(self,t,direction):
        frame=self.canvas()
        with QPainter(frame) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            self.walk(p,t*pi/STEP_MS,direction)
        return frame

    def walk(self, p, phase, direction):
        p.translate(379, 0)
        p.scale(-direction, 1)
        p.translate(-379, 0)
        for sign, colors in [(-1,('#cd8428','#e8af50')),(1,('#da922e','#fdd972'))]:
            p.save()
            p.translate(sign*59*sin(phase), -39*max(0,sign*sin(phase+pi/2))**2)
            g = QLinearGradient(330,585,375,715)
            for i,c in enumerate(colors):
                g.setColorAt(i,QColor(c))
            p.fillPath(self.foot,g)
            p.restore()
        p.translate(-628,-14*sin(phase)**2)
        p.setClipPath(self.side)
        p.drawImage(0,0,self.sheet)

    def face(self,p,opening,look,action,laugh):
        for x in (284,474):
            p.save()
            p.translate(x,200)
            g = QRadialGradient(0,0,71)
            g.setColorAt(0,QColor('#ffe782'))
            g.setColorAt(.72,QColor('#ffe782'))
            g.setColorAt(1,QColor(255,231,130,0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(QPointF(),68,72)
            if opening > .05:
                p.setClipRect(QRectF(-50,-56*opening,100,112*opening),Qt.IntersectClip)
                p.save()
                rim=QPainterPath()
                rim.addEllipse(QPointF(),40,46)
                p.setClipPath(rim,Qt.IntersectClip)
                p.drawImage(-x,-200,self.sheet)
                p.restore()
                p.rotate(16 if x==284 else -16)
                iris = QRadialGradient(-3,-10,48)
                iris.setColorAt(0,QColor('#eef48a'))
                iris.setColorAt(1,QColor('#bac73d'))
                p.setBrush(iris)
                p.drawEllipse(QPointF(),31.5,38)
                p.rotate(-16 if x==284 else 16)
                p.translate(*look)
                p.translate(-x,-200)
                pupil = QPainterPath()
                pupil.addEllipse(QPointF(x,202),24,29)
                p.setClipPath(pupil,Qt.IntersectClip)
                p.drawImage(0,0,self.sheet)
            else:
                closed = ('M-26 -14 L26 0 L-26 16' if action=='protest' else
                          'M-30 0 Q0 23 30 0' if action=='nap' else 'M-31 8 Q0 -27 31 8')
                if x==474:
                    p.scale(-1,1)
                p.setPen(QPen(QColor('#54341b'),7,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path(closed))
            p.restore()
        if laugh:
            p.save()
            p.setOpacity(laugh)
            p.fillPath(path('M309 270 Q379 288 449 270 Q440 343 379 343 Q318 343 309 270'),QColor('#703619'))
            p.fillPath(path('M337 325 Q379 298 421 325 Q379 356 337 325'),QColor('#f39670'))
            p.restore()

    def dribble(self,p,t,blink):
        # Clip 12.5–23.5. Each release and catch is a hand contact.
        contacts=((0,-166,470),(560,-190,473),(1240,-155,489),(1750,188,462),
                  (2280,-190,457),(2740,-172,480),(3240,181,482),(3740,-169,455),
                  (4220,-191,459),(4750,-193,417),(5270,183,458),(5730,166,489),
                  (6250,-202,407),(7010,-154,468),(7500,0,407),(8000,-152,222),
                  (8500,154,470),(8950,-168,442),(9470,176,401),(10010,-160,482),
                  (10470,0,413),(10740,-163,269),(11000,-370,30))
        for a,b in zip(contacts,contacts[1:]):
            if t<=b[0]:
                break
        u=(t-a[0])/(b[0]-a[0])
        x=a[1]+(b[1]-a[1])*u
        y=a[2]+(b[2]-a[2])*u
        bounce=a[0]<7010 or a[0] in (8950,9470)
        if bounce:
            y=648-(648-y)*(1-4*min(u,1-u)**2)
        elif a[0]>=10470:
            y-=50*sin(pi*u)
        side=max(-1,min(1,x/150))
        dip=curve([400,0,648,1],y)
        reach=curve([0,1,250,1,470,.52,648,0],y)
        limbs=(reach*(1-side)/2,reach*(1+side)/2,
               .43*max(0,side),.43*max(0,-side))
        gaze=(side*7,(y-380)*.024)
        body=self.carried_frame(self.compose(0,blink,gaze,'idle',0),limbs,
                                compact=abs(p.deviceTransform().m11())<=.5)
        p.save()
        p.translate(379+side*10,715)
        p.shear(-side*.065,0)
        p.scale(.89,.98-.105*dip)
        p.drawImage(-379,-715,body)
        p.restore()
        p.save()
        p.translate(379+x,y)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(50,26,5,round(58*curve([400,0,648,1],y))))
        p.drawEllipse(QPointF(0,715-y),63,10)
        self.basketball(p,t*.21,dip)
        p.restore()
        return (1,1,blink,0,0,0,*gaze,*limbs)

    @staticmethod
    def basketball(p,angle,dip=0):
        p.save()
        p.scale(1+.06*dip,1-.05*dip)
        g=QRadialGradient(-23,-29,101)
        for pos,color in ((0,'#ffbf69'),(.52,'#ed762f'),(1,'#9f391a')):
            g.setColorAt(pos,QColor(color))
        p.setBrush(g)
        p.setPen(QPen(QColor('#66321f'),4))
        p.drawEllipse(QPointF(),66,66)
        p.rotate(angle)
        p.setBrush(Qt.NoBrush)
        p.drawLine(-66,0,66,0)
        p.drawLine(0,-66,0,66)
        for sign in (-1,1):
            seam=QPainterPath(QPointF(sign*39,-53))
            seam.quadTo(sign*4,0,sign*39,53)
            p.drawPath(seam)
        p.restore()
    def dance(self,p,t,now,look,blink):
        if t<11000:
            return self.dribble(p,max(t,0),blink)
        t-=11000
        # Local clip 23.5–35.5 s. Cue times in ms, then sway, lean, height,
        # left/right arm and foot lifts. A raised foot transfers weight to the other.
        cues = (
            (0,0,0,1,0,0,0,0),(350,-10,-6,.90,.42,.15,0,0),
            (550,0,5,.98,1,1,.65,0),(1050,0,0,.97,.1,.2,0,.9),
            (1450,0,0,1,0,0,0,0),(1920,14,10,.88,.12,.36,0,0),
            (2130,-9,-7,.98,.32,.06,0,0),(2370,15,12,.91,.05,.42,0,0),
            (2570,-6,-5,1,.4,.04,0,0),(2740,17,12,.89,.1,.35,0,0),
            (3030,18,9,.99,.1,.1,1,0),(3480,0,0,.88,0,0,0,0),
            (3940,-12,-11,1,1,.18,0,.5),(4420,8,13,.96,.1,.1,0,0),
            (4990,0,-8,.82,.25,.16,0,0),(5240,0,0,.97,.7,.7,0,0),
            (5450,0,4,.92,1,1,.92,1),(5720,0,4,.95,.46,.62,0,0),
            (5900,9,12,.81,0,0,0,0),(6500,-14,-10,.86,.1,.24,0,.42),
            (7030,10,6,.98,.05,.1,.5,0),(7430,0,0,1,1,1,0,0),
            (7930,0,-5,.91,.15,.12,0,0),(8460,-13,-12,.94,.1,1,0,0),
            (8980,8,9,1,.98,.05,0,0),(9450,20,13,.76,.08,.74,.55,0),
            (9930,-10,-9,.83,.35,.04,0,0),(10190,0,0,.96,.6,.4,0,0),
            (10460,0,4,.92,.45,.7,1,.48),(10760,0,0,.95,.25,.4,0,0),
            (10880,0,-4,.82,.42,.52,0,0),(11130,-12,-7,1,1,.85,0,.48),
            (11500,10,7,.95,.78,1,.4,0),(11800,0,2,.9,.38,.32,0,0),
            (12000,0,0,1,0,0,0,0))
        t=max(0,min(t,12000))
        for a,b in zip(cues,cues[1:]):
            if t<=b[0]:
                u=curve([a[0],0,b[0],1],t)
                break
        x,angle,sy,left,right,kick_l,kick_r=[v+(w-v)*u for v,w in zip(a[1:],b[1:])]
        jump=0
        for start,end in ((5240,5720),(10190,10760)):
            if start<t<end:
                f=(t-start)/(end-start)
                jump=-4*86*f*(1-f)
        turn=curve([0,0,590,0,1070,1,3090,1,3660,0],t)
        gaze=(angle*.45,0)
        limbs=(left,right,kick_l,kick_r)
        if .25<turn<.75:
            frame=self.walking_frame(t,1 if t<2000 else -1)
        else:
            face=self.back if turn>=.5 else self.compose(0,blink,gaze,'idle',0)
            cross=curve([5240,0,5450,1,5720,0],t)
            frame=self.carried_frame(face,limbs,cross,abs(p.deviceTransform().m11())<=.5)
        p.save()
        p.translate(379+x*.55,715+jump)
        p.shear(-angle*.006,0)
        narrow=sin(2*pi*turn)**2
        p.scale(1-.12*max(left,right)-.16*sin(pi*turn)-.004*abs(angle)-.15*narrow,sy)
        p.translate(-379,-715)
        p.drawImage(0,0,frame)
        p.restore()
        return (1,sy,blink,0,jump,0,*gaze,*limbs)

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None,walk_time=None):
        if self.character == 'milk_dog':
            return self._dog.render(p,action,t,now,seat,look,direction,blink,previous,walk_time)
        if self.character == 'milk_egg':
            return self._egg.render(p,action,t,now,seat,look,direction,blink,previous,walk_time)
        if self.character == 'milk_mouse':
            return self._mouse.render(p,action,t,now,seat,look,direction,blink,previous,walk_time)
        if self.character == 'milk_capy':
            return self._capy.render(p,action,t,now,seat,look,direction,blink,previous,walk_time)
        if self.character == 'soy_milk':
            return self._soy.render(p,action,t,now,seat,look,direction,blink,previous,walk_time)
        if self.character != 'milk_frog':
            return self._family(self,p,action,t,now,seat,look,direction,blink,previous,walk_time)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(-89,0)
        if action=='dance' and not seat:
            return self.dance(p,t,now,look,blink)
        turn=curve([0,0,150,1,1920,1,2070,0],t) if action=='walk' else 0
        if turn>=.5:
            p.translate(379,715)
            p.scale(1-.12*(1-turn),1-.18*(1-turn))
            p.translate(-379,-715)
            p.drawImage(0,0,self.walking_frame(t if walk_time is None else walk_time,direction))
            return (1,1,1,0,0,0,*look,0,0,0,0)
        base = {'nuzzle':'pat','protest':'pat'}.get(action,action)
        tracks = TRACKS.get(base,{})
        def val(key, default=0):
            return curve(tracks[key],t) if key in tracks else default
        pulse = (1-sin(now*pi/1800+pi/2))/2
        sx = val('press.sx',1)+.008*pulse
        sy = val('press.sy',1)+.017*pulse
        opening = val('lid.sy',blink)
        angle = 0
        if action in ('tilt','nuzzle','protest','wave'):
            angle = direction*curve([0,0,370,12,830,8,1150,11,1650,0],t)
            if action in ('protest','nuzzle'):
                opening=curve([0,1,100,0,1260,0,1500,1],t)
        if action=='nod':
            dip=curve([0,0,245,1,540,0,810,.68,1220,0],t)
            sy-=.065*dip
            sx+=.024*dip
            opening=min(opening,curve([0,1,205,0,315,0,500,1],t))
            look=(look[0],look[1]+4*dip)
        if action=='stretch':
            sy=curve([0,1,310,.954,990,1.06,1320,1.055,1940,.988,2240,1],t)
            opening=curve([0,1,250,0,1410,0,1750,1],t)
        limbs=(0,0,0,0)
        if action=='carry':
            angle=1.4*sin(t/143)
            sx=.956
            sy=1.012+.006*sin(t/65)
            if not seat:
                limbs=tuple(v*curve([0,0,145,1],t) for v in self.struggle(t))
        if action=='land':
            sy=curve([0,1,120,.90,255,1.025,420,1],t)
            sx=2-sy
        if action=='glance':
            gaze=curve([0,0,350,-8,830,-8,1100,8,1530,8,1900,0],t)
            u=curve([0,0,350,1,1530,1,1900,0],t)
            look=(gaze+(1-u)*look[0],(1-u)*look[1])
        pose=(sx,sy,opening,angle,val('jump.offsetY'),val('laugh.alpha'),*look,*limbs)
        if previous and t<125:
            u=curve([0,0,125,1],t)
            pose=tuple(x+(y-x)*u for x,y in zip(previous,pose))
        sx,sy,opening,angle,jump,laugh,dx,dy,*limbs=pose
        r=radians(angle)
        local_look=(dx*cos(r)+dy*sin(r),dy*cos(r)-dx*sin(r))
        if turn:
            sx*=1-.48*turn
            sy*=1-.18*turn
            opening*=1-2*turn
        frame=self.compose(seat,opening,local_look,action,laugh)
        if not seat and any(limbs):
            frame=self.carried_frame(frame,limbs)
        p.save()
        p.translate(379,715+jump)
        p.scale(sx,sy)
        p.translate(-379,-715)
        if abs(angle)<.01:
            p.drawImage(0,0,frame)
        else:
            # Rigid face, smoothly diminishing rotation below the neck, fixed feet.
            neck=int(345+32*seat)
            p.setRenderHint(QPainter.Antialiasing,False)
            # One strip per displayed pixel on small pets.
            step=max(1,min(5,round(1/max(.01,abs(p.deviceTransform().m22())))))
            for y in [0,*range(neck,550,step),550]:
                height=neck if not y else (210 if y==550 else min(step,550-y))
                p.save()
                p.setClipRect(QRectF(0,y,758,height),Qt.IntersectClip)
                p.translate(379,neck)
                p.rotate(angle*curve([neck,1,550,0],y))
                p.translate(-379,-neck)
                p.drawImage(0,0,frame)
                p.restore()
        p.restore()
        if action in ('pat','nuzzle','wave'):
            p.setOpacity(curve([0,0,180,1,620,1,980,0],t))
            p.translate(510,100+52*seat-0.09*min(t,980))
            p.setPen(QPen(Qt.white,3))
            p.setBrush(QColor('#fc7775'))
            p.drawPath(self.heart)
        if action=='nap':
            p.setOpacity(val('dream.alpha'))
            p.setPen(QColor('#6572b2'))
            for i in range(3):
                p.setFont(QFont('Segoe UI',20+6*i,QFont.Bold))
                p.drawText(QPointF(491+42*i,151-40*i+val('drift.offsetY')+52*seat),'z')

        return pose
