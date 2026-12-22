"""Milk egg. Local coordinates are pixels in the original studio portrait."""
from math import sin, cos, pi, radians
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QPainter, QImage, QPen, QColor, QRadialGradient,
                           QLinearGradient, QTransform, QFont)
if __package__:
    from .art import ASSETS, STEP_MS, curve, path
else:
    from art import ASSETS, STEP_MS, curve, path

HINTS = QPainter.Antialiasing | QPainter.SmoothPixmapTransform
SCALE = .555
BASE = 1068
CENTER = 606


def blank(w, h):
    image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    return image


def glow(radius, color):
    image = blank(radius*2, radius*2)
    g = QRadialGradient(radius, radius, radius)
    g.setColorAt(0, QColor(color))
    g.setColorAt(1, Qt.transparent)
    with QPainter(image) as p:
        p.fillRect(image.rect(), g)
    return image


def feature(shell, photo, x, y, w, h):
    """Feather the original detail and interpolate shell from two clean strips."""
    rect = QRectF(x-w, y-h, 2*w, 2*h).toRect()
    detail = photo.copy(rect)
    fill = blank(2*w, 2*h)
    with QPainter(fill) as p:
        for i in range(2*w):
            g = QLinearGradient(0, 0, 0, 2*h)
            for stop in (0, 1):
                g.setColorAt(stop, shell.pixelColor(x-w+i, y-h+2*h*stop))
            p.fillRect(i, 0, 1, 2*h, g)
    for image in (detail, fill):
        with QPainter(image) as p:
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            p.scale(w, h)
            g = QRadialGradient(1, 1, 1)
            g.setColorAt(.79, Qt.white)
            g.setColorAt(1, Qt.transparent)
            p.fillRect(0, 0, 2, 2, g)
    with QPainter(shell) as p:
        p.drawImage(rect.topLeft(), fill)
    return detail


