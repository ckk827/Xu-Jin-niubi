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
    def __init__(self):
        self.front, self.seat, self.foot, self.side = map(path, DATA['paths'])
        self.sheet = QImage(str(ASSETS/'milk-frog-turnaround-v2.png'))
        self.sitting = QImage(str(ASSETS/'milk-frog-sitting-v1.2.png'))
        if self.sheet.isNull() or self.sitting.isNull():
            raise FileNotFoundError('请保留相邻 Milk_Frog_Family 目录中的两张角色原图')
        self.heart = path('M27 49 C-33 9 13 -12 27 9 C41 -12 87 9 27 49 Z')

        self.bodies = []
        for i, outline in enumerate((self.front,self.seat)):
            body = self.canvas()
            with QPainter(body) as p:
                p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
                p.setClipPath(outline)
                if i:
                    p.drawImage(QRectF(42,107,677,621),self.sitting)
                else:
                    p.drawImage(0,0,self.sheet)
            self.bodies.append(body)
        # Isolate the original forelimb and foot behind a continuous belly.
        self.torso=path('M379 74 C300 74 233 128 221 211 C210 285 218 308 184 363 '
                        'C192 415 186 452 175 500 Q176 557 202 595 '
                        'C258 678 500 678 556 595 Q582 557 583 500 '
                        'C572 452 566 415 574 363 C540 308 548 285 537 211 C525 128 458 74 379 74 Z')
        self.arm=path('M184 363 Q229 383 185 444 Q177 474 174 506 L170 542 L121 542 L121 365 Z')
        self.leg=path('M210 564 L338 564 L338 720 L205 720 Z')
        # Remove the original fixed belly shadow from the rotating thigh.
        self.thigh=self.bodies[0].copy()
        with QPainter(self.thigh) as p:
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            for x in range(205,339):
                g=QLinearGradient(0,605,0,694)
                top=self.bodies[0].pixelColor(max(x,212),606)
                base=self.bodies[0].pixelColor(max(x,213),674)
                g.setColorAt(0,top)
                g.setColorAt(.6,base)
                base.setAlpha(0)
                g.setColorAt(1,base)
                p.fillRect(x,605,1,89,g)
        # Feather only the overlap with the thighs. Keep the free belly edge opaque.
        self.belly=self.canvas()
        with QPainter(self.belly) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.setClipPath(self.torso)
            p.drawImage(0,0,self.bodies[0])
            p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
            for x in (246,512):
                fade=QRadialGradient(x,662,75)
                fade.setColorAt(0,QColor(0,0,0,255))
                fade.setColorAt(.52,QColor(0,0,0,174))
                fade.setColorAt(1,Qt.transparent)
                p.fillRect(x-75,587,150,80,fade)
        self.half_widths=[]
        self.postures={0:self.bodies[0],32:self.bodies[1]}
        self.gaps=[]
        for body in self.bodies:
            alpha=bytes(body.constBits())[3::4]
            self.gaps.append([379-len(alpha[y*758:y*758+379].rstrip(b"\0")) for y in range(760)])
            self.half_widths.append([len(alpha[y*758:y*758+379].lstrip(b'\0')) for y in range(760)])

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
        # Align eye lines and floor before blending premultiplied pixels.
        if seat in (0,1):
            frame=self.bodies[int(seat)].copy()
        else:
            key=round(seat*32)
            if key not in self.postures:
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

    def carried_frame(self,frame,limbs):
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
                p.translate(273,595)
                p.rotate(32*kick-7*limbs[3-i])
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
            p.drawImage(QRectF(0,391,758,369),self.belly,QRectF(0,391,758,369))
            p.setClipPath(self.torso)
            p.drawImage(QRectF(0,0,758,391),frame,QRectF(0,0,758,391))
        return out

    def walking_frame(self,t,direction):
        frame=self.canvas()
        with QPainter(frame) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            self.walk(p,t*pi/345,direction)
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

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None):
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(-89,0)
        turn=curve([0,0,150,1,1920,1,2070,0],t) if action=='walk' else 0
        if turn>=.5:
            p.translate(379,715)
            p.scale(1-.12*(1-turn),1-.18*(1-turn))
            p.translate(-379,-715)
            p.drawImage(0,0,self.walking_frame(t,direction))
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
            for y in [0,*range(neck,550),550]:
                height=neck if not y else (210 if y==550 else 1)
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
