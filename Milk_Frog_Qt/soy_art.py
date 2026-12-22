"""Soy Milk. Body coordinates follow the front plate, facial coordinates the portrait."""
from math import sin, cos, pi, exp

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QColor, QFont, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient, QTransform)

if __package__:
    from .art import ASSETS, STEP_MS, curve, path
    from .dog_art import HINTS, Part, blank, gradient
else:
    from art import ASSETS, STEP_MS, curve, path
    from dog_art import HINTS, Part, blank, gradient


def radial(x, y, radius, *colors):
    g = QRadialGradient(x, y, radius)
    for i, color in enumerate(colors):
        g.setColorAt(i/(len(colors)-1), QColor(color))
    return g


def eyes(sheet):
    """Interpolate across each socket in linear strips, feather in both axes.
    Keep the original lashes stationary and slide the glossy iris under them.
    """
    result = []
    for x, sign in ((393,-1),(628,1)):
        patch = sheet.copy(x-100,400,200,160)
        original = patch.copy()
        skin = patch.copy()
        # Low-pass the two clean skin samples so grain never streaks down the lids.
        samples = patch.scaled(32,160,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        samples = samples.scaled(200,160,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
        for i in range(200):
            a = samples.pixelColor(i,10)
            b = samples.pixelColor(i,140)
            fade = curve((90,1,99,0),abs(i-100))
            for j in range(10,141):
                k = (j-10)/130
                weight = fade*curve((10,0,23,1,124,1,140,0),j)
                old = patch.pixelColor(i,j).getRgb()
                rgb = [round(v+weight*(lo+(hi-lo)*k-v))
                       for lo,hi,v in zip(a.getRgb()[:3],b.getRgb(),old)]
                skin.setPixelColor(i,j,QColor(*rgb))
        with QPainter(sheet) as p:
            p.drawImage(x-100,400,skin)
        iris = Part(patch,'M60 80 C60 25 140 25 140 80 C140 136 60 136 60 80Z')
        # A slightly inset opening keeps the dark eyeliner on the photograph.
        opening = path('M42 78 C42 23 145 29 157 91 Q155 122 100 122 Q42 121 42 78Z')
        if sign == 1:
            opening = path('M43 91 C55 29 158 23 158 78 Q158 121 100 122 Q45 122 43 91Z')
        with QPainter(patch) as p:
            p.setRenderHints(HINTS)
            p.fillPath(opening,radial(108,107,68,'#ffeddf','#dfccbb','#79614c'))
        result.append((patch,iris,opening,original))
    return result


def mouth_layers(head):
    """Build the skin and clay relief once, centred on portrait (513, 614)."""
    skin = blank(180, 80)
    lips = blank(108, 80)
    # Average across short strips to avoid stretching individual pores.
    samples = head.copy(423, 574, 180, 80)
    samples = samples.scaled(30, 80, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    samples = samples.scaled(180, 80, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    for i in range(180):
        x = abs(i - 90)
        # The smile tips sit higher and the chin shadow is deepest at centre.
        taper = min(1, (x / 66)**2)
        top, bottom = round(16 - 5*taper), round(74 - 20*taper)
        a = samples.pixelColor(i, top).getRgb()[:3]
        b = samples.pixelColor(i, bottom).getRgb()[:3]
        side = curve((68, 1, 89, 0), x)
        for j in range(top, bottom):
            t = (j - top) / (bottom - top)
            alpha = side * curve((top, 0, top+9, 1, bottom-14, 1, bottom, 0), j)
            rgb = [round(lo + t*(hi-lo)) for lo, hi in zip(a, b)]
            skin.setPixelColor(i, j, QColor(*rgb, round(255*alpha)))

    # A slightly wider upper opening, with diffuse occlusion under the lip.
    for j in range(80):
        y = (j - 40) / 15
        for i in range(108):
            x = (i - 54) / 18
            r = (abs(x*(1 + .09*y))**2.3 + abs(y)**2.3)**(1/2.3)
            shadow = exp(-1.6*x*x - 5*(y-1.48)**2)
            rim = exp(-3.4*(r-1)**2)
            gloss = exp(-2.6*(x-.23)**2 - 24*(y-1.14+.37*x*x)**2)
            depth = curve((.84, 1, 1.09, 0), r)
            light = exp(-1.7*(x-.15)**2 - 2.8*(y-.62)**2)
            # Composite from the softest outer tint to the recessed interior.
            color = QColor(151, 71, 24, round(106*shadow))
            for tint, weight in (
                ((227, 133, 72), .92*rim),
                ((255, 218, 163), .87*gloss),
                ((81+91*light, 31+42*light, 22+32*light), depth),
            ):
                alpha = weight + color.alphaF()*(1-weight)
                if alpha:
                    rgb = [round(v+(w-v)*weight/alpha)
                           for v, w in zip(color.getRgb(), tint)]
                    color = QColor(*rgb, round(255*alpha))
            lips.setPixelColor(i, j, color)
    return skin, lips


def belly(front):
    # Only keep the soft photographic belly. The rig supplies the entire silhouette.
    plate = front.copy(360,600,420,490).convertToFormat(QImage.Format_ARGB32_Premultiplied)
    with QPainter(plate) as q:
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        for g in (QLinearGradient(0,0,420,0),QLinearGradient(0,0,0,490)):
            for u,c in ((.065,Qt.transparent),(.18,Qt.black),(.82,Qt.black),(.91,Qt.transparent)):
                g.setColorAt(u,c)
            q.fillRect(plate.rect(),g)
        q.translate(211,259)
        q.scale(1.13,1)
        q.fillRect(-210,-270,420,540,radial(0,0,179,'#ff000000',
                   '#ff000000','#ff000000','#ec000000','#00000000'))
    return plate


def bent_arm(degrees):
    # Sweep the light continuously around a quadratic elbow. The silhouette
    # and the inner highlights share a centreline, even when waving.
    a = degrees*pi/180
    v = QPointF(sin(a),cos(a))
    elbow = QPointF(0,150)
    line = QPainterPath()
    line.lineTo(0,107)
    line.quadTo(elbow,elbow+v*43)
    line.lineTo(elbow+v*177)
    rect = line.boundingRect().toAlignedRect().adjusted(-51,-51,51,51)
    image = blank(rect.width(),rect.height())
    with QPainter(image) as p:
        p.setRenderHints(HINTS)
        p.translate(-rect.topLeft())
        for i in range(24):
            u = i/23
            light = 1-(1-u)**3
            gold = QColor.fromRgbF(.80+.19*light,.55+.30*light,.18+.22*light)
            cocoa = QColor.fromRgbF(.21+.21*light,.115+.17*light,.075+.13*light)
            g = QLinearGradient(elbow+v*120,elbow+v*221)
            g.setColorAt(0,gold)
            g.setColorAt(.36,cocoa)
            g.setColorAt(1,QColor('#412619'))
            p.setPen(QPen(g,94-81*u,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawPath(line.translated(10*u,-4*u))
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(rect,gradient(0,78,Qt.transparent,'#24000000',
                                 '#83000000','#df000000',Qt.black))
    return QPointF(rect.topLeft()),image


def leg():
    image = blank(194,276)
    with QPainter(image) as p:
        p.setRenderHints(HINTS)
        p.translate(89,0)
        # Feather the calf into the continuous hip surface before adding the sole.
        shape = path('M-73 40 L73 40 L73 191 C73 270 -73 270 -73 191Z')
        p.fillPath(shape,radial(24,124,151,'#ffe387','#f5c454','#c58130'))
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.fillRect(-80,0,170,276,gradient(40,180,Qt.transparent,'#28000000',
                                         '#99000000',Qt.black))
        for side in (-1,1):
            fade = QLinearGradient(44*side,140,72*side,128)
            fade.setColorAt(0,Qt.black)
            fade.setColorAt(1,Qt.transparent)
            p.fillRect(-80,0,170,276,fade)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        foot = path('M-72 214 C-64 170 48 161 84 209 '
                    'C119 263 65 272 7 272 Q-87 272 -72 214Z')
        p.fillPath(foot,radial(37,200,87,'#98735a','#603d2a','#341e16'))
    return image


class SoyMilkArtwork:
    def __init__(self):
        front = QImage(str(ASSETS/'soy-milk-front-v1.png'))
        head = QImage(str(ASSETS/'soy-milk-head-v1.png')).convertToFormat(QImage.Format_ARGB32_Premultiplied)
        if front.isNull() or head.isNull():
            raise ValueError('Missing Soy Milk artwork')
        outline = (
            'M224 679 C224 587 177 391 246 260 Q260 228 283 201 '
            'C351 88 504 46 580 120 Q624 96 654 133 '
            'C755 164 810 345 775 446 C831 433 844 571 746 577 '
            'Q738 626 744 683 Q746 693 722 692 L582 687 '
            'Q510 712 443 686 L308 689 Q315 714 282 705 Q223 698 224 679Z')
        self.portrait = Part(head,outline)
        self.mouth_skin, self.open_mouth = mouth_layers(head)
        self.eyes = eyes(head)
        self.head = Part(head,outline)
        self.belly = belly(front)
        self.skin = radial(610,828,432,'#fff0ae','#ffdb6c','#e5a441','#b67028')
        self.neck = gradient(520,702,'#ba691c','#dc9c31','#00edaf38')
        self.arms = {a:bent_arm(a) for a in range(-90,121,2)}
        self.leg = leg()
        self.confetti = tuple(QColor(c) for c in ('#efb64e','#74c7bf','#e8947c','#a094d6'))
        self.lash = path('M16 84 Q35 90 49 85 Q101 63 157 92 '
                         'Q105 79 54 96 Q29 101 16 84Z')
        self.star = path('M0 -1 Q0.09 -0.1 0.77 0 Q0.09 0.1 0 1 Q-0.09 0.1 -0.77 0 Q-0.09 -0.1 0 -1Z')

        # Small particle tiles avoid rerasterising paths and rounded corners.
        self.tiles = {}
        for color in range(5):
            for step in range(12):
                tile = blank(64,64)
                with QPainter(tile) as q:
                    q.setRenderHints(HINTS)
                    q.translate(32,32)
                    q.rotate(step*15)
                    if color==4:
                        q.scale(29,29)
                        q.fillPath(self.star,QColor('#ecac38'))
                        q.scale(.59,.72)
                        q.fillPath(self.star,QColor('#fff7bd'))
                    else:
                        q.setPen(Qt.NoPen)
                        q.setBrush(self.confetti[color])
                        q.drawRoundedRect(QRectF(-2,-8,4,16),2,2)
                self.tiles[color,step] = tile

    def face(self,p,lids,dx,dy,surprise):
        neutral = lids == (1,1) and not (dx or dy)
        (self.portrait if neutral else self.head).draw(p)
        for i,(photo,iris,opening,original) in enumerate(() if neutral else self.eyes):
            lid = max(0,min(1,lids[i]))
            p.save()
            p.translate((293,528)[i],400)
            if lid:
                p.save()
                if lid < 1:
                    y = 87-54*lid-30*lid**5
                    cover = QPainterPath()
                    cover.moveTo(0,y+24)
                    cover.quadTo(100,y-22,200,y+24)
                    cover.lineTo(200,144)
                    cover.lineTo(0,144)
                    p.setClipPath(cover)
                    p.setOpacity(min(1,lid*4))
                if dx or dy:
                    p.drawImage(0,0,photo)
                    p.setClipPath(opening,Qt.IntersectClip)
                    iris.draw(p,x=dx,y=dy)
                else:
                    p.drawImage(0,0,original)
                p.restore()
            if lid < .88:
                p.setOpacity(min(1,(.88-lid)*4))
                if i:
                    p.translate(200,0)
                    p.scale(-1,1)
                p.translate(0,-54*lid-30*lid**5)
                p.fillPath(self.lash,QColor('#361e13'))
            p.restore()
        if surprise > 0:
            p.save()
            p.setOpacity(p.opacity()*surprise)
            p.drawImage(423, 574, self.mouth_skin)
            p.translate(513, 614)
            p.scale(.8+.2*surprise, .4+.6*surprise)
            p.drawImage(-54, -40, self.open_mouth)
            p.restore()

    def sculpt(self,p,seat,drop,sway,lift,step,spread,relax,raise_arm,flick,side,walking):
        # Each half runs from the collar around the arm to the instep. Join
        # both halves before shading so no internal edge crosses a joint.
        halves, limbs = [], []
        width = 1+.07*seat+.0006*drop
        height = 1-.00085*drop
        for sign in (-1,1):
            kick = sign*step
            high = raise_arm if sign==1 else 0
            upper = 42-16*relax+29*spread+kick*6
            lower = -14+15*relax+68*spread-kick*8
            upper += (77-upper)*high
            lower += (153-lower)*high+flick*max(0,sign)
            bend = max(-90,min(120,2*round((lower-upper)/2)))
            arm = QTransform().translate(134*width,573+137*height-13*max(0,(upper-42)/40))
            arm.rotate(-upper-.55*(lower-upper-bend))
            # The centre of the sole stays at 1272 in world coordinates.
            sole = 1306-drop-60*max(0,kick)-9*abs(kick)
            if walking and kick<=0:
                sole += lift
            foot = QTransform().translate(108+35*seat+side*step*19-sign*sway,sole)
            foot.scale(1,1-.25*seat)
            foot.rotate(-kick*10*sign)
            limbs.append((sign,arm,bend,foot))

            half = QPainterPath(QPointF(0,500))
            half.lineTo(56,500)
            half.cubicTo(54,581,56,597,89,612)
            half.cubicTo(QPointF(150,640),arm.map(QPointF(47,24)),arm.map(QPointF(47,106)))
            half.lineTo(arm.map(QPointF(-47,106)))
            # Keep the inner return inside the arm even at the seated angle.
            reach = max(0,min(1,(upper-35)/36))
            half.cubicTo(arm.map(QPointF(-47,59)),QPointF((162+37*reach)*width,743),
                         QPointF(207*width,573+296*height))
            # Curve directly into the moving calf, matching its tangent.
            half.cubicTo(QPointF(218*width,573+419*height),
                         foot.map(QPointF(73,-211)),foot.map(QPointF(73,-108)))
            half.lineTo(foot.map(QPointF(70,-49)))
            half.lineTo(foot.map(QPointF(-70,-49)))
            half.lineTo(foot.map(QPointF(-73,-108)))
            crotch = 573+551*height-28*step**2
            mid = -sign*sway
            inner = min(32,24+side*step*14+seat*12)
            half.cubicTo(foot.map(QPointF(-73,-160)),QPointF(mid+inner,crotch),
                         QPointF(mid,crotch))
            halves.append(QTransform().translate(571,0).scale(sign,1).map(half))

        skin = halves[0]
        skin.connectPath(halves[1].toReversed())
        skin.closeSubpath()
        skin.setFillRule(Qt.WindingFill)
        p.fillPath(skin,self.skin)
        p.save()
        p.setClipPath(skin,Qt.IntersectClip)
        p.fillRect(240,490,670,215,self.neck)
        p.translate(571,573)
        p.scale(width,height)
        p.drawImage(-211,27,self.belly)
        p.restore()
        for sign,arm,bend,foot in limbs:
            for transform,origin,image in ((foot,QPointF(-89,-272),self.leg),
                                           (arm,*self.arms[bend])):
                p.save()
                p.translate(571,0)
                p.scale(sign,1)
                p.setTransform(transform,True)
                p.drawImage(origin,image)
                p.restore()

    def sparkle(self,p,t):
        p.setPen(Qt.NoPen)
        for i in range(22):
            u = (t-605-(i*127)%480)/1360
            if not 0<u<1:
                continue
            a = i*2.4
            r = 1-(1-u)**3
            x = 290+cos(a)*(118+140*r)
            y = 320+sin(a)*(158+129*r)+118*u*u
            p.setOpacity(min(1,u*6,(1-u)*4))
            if i%3==0:
                size = (12+i%5*4)*(.72+.28*sin(13*u+i))*32/29
                tile = self.tiles[4,round(1.8*sin(5*u+i))%12]
                p.drawImage(QRectF(x-size,y-size,2*size,2*size),tile)
            else:
                tile = self.tiles[i%4,round((i*55+u*300)/15)%12]
                p.drawImage(QPointF(x-32,y-32),tile)

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None,walk_time=None):
        side = direction or 1
        dx,dy = look
        left = right = blink
        lift = step = sway = rest = surprise = tilt = raise_arm = flick = 0
        spread = relax = nod = 0
        press = 6*sin(now/565)
        angle = 1.1*sin(now/846)
        def track(*keys):
            return curve(keys,t)

        if action=='sit':
            seat = max(seat,track(0,0,440,1))
        elif action=='doze':
            seat = 1
            left = right = 0
            angle += 6
            nod = 31
            press += 11+7*sin(t/630)
        elif action=='nap':
            rest = track(0,0,1050,1,4750,1,5600,0)
            seat += (1-seat)*rest
            left = right = blink*track(0,1,400,1,760,0,4950,0,5420,1)
            angle += 6*rest
            nod = 31*rest
            press += rest*(11+7*sin(t/630))
        elif action=='walk':
            stride = track(0,0,180,1,1870,1,2070,0)
            phase = (t if walk_time is None else walk_time)*pi/STEP_MS
            step = stride*sin(phase)
            sway = 18*side*stride+9*step
            lift = 14*step**2
            angle += 2*step
            relax = .62*stride
        elif action in ('carry','bounce'):
            surprise = 1 if action=='carry' else .55
            step = sin(t/61)*surprise
            sway = 18*sin(t/124)
            spread = 1+.21*sin(t/56)
            angle += 4*sin(t/124)
            lift = 46+7*sin(t/79)
            press += -12 if action=='carry' else 46*cos(t/64)
        elif action=='land':
            press += track(0,-12,102,65,244,-17,345,5,420,0)
            lift = track(0,36,90,0,211,10,301,0)
            spread = track(0,.8,420,0)
        elif action in ('pat','nuzzle','tilt','protest','tickle','nod'):
            duration = dict(pat=1050,nod=1320,tickle=1300).get(action,1650)
            u = track(0,0,310,1,duration-340,1,duration,0)
            if action=='nod':
                nod = u*(16-16*cos(t*pi/304))
                dy += nod/5
            elif action=='protest':
                sway = 28*u*sin(t/69)
                angle += 6*u*sin(t/69)
                surprise = .7*u
            elif action=='tickle':
                angle += 5*u*sin(t/61)
                press += 22*u*sin(t/51)
                left = right = blink*(1-u)
                spread = u*(.6+.2*sin(t/52))
            else:
                tilt = dict(pat=6,nuzzle=10*sin(t/167),tilt=14)[action]*u
                if action!='tilt':
                    nod = 17*u
                    left = right = blink*(1-.56*u)
        elif action=='glance':
            scan = track(0,0,290,-1,705,-1,1000,1,1540,1,1900,0)
            dx = 10*scan
            angle = 3.6*scan
            sway = 17*scan
        elif action=='stretch':
            u = track(0,0,350,-.22,980,1,1580,1,2240,0)
            spread = 1.65*u
            press -= 41*u
            nod = -9*u
        elif action=='wave':
            raise_arm = track(0,0,425,1,1280,1,1650,0)
            flick = 19*sin(t/80)*raise_arm
            tilt = -6*raise_arm
        elif action=='boss_spin':
            press += track(0,0,267,52,417,-20,640,0,768,27,944,0)
            lift = track(267,0,503,80,742,0)
            raise_arm = track(225,0,649,1,1850,1,2440,0)
            flick = raise_arm*(-19+7*sin(t/112))
            tilt = track(0,0,268,5,680,-10,1480,-7,2080,2,2500,0)
            sway = -25*raise_arm
            wink = track(760,0,900,1,1410,1,1570,0)
            left = blink+(1-blink)*raise_arm
            right = left*(1-wink)
            dx *= 1-raise_arm
            dy *= 1-raise_arm

        drop = seat*114+press
        relax = max(relax,seat)
        pose = (seat,drop,angle+tilt,nod,sway,lift,step,spread,relax,
                raise_arm,flick,left,right,dx,dy,surprise,rest)
        if previous and len(previous)==len(pose) and t<100:
            u = track(0,0,100,1)
            pose = tuple(a+(b-a)*u for a,b in zip(previous,pose))
        (seat,drop,angle,nod,sway,lift,step,spread,relax,
         raise_arm,flick,left,right,dx,dy,surprise,rest) = pose
        p.save()
        p.setRenderHints(HINTS)
        p.translate(290,715)
        p.scale(.519,.519)
        p.translate(-571,-1272-lift)
        p.save()
        p.translate(sway,drop-34)
        self.sculpt(p,seat,drop,sway,lift,step,spread,relax,raise_arm,flick,side,action=='walk')
        p.translate(571,566+nod)
        p.rotate(angle)
        p.scale(.88,.88)
        p.translate(-512,-695)
        self.face(p,(left,right),dx,dy,surprise)
        p.restore()
        if rest:
            p.setPen(QColor('#bc904e'))
            p.setFont(QFont('Segoe UI',36,QFont.Bold))
            for i in range(3):
                u = (t/2350+i/3)%1
                p.setOpacity(rest*sin(pi*u))
                p.drawText(QPointF(850+178*u,630-178*u),'z')
        p.restore()
        if action=='boss_spin':
            p.save()
            p.setRenderHints(HINTS)
            self.sparkle(p,t)
            p.restore()
        return pose
