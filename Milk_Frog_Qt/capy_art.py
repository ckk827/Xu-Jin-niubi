"""Milk dolphin. All joint coordinates are in the original 1024 px portrait."""
from math import sin, cos, pi, radians, hypot
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QBrush, QPolygonF, QTransform, QColor, QFont, QImage, QPainter, QPainterPath, QLinearGradient, QPen, QRadialGradient

if __package__:
    from .art import ASSETS, STEP_MS, curve, path
    from .dog_art import HINTS, Part, blank, gradient
else:
    from art import ASSETS, STEP_MS, curve, path
    from dog_art import HINTS, Part, blank, gradient


def wash(p, x, y, w, h, stops):
    p.save()
    p.translate(x, y)
    p.scale(w, h)
    g = QRadialGradient(0, 0, 1)
    for pos, color in stops:
        g.setColorAt(pos, QColor(color))
    p.fillRect(QRectF(-1, -1, 2, 2), g)
    p.restore()


def feather(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)


def blend(a, b, t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


def diffused(src):
    # Separate broad lighting from the fine grain of the portrait.
    small = src.scaled(256,256,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    return small.scaled(src.size(),Qt.IgnoreAspectRatio,Qt.SmoothTransformation)


def textured(src, soft, x, y, skin):
    # Transfer just the high-frequency detail from adjacent clay.
    grain = src.pixelColor(x,y).green()-soft.pixelColor(x,y).green()
    grain = max(-3,min(3,grain))
    return tuple(c+grain for c in skin[:3])+(255,)


def surprised(src, soft):
    # Follow the smile crease. Interpolate between adjacent columns on
    # each lip, then between lips, leaving the clay outside the seam intact.
    result = src.copy()
    seam = [(368,306),(383,305),(414,307),(432,306),(448,304),
            (458,302),(469,299),(478,297)]
    for (left,y0),(right,y1) in zip(seam,seam[1:]):
        for x in range(left,right):
            cy = y0+(y1-y0)*(x-left)/(right-left)
            top, bottom = round(cy)-9, round(cy)+6
            u = (x-left)/(right-left)
            upper = blend(soft.pixelColor(max(377,left),y0-9).getRgb(),
                          soft.pixelColor(right,y1-9).getRgb(),u)
            lower = blend(soft.pixelColor(max(377,left),y0+7).getRgb(),
                          soft.pixelColor(right,y1+7).getRgb(),u)
            for y in range(top+1,bottom):
                weight = feather(min(y-top,bottom-y)/4)*feather((478-x)/9)
                skin = blend(upper,lower,(y-cy+9)/16)
                skin = textured(src,soft,x+115,y,skin)
                result.setPixelColor(x,y,QColor(*blend(src.pixelColor(x,y).getRgb(),skin,weight)))
    with QPainter(result) as p:
        wash(p,397,306,11,9,[(0,'#492316'),(.7,'#723a17'),(1,'#00af6431')])
    return result


def eyelids(src, soft):
    # Sample above/below the near eye. At the far silhouette only the
    # cheek to the right is skin. Apply the outline after this repair.
    result = src.copy()
    for y in range(220,287):
        for x in range(368,504):
            if x < 400:
                weight = feather((395-x)/10)*feather(min(y-225,287-y)/5)
                skin = src.pixelColor(400-(x-368)//3,y).getRgb()
            else:
                radius = (((x-462)/31)**2+((y-254)/26)**2)**.5
                weight = feather((1.27-radius)/.27)
                skin = blend(soft.pixelColor(x,220).getRgb(),soft.pixelColor(x,286).getRgb(),
                             (y-220)/66)
                skin = textured(src,soft,x+92,y+65,skin)
            if weight:
                result.setPixelColor(x,y,QColor(*blend(src.pixelColor(x,y).getRgb(),skin,weight)))
    return result


def flank(p):
    # Continue the amber flank underneath the moving foreground flipper.
    patch = blank(180,300)
    with QPainter(patch) as q:
        q.translate(-520,-420)
        q.setClipPath(path('M546 483 Q550 435 615 451 Q643 466 644 521 '
                       'C654 557 672 560 669 633 Q673 711 640 697 '
                       'C596 670 590 559 546 483Z'), Qt.IntersectClip)
        q.fillRect(540,430,140,280,gradient(449,700,'#e5b958','#d9a147','#c78b36','#b67629','#c38937'))
        wash(q,677,545,70,185,[(0,'#dfba80'),(1,'#00d49c51')])
    # Soften the transition into the original baked contact shadow.
    p.drawImage(QRectF(520,420,180,300),patch.scaled(18,30,Qt.IgnoreAspectRatio,Qt.SmoothTransformation))
    wash(p,620,620,57,115,[(0,'#995e1d'),(1,'#00945a17')])


def far_fill(p):
    # The inside of this fin is occluded by the cream belly in the portrait.
    p.setClipPath(path('M365 490 C330 542 298 597 313 680 L381 680 381 490Z'),
                  Qt.IntersectClip)
    p.fillRect(300,480,92,210,gradient(490,680,'#e7b44c','#bb751e','#a65d14','#b6762a'))


def clay_strip(src, far):
    # Inner and outer safe texel centres on the visible front fin. The
    # opposite fin is mostly hidden, so borrow the same clay for both.
    rows = ((460,552,625),(490,562,631),(520,572,635),(550,582,646),
            (580,592,658),(610,602,662),(630,610,661),(650,620,661),
            (670,630,661),(680,640,659),(686,646,656))
    strip = blank(96,227)
    with QPainter(strip) as q:
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        for (y0,l0,r0),(y1,l1,r1) in zip(rows,rows[1:]):
            for y in range(y0,y1+1):
                t = (y-y0)/(y1-y0)
                l = l0+(l1-l0)*t
                r = r0+(r1-r0)*t
                q.drawImage(QRectF(0,y-460,96,1),src,QRectF(l,y,r-l,1))
        # Soft occlusion towards the underside, slightly deeper in back.
        shade = QLinearGradient(0,0,96,0)
        shade.setColorAt(0,QColor(105,58,18,14 if far else 0))
        shade.setColorAt(.45,QColor(105,58,18,20 if far else 5))
        shade.setColorAt(1,QColor(105,58,18,44 if far else 28))
        q.fillRect(strip.rect(),shade)
        wash(q,8,105,46,78,[(0,'#28724116' if far else '#17724116'),
                             (1,'#00724116')])
    # Reflect the sampling margin so bilinear filtering never wraps
    # across the fin at the silhouette or from fingertip to shoulder.
    padded = blank(192,454)
    with QPainter(padded) as q:
        for x in (0,1):
            for y in (0,1):
                q.drawImage(96*x,227*y,strip.mirrored(bool(x),bool(y)))
    return QBrush(padded)


def wrap_clay(q, brush, left, right):
    shape = QPainterPath(left[0])
    shape.cubicTo(*left[1:4])
    shape.cubicTo(*left[4:])
    shape.cubicTo(right[5],right[4],right[3])
    shape.cubicTo(right[2],right[1],right[0])
    shape.closeSubpath()
    # Only this original outline determines alpha, including at the tip.
    q.fillPath(shape,QColor('#dba95b'))
    q.save()
    q.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    q.setRenderHint(QPainter.Antialiasing,False)

    # Sample corresponding cubic sections. Accumulated midpoint distance
    # keeps the grain spacing even through the bend and contact squash.
    def section(points, i):
        j,t = (0,i/32) if i < 32 else (3,(i-32)/32)
        u = 1-t
        a,b,c,d = points[j:j+4]
        return a*(u**3)+b*(3*u*u*t)+c*(3*u*t*t)+d*(t**3)

    spans = [(section(right,i),section(left,i)) for i in range(65)]
    lengths = [0.]
    for (a,b),(c,d) in zip(spans,spans[1:]):
        delta = (c+d-a-b)*.5
        lengths.append(lengths[-1]+hypot(delta.x(),delta.y()))
    brush = QBrush(brush)
    for i,((a,b),(c,d)) in enumerate(zip(spans,spans[1:])):
        v = 226*lengths[i]/lengths[-1]
        dv = 226*(lengths[i+1]-lengths[i])/lengths[-1]
        across = (b-a+d-c)/192
        along = (c+d-a-b)/(2*dv)
        start = (a+b)*.5-across*48-along*v
        brush.setTransform(QTransform(across.x(),across.y(),along.x(),along.y(),
                                      start.x(),start.y()))
        # Extend past the antialiased matte. Adjacent bands share vertices.
        edge = (b-a)*.12
        tip = (d-c)*.12
        if i == 0:
            a,b = a-along*3,b-along*3
        if i == 63:
            c,d = c+along*4-(b-a),d+along*4+(b-a)
        band = QPainterPath()
        band.addPolygon(QPolygonF([a-edge,b+edge,d+tip,c-tip]))
        q.fillPath(band,brush)
    q.restore()


def pat_fin(brush, far, bend, hit):
    if far:
        outer = (360,484, 344,512, 303,561, 291,600, 274,653, 284,681, 297,679)
        inner = (383,477, 351,541, 324,579, 319,612, 314,645, 322,676, 297,679)
        curled = (360,484, 327,527, 281,561, 300,611, 314,648, 409,644, 431,619)
        inside = (392,477, 383,536, 344,551, 366,565, 388,579, 453,594, 431,619)
        pivot = QPointF(360,504)
    else:
        outer = (630,455, 637,521, 666,555, 665,606, 664,657, 672,697, 648,692)
        inner = (546,459, 552,502, 576,530, 590,586, 604,642, 626,688, 648,692)
        curled = (630,455, 644,510, 671,584, 625,619, 579,654, 486,643, 471,616)
        inside = (546,459, 551,511, 580,535, 551,551, 522,567, 456,589, 471,616)
        pivot = QPointF(589,485)
    def rail(start, end):
        points = []
        for i in range(7):
            j = i*2
            reach = (0,0,.12,.36,.65,1,1)[i]
            x,y = (a+(b-a)*bend for a,b in zip(start[j:j+2],end[j:j+2]))
            x += (1 if far else -1)*14*hit*reach
            y -= (1-hit)*bend*reach*51
            points.append(QPointF(x,y))
        return points
    left,right = rail(outer,curled),rail(inner,inside)
    origin = QPointF(260 if far else 430,440)
    tile = blank(210 if far else 260,270)
    with QPainter(tile) as q:
        q.setRenderHints(HINTS)
        q.translate(-origin)
        wrap_clay(q,brush,left,right)
        back = tile.copy() if far else None
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        # Limit the fade to the socket, including when the tip lifts inward.
        mask = QRadialGradient(382,480,94) if far else QLinearGradient(0,459,0,548)
        for pos,alpha in ((0,0),(.3,42),(.7,210),(1,255)):
            mask.setColorAt(pos,QColor(0,0,0,alpha))
        q.fillRect(tile.rect().translated(origin.toPoint()),mask)
    return origin-pivot,tile,back


class MilkCapyArtwork:
    def __init__(self):
        src = QImage(str(ASSETS/'milk-capy-front-v1.png'))
        if (src.width(),src.height()) != (1024,1024):
            raise ValueError('Expected the 1024 x 1024 milk dolphin portrait')
        # Trace just inside the mixed background pixels. Part antialiases the
        # new boundary in premultiplied alpha before any rotation or scaling.
        outline = ('M368 297 Q368 281 375 255 C393 206 435 190 477 190 '
                   'C551 190 585 237 608 313 C631 386 660 455 677 550 '
                   'C701 698 650 758 704 869 Q705 894 650 904 '
                   'C483 874 340 825 315 669 C302 569 366 491 386 424 '
                   'Q403 375 381 330 Q368 316 371 309 Q366 305 368 297Z')
        body = Part(src,outline,repair=flank)
        self.trunk = body
        self.pats = []
        for far in (True,False):
            brush = clay_strip(src,far)
            self.pats.append([pat_fin(brush,far,min(i/32,1),max(0,(i-32)/24))
                              for i in range(57)])
        self.pat_shadow = blank(168,64)
        with QPainter(self.pat_shadow) as p:
            wash(p,84,32,84,32,[(0,'#80562b0a'),(1,'#00562b0a')])
        self.head = Part(src,outline)
        # Overlap in an untextured part of the neck. The entire face stays rigid.
        split = 383-int(body.origin.y())
        self.head.image = self.head.image.copy(0,0,body.image.width(),split+2)
        body.image = body.image.copy(0,split,body.image.width(),body.image.height()-split)
        body.origin += QPointF(0,split)
        self.far = Part(src,'M359 485 Q321 542 307 563 C279 614 271 706 313 672 '
                            'Q347 629 374 506 Q378 480 359 485Z',(360,504),
                        repair=far_fill)
        self.dorsal = Part(src,'M636 465 C682 455 722 489 721 515 Q721 528 705 529 '
                               'Q689 529 675 551 L647 547Z',(656,500))
        self.fin = Part(src,'M548 478 C555 425 629 426 637 493 C630 536 670 547 665 619 '
                            'C662 659 673 714 637 686 C597 649 586 532 557 508 Q548 498 548 478Z',
                        (589,485),fade=(445,511))
        self.tail = Part(src,'M626 866 Q653 824 691 859 Q701 877 712 879 '
                             'C752 894 800 911 826 956 Q837 981 810 973 '
                             'C773 960 754 970 716 939 Q705 956 674 950 '
                             'C656 948 642 962 635 944 Q629 926 651 903 Q627 890 626 866Z',
                         (665,874),fade=(845,897))
        # Discard any remaining cool spill in the fin mattes.
        for part in (self.far,self.dorsal,self.tail,self.fin):
            img = part.image
            for y in range(img.height()):
                for x in range(img.width()):
                    c = img.pixelColor(x,y)
                    if c.alpha() and c.red()-c.blue()<44:
                        c.setAlpha(0)
                        img.setPixelColor(x,y,c)
        self.pupil = Part(src,'M455 258 C455 240 483 238 484 258 C484 278 455 278 455 258Z')
        self.open_head = self.head.image
        def head_crop(sheet):
            return Part(sheet,outline).image.copy(self.open_head.rect())
        soft = diffused(src)
        self.carry_head = head_crop(surprised(src,soft))
        self.closed = head_crop(eyelids(src,soft))
        self.lid_patch = self.closed.copy(368-int(self.head.origin.x()),
                                          220-int(self.head.origin.y()),136,67)
        with QPainter(self.closed) as p:
            p.translate(-self.head.origin)
            self.lid_lines(p,0)
        self.blinks = [self.blink_patch(i/32) for i in range(33)]
        self.sleep_z = blank(64,64)
        with QPainter(self.sleep_z) as p:
            p.setFont(QFont('Segoe UI',24,QFont.Bold))
            p.setPen(QColor('#81b9c9'))
            p.drawText(QPointF(8,48),'z')
        self.tracking = self.open_head.copy()
        with QPainter(self.tracking) as p:
            p.translate(-self.head.origin)
            self.clear_pupil(p)
        self.socket = blank(100,100)
        with QPainter(self.socket) as p:
            wash(p,50,50,49,48,[(0,'#bb7b32'),(.4,'#ebba7a2e'),(1,'#00bc7833')])
        self.turn_frame = blank(580,760)
        self.bubble = blank(64,64)
        with QPainter(self.bubble) as p:
            wash(p,32,32,31,31,[(0,'#129eeaff'),(.68,'#296ad4ff'),(.92,'#a28de6ff'),
                                 (.96,'#dbdbffff'),(1,'#00ffffff')])
            wash(p,20,15,8,6,[(0,'#ffffffff'),(1,'#00ffffff')])

        self.spray = blank(72,114)
        with QPainter(self.spray) as p:
            p.setRenderHints(HINTS)
            p.setPen(Qt.NoPen)
            p.setBrush(gradient(0,112,'#c3e3ffff','#9971d6ff','#005fbbff'))
            p.drawPath(path('M6 110 Q35 99 38 50 C36 13 63 14 52 45 Q46 88 6 110Z'))
            p.drawImage(QRectF(49,2,16,16),self.bubble)
            p.drawImage(QRectF(13,37,16,23),self.bubble)
            wash(p,47,32,4,8,[(0,'#ffffffff'),(1,'#00ffffff')])

    @staticmethod
    def clear_pupil(p):
        wash(p,469,258,17,17,[(0,'#929363'),(.89,'#77764c'),(1,'#0077764c')])

    def face(self,p,lid,dx,dy,hang):
        origin = self.head.origin
        tracking = (dx or dy) and lid>.04
        if lid<=.04 and not hang:
            p.drawImage(origin,self.closed)
            return
        elif hang:
            p.drawImage(origin,self.carry_head)
            if tracking:
                self.clear_pupil(p)
        else:
            p.drawImage(origin,self.tracking if tracking else self.open_head)
        if tracking:
            self.pupil.draw(p,x=max(-10,min(4,dx)),y=max(-6,min(3,dy)))
        if lid>=1:
            return

        # Soften both moving lid edges across five source pixels.
        p.drawImage(368,220,self.blinks[round(lid*32)])

    def blink_patch(self,lid):
        patch = QImage(self.lid_patch)
        if lid>.04:
            opening = 34*lid
            mask = QLinearGradient(0,34-opening-3,0,34+opening+3)
            edge = min(.5,5/(2*opening+6))
            for pos,color in ((0,Qt.black),(edge,Qt.transparent),
                              (1-edge,Qt.transparent),(1,Qt.black)):
                mask.setColorAt(pos,color)
            with QPainter(patch) as q:
                q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                q.fillRect(patch.rect(),mask)
        with QPainter(patch) as p:
            p.translate(-368,-220)
            self.lid_lines(p,lid)
        return patch

    @staticmethod
    def lid_lines(p,lid):
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(1-lid**3)
        p.setPen(QPen(QColor('#835123'),3.4,Qt.SolidLine,Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.translate(462,253-34*lid)
        p.drawPath(path('M-24 0 Q0 12 24 0'))
        p.translate(-80,5+6*lid)
        p.scale(.3,1)
        p.drawPath(path('M-24 0 Q0 12 24 0'))

    def water(self,p,t):
        base = p.worldTransform()
        for start in (440,1020,1450):
            u = (t-start)/825
            if 0<u<1:
                p.setOpacity(.92*sin(pi*u)**.65)
                for i in range(6):
                    side = (-1)**i
                    x = 290+side*(120+u*(55+7*i))
                    y = 665-4*u*(1-u)*(96+44*((i*5)%6))
                    p.setWorldTransform(base)
                    p.translate(x,y)
                    p.scale(side,1)
                    p.rotate(7+89*u)
                    p.drawImage(-36,-57,self.spray)
        p.setWorldTransform(base)
        for i in range(10):
            u = (t-385-i*69)/1040
            if 0<u<1:
                r = 7+(i*17)%19
                x = 290+(-1)**i*(165+39*sin(i*3.7+5*u)+i*4)
                y = 675-u*(300+i%5*68)
                p.setOpacity(sin(pi*u)**.65)
                p.drawImage(QRectF(x-r,y-r,2*r,2*r),self.bubble)

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None,walk_time=None):
        dx,dy = look
        lid = blink
        side = direction or 1
        pat = contact = 0
        lift = shift = angle = press = rest = hang = 0
        fin = 3*sin(now/514)
        far = -2*sin(now/490)
        tail = 4*sin(now/620)
        mirror = action in ('walk', 'yard') and side>0
        if mirror:
            dx = -dx
        if action=='sit':
            seat = max(seat,curve((0,0,500,1),t))
        elif action in ('nap', 'doze'):
            rest = curve((0,0,1150,1,4750,1,5600,0),t)
            if action == 'doze':
                rest, lid = 1, 0
            seat += (1-seat)*rest
            lid *= curve((0,1,395,1,760,0,5000,0,5450,1),t)
            press += rest*(.12+.019*sin(t/610))
            angle -= 18*rest
            fin += 14*rest
            far -= 12*rest
        elif action=='walk':
            u = curve((0,0,185,1,1850,1,2070,0),t)
            phase = (t if walk_time is None else walk_time)*pi/STEP_MS
            angle = u*(-14+5*sin(phase))
            lift = u*(31+17*sin(phase-.6))
            fin -= u*(24+20*cos(phase))
            far += u*(15+12*cos(phase-.5))
            tail += 23*u*sin(phase-1)
        elif action in ('carry','bounce'):
            hang = 1 if action=='carry' else 0
            lift = 34+6*sin(t/90)
            angle = 5*sin(t/144)
            fin -= 19+24*sin(t/62)
            far += 16-19*sin(t/62)
            tail += 22*cos(t/62)
            if action=='bounce':
                # Leave room for the outer impact transform in Frog.paintEvent.
                shift = -6
                press = .18*cos(t/85)**4
        elif action=='land':
            press = curve((0,0,98,.17,214,-.046,318,.027,420,0),t)
        elif action=='glance':
            gaze = curve((0,0,310,-1,745,-1,1090,1,1510,1,1900,0),t)
            dx = dx*(1-abs(gaze))+10*gaze
            angle = 3.4*gaze
        elif action=='nod':
            u = curve((0,0,260,1,520,0,840,.81,1320,0),t)
            angle = -6*u
            press = .068*u
            lid *= 1-.56*u
        elif action=='stretch':
            u = curve((0,0,330,-.36,930,1,1550,1,2240,0),t)
            press = -.075*u
            fin -= 47*u
            far += 28*u
        elif action in ('pat','nuzzle','tilt','wave','tickle','protest'):
            end = {'pat':1050,'tickle':1300}.get(action,1650)
            u = curve((0,0,295,1,end-310,1,end,0),t)
            if action=='wave':
                fin -= u*(86+18*sin(t/109))
                angle = -5*u
            elif action=='tickle':
                # Four beats. Keep both flippers anchored at the shoulders while patting the belly.
                pat = curve((0,0,154,1,1135,1,1300,0),t)
                beat = (t-140)%280 if 140 <= t < 1260 else 0
                contact = curve((0,0,65,1,85,1,184,0),beat)
                press = curve((0,0,45,0,72,.032,142,-.014,209,.004,258,0),beat)
            elif action=='protest':
                shift = 12*u*sin(t/88)
                angle = -shift*.31
                far += 25*u
                fin -= 32*u
                dx = -7*u
            else:
                angle = side*u*(11 if action=='tilt' else 6+3*sin(t/164))
                if action!='tilt':
                    press = .055*u
                    lid *= 1-.45*u
                if action=='nuzzle':
                    shift = side*u*(22+12*sin(t/127))
        elif action=='splash_wave':
            u = curve((0,0,370,-.31,949,1,1490,.72,1980,0),t)
            kick = curve((0,0,760,-1,1020,1,1260,-1,1450,1,1740,-.36,2050,0),t)
            press = curve((0,0,350,.14,705,0,1650,0,1910,.112,2110,-.025,2400,0),t)
            angle = -27*u
            lift = max(0,u)*114
            shift = curve((0,0,490,12,1620,-5,2400,0),t)
            tail += 32*kick
            fin -= 50*u+16*kick
            far += 28*u
            lid *= curve((0,1,1125,1,1200,0,1300,1),t)

        angle += 6*seat
        fin -= 22*seat
        far += 18*seat
        sy = 1-.30*seat-press+.009*sin(now/546)
        bouncing = action=="bounce"
        pose = (angle,lift,shift,sy,fin,far,tail,lid,dx,dy,hang,rest,mirror,pat,contact,bouncing)
        if previous and len(previous)==len(pose) and t<95:
            u = curve((0,0,95,1),t)
            pose = tuple(a+(b-a)*u for a,b in zip(previous,pose))
            angle,lift,shift,sy,fin,far,tail,lid,dx,dy,hang,rest,mirror,pat,contact,bouncing = pose

        # Rotate around the abdomen. Keep the flukes grounded during rest.
        a,b = radians(angle),radians(angle+tail)
        bottom = (153*sin(a)+(491*sy-240)*cos(a)
                  +max(155*sin(b)+100*cos(b),-27*sin(b)+79*cos(b)))
        floor = 715-lift
        reach = feather((-angle-14)/12)
        scale = .72-.105*reach-.075*bouncing
        center = floor-scale*bottom - pat*press*491*scale
        center = max(366*cos(a)+30*sin(a),center)
        if lift>0:
            center = max(366*cos(a)+30*sin(a),center-min(1,lift/27)*max(0,center-434+lift))
        # Blend complete silhouettes only during a change of direction.
        if 0 < mirror < 1:
            target = p
            self.turn_frame.fill(Qt.transparent)
            p = QPainter(self.turn_frame)
        p.save()
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        # Artwork dispatches this rig before the frog's -89 translation.
        # Compensate for the horizontal reach of the rotated flukes.
        offset = shift-48+40*min(0,sin(a))+17*reach
        p.translate(290+(-offset if mirror==1 else offset),center)
        p.scale(-scale if mirror==1 else scale,scale)
        p.rotate(angle)
        p.translate(-512,-623)
        p.save()
        p.translate(512,383)
        p.scale(1,sy)
        p.translate(-512,-383)
        self.dorsal.draw(p,4*sin(now/780)+tail*.15)
        morph = feather(pat/.21)
        bend = max(0,(pat-.21)/.79)
        index = round(32*bend+24*contact*bend)
        opacity = p.opacity()
        if morph < 1:
            p.setOpacity(opacity*(1-feather(2*morph-1)))
            self.far.draw(p,far)
            p.setOpacity(opacity)
        if pat:
            # Keep the outer shoulder opaque behind the silhouette. Only
            # the portion crossing onto the belly needs a feathered root.
            origin,_,back = self.pats[0][index]
            p.save()
            p.setOpacity(opacity*feather(2*morph))
            p.translate(self.far.pivot)
            p.rotate(far*(1-bend))
            p.drawImage(origin,back)
            p.restore()
        self.trunk.draw(p)
        p.save()
        p.translate(665,874)
        p.scale(1,1/sy)
        p.translate(-665,-874)
        self.tail.draw(p,tail)
        p.drawImage(QRectF(637,846,56,56),self.socket)
        p.restore()
        if morph < 1:
            p.setOpacity(opacity*(1-feather(2*morph-1)))
            self.fin.draw(p,fin)
            p.setOpacity(opacity)
        if pat:
            p.save()
            p.setOpacity(opacity*bend*(.26+.74*contact))
            for x in (385,536):
                p.drawImage(QPointF(x-84,608-34*(1-contact)),self.pat_shadow)
            p.setOpacity(opacity*morph)
            for frames,part,rotation in zip(self.pats,(self.far,self.fin),(far,fin)):
                p.save()
                p.translate(part.pivot)
                p.rotate(rotation*(1-bend))
                origin,image,_ = frames[index]
                p.drawImage(origin,image)
                p.restore()
            p.restore()
        p.restore()
        self.face(p,lid,dx,dy,action=='carry')
        p.restore()
        if 0 < mirror < 1:
            p.end()
            p = target
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            opacity = p.opacity()
            p.setOpacity((1-mirror)*opacity)
            p.drawImage(0,0,self.turn_frame)
            p.translate(580,0)
            p.scale(-1,1)
            p.setOpacity(mirror*opacity)
            p.drawImage(0,0,self.turn_frame)
            p.restore()
        if rest or action=='splash_wave':
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            if rest:
                for i in range(3):
                    u = (t/2700+i/3)%1
                    p.setOpacity(rest*sin(pi*u)**.6)
                    p.drawImage(QPointF(179-91*u,216-113*u),self.sleep_z)
            if action=='splash_wave':
                self.water(p,t)
            p.restore()
        return pose

