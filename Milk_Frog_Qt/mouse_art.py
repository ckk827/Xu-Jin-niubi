"""Milk mouse. Joint and matte coordinates use the original 1218 × 1223 portrait."""
from math import sin, cos, pi
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QPainterPath, QTransform, QColor, QFont, QImage, QPainter, QPen, QLinearGradient, QRadialGradient

if __package__:
    from .art import ASSETS, curve, path, STEP_MS
    from .dog_art import Part, blank, gradient, HINTS
else:
    from art import ASSETS, curve, path, STEP_MS
    from dog_art import Part, blank, gradient, HINTS

SCALE = .605
BITES = (520, 910, 1320, 1550)


def cheese():
    image = blank(200, 154)
    with QPainter(image) as p:
        p.setRenderHints(HINTS)
        p.setPen(Qt.NoPen)
        p.setBrush(gradient(47,145,'#ffe77a','#ffbc32','#e98a1b'))
        p.drawPath(path('M12 54 Q8 42 26 39 L181 52 Q192 56 189 72 L186 124 '
                        'Q185 145 163 142 L27 120 Q12 117 12 103 Z'))
        p.setBrush(gradient(6,80,'#fff7b0','#ffdf59'))
        p.drawPath(path('M13 48 Q10 42 28 35 L110 7 Q122 3 135 12 L184 52 '
                        'Q196 65 174 67 L28 55 Q15 54 13 48'))
        for x,y,r,h in ((69,38,12,6),(122,24,9,5),(142,48,7,4),
                        (45,83,11,12),(94,103,16,16),(148,87,9,10),(152,123,6,6)):
            p.setBrush(QColor('#ffe57b'))
            p.drawEllipse(QPointF(x,y+2),r+1,h+1)
            p.setBrush(gradient(y-h,y+h,'#b96515','#e9941a','#ffc43f'))
            p.drawEllipse(QPointF(x,y),r,h)
    return image


def feather(part, start, end):
    g = QLinearGradient(QPointF(*start)-part.pivot-part.origin,
                        QPointF(*end)-part.pivot-part.origin)
    g.setColorAt(0,Qt.transparent)
    g.setColorAt(1,Qt.black)
    with QPainter(part.image) as p:
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(part.image.rect(),g)


def clean_matte(part):
    # The portrait has a white backdrop. Fade pale spill by its blue
    # component before resampling, preserving warm yellow highlights.
    src = part.image.convertToFormat(QImage.Format_RGBA8888)
    alpha = bytes(src.constBits())[2::4].translate(
        bytes(round(255*curve((144,1,215,0),b)) for b in range(256)))
    mask = QImage(alpha,src.width(),src.height(),src.width(),QImage.Format_Alpha8)
    with QPainter(part.image) as p:
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.drawImage(0,0,mask)


def glow(width, height, *stops):
    image = blank(width, height)
    with QPainter(image) as p:
        p.scale(width/2,height/2)
        g = QRadialGradient(1,1,1)
        for at,color in stops:
            g.setColorAt(at,QColor(color))
        p.fillRect(QRectF(0,0,2,2),g)
    return image