class MilkEggArtwork:
    def __init__(self):
        photo = QImage(str(ASSETS/'milk-egg-front-v1.png'))
        if (photo.width(), photo.height()) != (1209, 1180):
            raise ValueError('Expected the 1209 x 1180 milk egg portrait')
        # Trace just inside the white matte. The contact shadow below the rim
        # is excluded. Reuse the lower arc to solve ground contact on rotation.
        outline = path('M 607 115 C 456 115 332 253 263 390 '
                       'C 216 482 189 595 189 689 '
                       'C 189 853 259 975 399 1045 '
                       'C 439 1064 520 1068 606 1068 '
                       'C 705 1068 773 1063 816 1044 '
                       'C 953 975 1023 851 1023 689 '
                       'C 1023 581 995 479 948 390 '
                       'C 875 247 756 115 607 115 Z')
        self.rim = [(pt.x()-CENTER, pt.y()-BASE) for pt in outline.toFillPolygon()
                    if pt.y() > 780]
        shell = blank(1209, 1180)
        with QPainter(shell) as p:
            p.setRenderHints(HINTS)
            p.setClipPath(outline)
            p.drawImage(0, 0, photo)
        self.portrait = shell.copy(184, 110, 844, 960)
        self.eyes = []
        for x, pupil_x in ((472, 467), (741, 743)):
            eye = feature(shell, photo, x, 300, 73, 73)
            # Keep the specular reflections stationary while the pupil tracks.
            pupil = blank(56, 60)
            for j in range(60):
                for i in range(56):
                    c = photo.pixelColor(pupil_x+i-28, 273+j)
                    alpha = max(0, min(255, (86-c.green())*3.5))
                    pupil.setPixelColor(i, j, QColor(2, 5, 2, round(alpha)))
            with QPainter(eye) as p:
                p.setRenderHints(HINTS)
                iris = QLinearGradient(0, 47, 0, 105)
                iris.setColorAt(0, eye.pixelColor(73, 43))
                iris.setColorAt(1, eye.pixelColor(73, 107))
                p.setBrush(iris)
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(73+pupil_x-x, 76), 26, 29)
            self.eyes.append((eye, pupil, pupil_x-x))
        self.beak = feature(shell, photo, 603, 384, 119, 42)
        self.shell = shell.copy(184, 110, 844, 960)
        self.blush = glow(89, '#caff7967')
        self.halo = glow(68, '#bfffcb44')
        self.star = path('M 0 -25 Q 3 -3 19 0 Q 3 3 0 25 Q -3 3 -19 0 Q -3 -3 0 -25 Z')
        self.heart = path('M 0 21 C -48 -9 -17 -36 0 -15 C 17 -36 48 -9 0 21 Z')
        self.lip = path('M -77 0 Q 0 30 77 0 C 53 85 -53 85 -77 0 Z')
        self.tongue = path('M -39 47 Q 0 25 39 47 Q 0 72 -39 47 Z')
        self.gape = QLinearGradient(0, 0, 0, 65)
        self.gape.setColorAt(0, QColor('#451c13'))
        self.gape.setColorAt(1, QColor('#a44429'))
        self.lids = [path('M -43 7 Q 0 -47 43 7'), path('M -43 -5 Q 0 29 43 -5')]
        self.brow = path('M -42 -9 Q -14 -11 29 10')
        self.dream = blank(64, 64)
        with QPainter(self.dream) as p:
            p.setFont(QFont('Segoe UI', 34, QFont.Bold))
            p.setPen(QColor('#6878a9'))
            p.drawText(self.dream.rect(), Qt.AlignCenter, 'z')

    def face(self, p, turn, lid, dx, dy, smile, mouth, blush):
        # Project the eyes around the narrower upper cross section.
        yaw = turn*.44
        for side, (eye, pupil, px) in zip((-1, 1), self.eyes):
            p.save()
            p.translate(606.5+134.5*side*cos(yaw)+238*sin(yaw), 300+10*side*turn)
            p.scale(cos(yaw)-side*.28*turn, 1)
            if blush > 0:
                p.save()
                p.setOpacity(blush)
                p.scale(.88, .48)
                p.drawImage(side*28-89, 188-89, self.blush)
                p.restore()
            if lid > .015:
                p.save()
                p.translate(.12*dx, .12*dy*lid)
                p.scale(1, lid)
                p.drawImage(-73, -73, eye)
                p.drawImage(QPointF(px-28+dx, -27+dy), pupil)
                p.restore()
            if lid < .32:
                p.save()
                p.setOpacity(1-lid/.32)
                p.setPen(QPen(QColor('#51341d'), 10, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(self.lids[smile < .4])
                p.restore()
            if blush < 0:
                p.scale(-side, 1)
                p.translate(0, -68)
                p.setOpacity(-blush)
                p.setPen(QPen(QColor('#854c21'), 9, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(self.brow)
            p.restore()
        p.save()
        p.translate(603+321*sin(yaw), 384)
        p.scale(cos(yaw)*(1-.58*max(0, -blush)), 1)
        if mouth < 0:
            p.setOpacity(1+mouth)
        p.drawImage(-119, -42, self.beak)
        p.setPen(Qt.NoPen)
        p.setBrush(self.gape)
        if mouth > 0:
            p.translate(0, -3)
            p.scale(1, mouth)
            p.drawPath(self.lip)
            p.setBrush(QColor('#f58d78'))
            p.drawPath(self.tongue)
        elif mouth < 0:
            p.setOpacity(-mouth)
            p.drawEllipse(QPointF(0, 12), 27, 32)
        p.restore()

    def render(self, p, action, t, now, seat, look, direction, blink, previous=None, walk_time=None):
        side = direction or 1
        pulse = (1-cos(now*pi/1800))*.5
        angle = 1.6*sin(now/820)
        lift = turn = smile = mouth = blush = hanging = 0
        dx, dy = look
        lid = blink
        squash = -.014*pulse
        if action == 'sit':
            seat += (1-seat)*curve((0,0,500,1), t)
        if action == 'nap':
            rest = curve((0,0,1450,1,4770,1,5600,0), t)
            angle += (18*side-angle)*rest
            seat += (1-seat)*rest
            squash += .022*rest*sin(t/540)
            lid *= 1-rest
        elif action == 'walk':
            u = curve((0,0,245,1,1825,1,2070,0), t)
            phase = (t if walk_time is None else walk_time)*pi/STEP_MS
            turn = side*u
            angle += turn*(4+10*sin(phase))
            lift = 38*u*sin(phase)**2
            squash += .053*u*cos(2*phase)
        elif action in ('carry', 'bounce'):
            hanging = 1 if action == 'carry' else .24
            lift = 55+6*sin(t/77)
            angle = 7*sin(t/63)+2*sin(t/31)
            squash = -.059*hanging+.015*sin(t/42)
            dx, dy = 6*sin(t/88), -6
            lid *= curve((0,1,285,1,352,0,431,1,510,0,608,1), t%1180)
            mouth = -1
        elif action in ('pat', 'nuzzle', 'tickle'):
            end = {'pat':1050, 'nuzzle':1650, 'tickle':1300}[action]
            smile = curve((0,0,170,1,end-280,1,end,0), t)
            lid *= 1-smile
            blush = smile
            if action == 'tickle':
                angle += 6*smile*sin(t/46)
                squash += smile*(.025+.05*sin(t/29))
                mouth = smile*(.83+.16*cos(t/33))
            else:
                angle += side*smile*(10+(5 if action=='nuzzle' else 2)*sin(t/96))
                squash += curve((0,0,264,.084,516,-.021,730,.025,end,0), t)
        elif action == 'protest':
            blush = -curve((0,0,220,1,1340,1,1650,0), t)
            squash -= .049*blush
            lid *= 1+.23*blush
            angle += 4*blush*sin(t/80)
        elif action in ('wave', 'tilt'):
            u = curve((0,0,355,1,1250,1,1650,0), t)
            angle += side*u*(15 if action=='tilt' else 12*sin(t/109))
            if action == 'wave':
                smile = u
                lid *= 1-u
                mouth = .55*u
        elif action == 'nod':
            dip = curve((0,0,251,1,535,0,825,.76,1280,0), t)
            squash += .094*dip
            dy += 9*dip
            lid *= 1-dip
        elif action == 'glance':
            turn = curve((0,0,340,-.41,782,-.41,1120,.41,1545,.41,1900,0), t)
            dx = dx*(1-abs(turn)*2)+22*turn
        elif action == 'stretch':
            squash += curve((0,0,300,.072,980,-.091,1360,-.08,1930,.02,2240,0), t)
            lid *= curve((0,1,310,0,1440,0,1800,1), t)
        elif action == 'wobble_hatch':
            wobble = curve((0,0,205,1,2080,1,2400,0), t)
            angle = angle*(1-wobble)+curve((0,0,320,-26,790,22,1190,-16,1530,11,
                                          1795,-4,1970,0,2110,2,2400,0), t)
            squash += curve((0,0,300,.039,550,-.02,790,.034,1150,.022,1600,0,
                             1710,.122,1810,-.055,1970,0,2060,.108,2210,-.035,2400,0), t)
            lift = 84*max(0, 1-((t-1910)/150)**2)
        sx = 1+.77*squash+.084*seat-.028*min(0, blush)
        sy = 1-squash-.119*seat
        if action == 'land':
            sy = curve((0,1,98,.84,219,1.06,315,.967,420,1), t)
            sx = curve((0,1,98,1.14,219,.95,315,1.028,420,1), t)
        pose = (sx,sy,angle,lift,turn,lid,dx,dy,smile,mouth,blush,hanging)
        if previous and t < 95:
            u = curve((0,0,95,1), t)
            pose = tuple(a+(b-a)*u for a,b in zip(previous,pose))
            sx,sy,angle,lift,turn,lid,dx,dy,smile,mouth,blush,hanging = pose
        p.save()
        p.setRenderHints(HINTS)
        p.translate(-89, 0)
        p.save()
        a = radians(angle)
        # Solve the support height of the rotated shell instead of turning
        # about a fixed toe. Shift the pivot to the crown when picked up.
        offset = SCALE*max(x*sx*sin(a)+y*sy*cos(a) for x,y in self.rim)
        p.translate(379-(158+292*hanging)*sin(a), 715-lift-offset)
        p.rotate(angle)
        p.scale(SCALE*sx, SCALE*sy)
        # Concentrate compression near the crown during a pat.
        press = max(0, 1-sy-.119*seat) if action in ('pat','nuzzle') else 0
        if hanging or press:
            taper = .000105*hanging+.00067*press
            p.setTransform(QTransform(1,0,0, 0,1+953*taper,-taper, 0,0,1), True)
        p.translate(-CENTER, -BASE)
        if lid == 1 and not any((turn, dx, dy, smile, mouth, blush)):
            p.drawImage(184, 110, self.portrait)
        else:
            p.drawImage(184, 110, self.shell)
            self.face(p, turn, lid, dx, dy, smile, mouth, blush)
        p.restore()
        if action in ('pat','nuzzle'):
            p.setOpacity(smile)
            p.translate(379-side*182, 220+62*seat-66*smile-35*sin(t/310))
            p.setPen(QPen(Qt.white, 3))
            p.setBrush(QColor('#fa7084'))
            p.drawPath(self.heart)
        elif action == 'nap':
            for i in range(3):
                u = (t/2500+i/3)%1
                p.setOpacity(rest*sin(pi*u)**2)
                size = 31+38*u
                p.drawImage(QRectF(349-side*(98+111*u), 278-210*u, size, size), self.dream)
        elif action == 'wobble_hatch':
            wobble = curve((0,0,205,1,2080,1,2400,0), t)
            for i in range(8):
                u = (i*.37+t/1620)%1
                k = sin(pi*u)
                p.save()
                p.translate(379+(-1)**i*(178+43*cos(i*3.7+t/470)), 468-392*u)
                p.scale(.43+.53*k, .43+.53*k)
                p.setOpacity(wobble*k)
                p.drawImage(-68, -68, self.halo)
                p.rotate(22*sin(i+t/300))
                p.setPen(QPen(QColor('#ffca51'), 2))
                p.setBrush(QColor('#fffdda'))
                p.drawPath(self.star)
                p.restore()
        p.restore()
        return pose