class MilkMouseArtwork:
    def __init__(self):
        photo = QImage(str(ASSETS/'milk-mouse-front-v1.png'))
        if (photo.width(),photo.height()) != (1218,1223):
            raise ValueError('Unexpected mouse portrait size')
        self.ears = (
            Part(photo,'M565 260 C554 75 343 47 291 202 C253 321 363 423 483 392 '
                       'Q566 352 565 260',(504,334)),
            Part(photo,'M726 258 C755 52 983 57 1007 224 C1027 333 932 417 817 393 '
                       'Q727 365 726 258',(790,334)))
        self.arms = (
            Part(photo,'M352 703 C330 673 257 604 260 532 Q259 512 275 505 '
                       'Q285 487 304 488 Q318 470 333 494 L349 516 Q368 486 380 510 '
                       'C383 525 371 549 399 562 C494 607 431 780 352 703',(392,628)),
            Part(photo,'M859 635 Q901 595 925 624 C962 664 1012 722 1037 749 '
                       'C1057 780 1064 811 1036 808 Q1026 824 997 811 '
                       'C880 762 813 698 859 635',(918,706)))
        # Keep solid silhouettes behind the torso, feather the front overlap.
        for part in self.ears+self.arms:
            clean_matte(part)
        self.roots = [arm.image.copy() for arm in self.arms]
        feather(self.arms[0],(435,655),(367,630))
        feather(self.arms[1],(875,676),(949,736))
        self.legs = (
            Part(photo,'M414 1026 C414 923 582 923 582 1026 L582 1096 Q581 1138 503 1137 '
                       'Q418 1137 415 1105 Z',(499,1042)),
            Part(photo,'M712 1026 C712 923 879 923 879 1026 L879 1103 Q877 1138 797 1137 '
                       'Q715 1137 713 1105 Z',(796,1042)))
        for leg in self.legs:
            with QPainter(leg.image) as p:
                p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                p.fillRect(leg.image.rect(),gradient(0,118,'#dfc459','#d6b448','#00d6b448'))
        tail = Part(photo,'M862 1010 C990 1051 1023 925 1107 943 '
                          'Q1137 948 1146 969 Q1147 974 1137 966 C1045 907 1041 1067 863 1046 Z')
        clean_matte(tail)
        self.tails = []
        for j in range(24):
            frame = blank(300,250)
            with QPainter(frame) as p:
                p.setRenderHints(HINTS)
                for x in range(tail.image.width()):
                    u = x/300
                    y = 50+u*(43*sin(j*pi/12-3*u)+13*sin(j*pi/6-5*u))
                    p.drawImage(QRectF(x,y,1,tail.image.height()),tail.image,
                                QRectF(x,0,1,tail.image.height()))
            self.tails.append(frame)
        # Keep each original orbit, replacing only the pupil bed for tracking.
        self.eyes = []
        for x,y in ((540,366),(756,368)):
            orbit = photo.copy(x-52,y-60,104,110)
            with QPainter(orbit) as p:
                p.setRenderHints(HINTS)
                p.setPen(Qt.NoPen)
                g = QRadialGradient(52,60,34)
                g.setColorAt(0,QColor('#e6ebaa'))
                g.setColorAt(.84,QColor('#cdd587'))
                g.setColorAt(1,QColor('#00bdc674'))
                p.setBrush(g)
                p.drawEllipse(QPointF(52,60),34,36)
                p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                p.drawImage(0,0,glow(104,110,(0,'#ffffff'),(.8,'#ffffff'),(1,'#00ffffff')))
            self.eyes.append(orbit)
        self.snack = cheese()
        self.shadow = glow(680,62,(0,'#780f0901'),(.55,'#500f0901'),(1,'#000f0901'))
        self.clay = QLinearGradient(0,0,0,1)
        self.clay.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
        for y,color in ((0,'#fbed83'),(.16,'#e4d05b'),(.35,'#e2c458'),
                        (.61,'#edd366'),(.9,'#d9b84d'),(1,'#cba441')):
            self.clay.setColorAt(y,QColor(color))
        self.chin = glow(520,380,(0,'#c2b68a24'),(.5,'#75be9128'),(1,'#00be9128'))
        self.belly = glow(720,540,(0,'#33fff495'),(.56,'#18fff495'),(1,'#00fff495'))
        self.rim = glow(224,472,(0,'#50fff2ad'),(1,'#00fff2ad'))
        self.muzzle = glow(234,100,(0,'#93fff48a'),(1,'#00fff48a'))
        self.cheek = blank(152,124)
        with QPainter(self.cheek) as p:
            p.scale(1,.81)
            g = QRadialGradient(76,76,76)
            for at,c in ((0,'#fff28c'),(.64,'#e3c351'),(1,'#00d8b343')):
                g.setColorAt(at,QColor(c))
            p.fillRect(0,0,152,152,g)


    def torso(self,p,head,drop,width,bottom):
        # Both neck tangents follow the rigid head. Cubics end vertically at
        # the widest part of the belly and horizontally at the planted base.
        at = lambda x,y: head.map(QPointF(x,y))
        shape = QPainterPath(at(647,244))
        waist = 822+.44*drop
        left,right = 647-width,647+width
        shape.cubicTo(at(486,244),at(487,340),at(456,462))
        shape.cubicTo(at(425,584),QPointF(left,waist-152),QPointF(left,waist))
        shape.cubicTo(left,waist+158,447,bottom,647,bottom)
        shape.cubicTo(847,bottom,right,waist+158,right,waist)
        shape.cubicTo(QPointF(right,waist-152),at(869,584),at(838,462))
        shape.cubicTo(at(807,340),at(808,244),at(647,244))
        p.save()
        p.setClipPath(shape,Qt.IntersectClip)
        p.fillRect(shape.boundingRect(),self.clay)
        p.drawImage(QPointF(287,waist-310),self.belly)
        for edge in (left,right):
            p.drawImage(QPointF(edge-112,waist-290),self.rim)
        p.setTransform(head,True)
        p.drawImage(387,351,self.chin)
        p.drawImage(530,383,self.muzzle)
        p.restore()

    def face(self,p,lid,dx,dy,hang,joy,angry,reach,bite,rest):
        ink = QColor('#482619')
        p.setPen(QPen(ink,5,Qt.SolidLine,Qt.RoundCap))
        puff = max(angry,reach*(.38+.62*bite))
        for sign,eye in zip((-1,1),self.eyes):
            x = 541 if sign < 0 else 754
            if puff:
                p.save()
                p.setOpacity(.54*puff)
                p.translate(647+sign*(119+12*puff),464)
                p.scale(.72+.12*puff,.8+.25*puff)
                p.drawImage(-76,-62,self.cheek)
                p.restore()
            p.save()
            p.translate(x-sign*4*reach,360+dy*.36)
            size = 1+.055*hang+.045*reach
            p.scale(size,size)
            # A blink covers the eye instead of squashing its texture.
            if lid > 0:
                p.save()
                if lid < 1:
                    aperture = QPainterPath()
                    aperture.addEllipse(QPointF(0,5),45+12*lid,60*lid)
                    p.setClipPath(aperture,Qt.IntersectClip)
                    p.setOpacity(curve((0,0,.38,1),lid))
                p.drawImage(-52,-54,eye)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor('#040506'))
                p.drawEllipse(QPointF(dx,6+dy*.42),22.5,24.5)
                p.restore()
            if lid < .5:
                p.setOpacity(1-2*lid)
                p.drawArc(QRectF(-32,-10,64,21),195*16,150*16)
            p.restore()
            if angry:
                p.save()
                p.setOpacity(angry)
                p.drawLine(QPointF(x-sign*16,289),QPointF(x+sign*14,300))
                p.restore()
        p.save()
        p.translate(647,456+rest*8)
        mouth = max(hang,joy,reach)
        p.scale(1-.79*mouth-.56*angry,1)
        if mouth < .1:
            smile = QPainterPath(QPointF(-69,-5))
            smile.quadTo(0,14+14*rest,69,-5)
            p.setPen(QPen(ink,3.7,Qt.SolidLine,Qt.RoundCap))
            p.drawPath(smile)
        else:
            p.setBrush(ink)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(0,0),69,2+17*hang+joy*24+reach*(1+13*(1-bite)))
        p.restore()

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None,walk_time=None):
        side = direction or 1
        dx,dy = look
        lid = blink
        lift = turn = angle = lean = rest = hang = joy = angry = reach = bite = 0
        step = stride = flap = wave = waving = 0
        press = .013*(1-cos(now/550))
        twitch = curve((0,0,110,1,320,0),now%3540)*sin(now/32)*5
        tail = now/300
        if action == 'sit':
            seat = max(seat,curve((0,0,440,1),t))
        elif action == 'doze':
            rest = seat = 1
            lid = 0
            angle = 5
            press += .05+.016*sin(t/660)
        elif action == 'nap':
            rest = curve((0,0,1120,1,4750,1,5600,0),t)
            seat += (1-seat)*rest
            press += rest*(.043+.016*sin(t/660))
            lid *= curve((0,1,440,1,735,0,5120,0,5410,1),t)
            dy += 18*rest
            angle = 4*rest
        elif action == 'walk':
            stride = curve((0,0,190,1,1860,1,2070,0),t)
            turn = side*stride
            phase = (t if walk_time is None else walk_time)*2*pi/STEP_MS
            step = stride*sin(phase)
            lean = 36*turn
            angle = 3*turn
            lift = 13*step**2
            press += .021*stride*cos(phase*2)
            twitch += 5*stride*sin(phase*2)
            tail += 1.8*phase
        elif action in ('carry','bounce'):
            hang = 1 if action=='carry' else .42
            lift = 38+5*sin(t/73)
            angle = 3*sin(t/86)
            step = sin(t/53)*hang
            flap = 32*sin(t/57)*hang
            press = -.028*hang+.012*sin(t/46)
            if action=='bounce':
                press += .15*cos(t/54)**4
            twitch += 5*sin(t/44)
            tail = t/57
        elif action=='land':
            press += curve((0,0,98,.13,214,-.045,318,.024,420,0),t)
        elif action in ('pat','nuzzle','tilt','wave','tickle','protest'):
            end = {'pat':1050,'tickle':1300}.get(action,1650)
            u = curve((0,0,240,1,end-310,1,end,0),t)
            if action=='protest':
                angry = u
                press += .05*u
                lean = 11*u*sin(t/63)
            elif action=='wave':
                waving = u
                wave = u*(10+27*sin(t/88))
                twitch += 5*u*sin(t/88)
            elif action=='tickle':
                joy = u*(.7+.3*sin(t/37))
                lean = 13*u*sin(t/39)
                press += .046*joy
                twitch += 10*u*sin(t/29)
            else:
                lean = side*u*(48+10*sin(t/110) if action=='nuzzle' else 52)*(1-.37*seat)
                angle = lean*.17
                if action!='tilt':
                    press += .06*u
                    twitch += u*(4+5*sin(t/71))
                    lid *= 1-.12*u
        elif action=='nod':
            nod = curve((0,0,260,1,520,0,840,.81,1320,0),t)
            press += .078*nod
            dy += 17*nod
            lid *= 1-nod
        elif action=='glance':
            gaze = curve((0,0,300,-1,740,-1,1080,1,1500,1,1900,0),t)
            turn = curve((0,0,430,-1,780,-1,1210,1,1540,1,1900,0),t)
            dx = dx*(1-abs(gaze))+12*gaze
            angle = 3*turn
            twitch += 4*turn
        elif action=='stretch':
            u = curve((0,0,330,-.55,930,1,1550,1,2240,0),t)
            press -= .072*u
            flap = -24*u
            twitch += 6*u
        elif action=='nibble_cheese':
            reach = curve((0,0,465,1,1830,1,2340,0),t)
            bite = max(curve((-95,0,0,1,73,.18,129,.55,220,0),t-at) for at in BITES)
            if side < 0 and dx < 0:
                lean = -36*reach
                angle = -3*reach
            else:
                dx *= 1-reach
            dy += (17-dy)*reach
            lid = min(lid,curve((0,1,690,1,752,0,833,1,1680,1,1750,0,1850,1),t))
            twitch += 10*bite
            press += .022*bite
            tail += t/121
        drop = 86*seat+435*press
        width = 302+18*seat+112*press
        pose = (drop,width,seat,angle,turn,lid,dx,dy,lean,reach,angry,hang)
        if previous and t<95:
            u = curve((0,0,95,1),t)
            pose = tuple(a+(b-a)*u for a,b in zip(previous,pose))
            drop,width,seat,angle,turn,lid,dx,dy,lean,reach,angry,hang = pose

        p.save()
        p.setRenderHints(HINTS)
        p.translate(290,715-lift)
        p.scale(SCALE,SCALE)
        p.translate(-647,-1137)
        head = QTransform()
        head.translate(647+lean*.5,530+drop)
        head.rotate(angle)
        head.translate(-647,-530)
        if seat:
            p.save()
            p.setOpacity(seat)
            p.drawImage(307,1092,self.shadow)
            p.restore()
        p.save()
        p.translate(828,1029+20*seat)
        p.rotate(8*seat+8*hang*sin(t/62)-5*stride)
        p.scale(.81-.08*seat-.08*max(0,press),1)
        p.drawImage(8,-155,self.tails[round(tail*12/pi)%24])
        p.restore()
        # Swing the lowered paw in first and meet it with the raised one.
        gather = reach*(2-reach)
        relax = seat*(1-reach)*(1-waving)
        angles = (2*sin(now/454)+wave+flap+95*reach-(18+6*rest)*relax,
                  1.65*flap*(1-.55*hang)+8*step+171*gather+9*seat*(1-reach))
        shifts = ((lean*.18+69*reach-4*relax,drop*.76-16*reach+112*sin(reach*pi)),
                  (lean*.10-15-70*gather-abs(flap)*.65+seat*14,drop*.76-91*reach))
        for arm,root,a,(x,y) in zip(self.arms,self.roots,angles,shifts):
            p.save()
            p.translate(arm.pivot+QPointF(x,y))
            p.rotate(a)
            p.drawImage(arm.origin,root)
            p.restore()
        for sign,leg in zip((-1,1),self.legs):
            kick = sign*step
            foot_y = -max(0,kick)*50-9*seat
            if stride and kick<=0:
                foot_y += lift/SCALE-10*abs(kick)
            leg.draw(p,kick*(10+9*hang)-sign*8*seat,1,
                     sign*15*seat+kick*24*side,foot_y)
        p.save()
        p.setTransform(head,True)
        for sign,ear in zip((-1,1),self.ears):
            ear.draw(p,sign*(rest*9+hang*9+angry*10-twitch),1,0,rest*12)
        p.restore()
        self.torso(p,head,drop,width,1076+17*seat)
        p.save()
        p.setTransform(head,True)
        self.face(p,lid,dx,dy,hang,joy,angry,reach,bite,rest)
        p.restore()
        if reach>.55:
            show = curve((.55,0,.94,1),reach)
            p.save()
            p.translate(647,drop+481+(1-reach)*208-11*bite)
            p.scale(show,show)
            p.drawImage(-100,-10,self.snack)
            p.restore()
        for arm,a,(x,y) in zip(self.arms,angles,shifts):
            arm.draw(p,a,1,x,y)
        if reach:
            p.setPen(Qt.NoPen)
            for i,at in enumerate(BITES):
                u = (t-at)/207
                if 0<u<1:
                    p.setOpacity(1-u*u)
                    for j in range(3):
                        p.setBrush(QColor(('#f9ad2b','#fff193','#ffc239')[j]))
                        x = (-1)**(j+i)*(31+u*(58+j*20))
                        p.drawEllipse(QPointF(647+x,drop+453-125*u+191*u*u+j*7),5-j,4-j)
        if rest and action != 'doze':
            p.setPen(QColor('#b88c4e'))
            p.setFont(QFont('Segoe UI',32,QFont.Bold))
            for i in range(3):
                u = (t/2400+i/3)%1
                p.setOpacity(rest*sin(pi*u)**.55)
                p.drawText(QPointF(859+196*u,645-93*u),'z')
        p.restore()
        return pose

