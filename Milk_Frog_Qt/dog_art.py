"""Milk dog rig. Joint coordinates are pixels on the original 1344 x 756 sheet."""
from math import sin, cos, pi

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import (QColor, QFont, QImage, QPainter, QLinearGradient,
                           QRadialGradient, QPen)

if __package__:
    from .art import ASSETS, Artwork, STEP_MS, TRACKS, curve, path
else:
    from art import ASSETS, Artwork, STEP_MS, TRACKS, curve, path


HINTS = QPainter.Antialiasing | QPainter.SmoothPixmapTransform


def blank(w, h):
    image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    return image


class Part:
    """Antialiased matte, cropped with transparent sampling margin."""
    def __init__(self, sheet, outline, pivot=(0, 0), fade=None, repair=None):
        mask = path(outline)
        rect = mask.boundingRect().toAlignedRect().adjusted(-2,-2,2,2)
        self.pivot = QPointF(*pivot)
        self.origin = QPointF(rect.topLeft()) - self.pivot
        self.image = blank(rect.width(), rect.height())
        with QPainter(self.image) as p:
            p.setRenderHints(HINTS)
            p.translate(-rect.topLeft())
            p.setClipPath(mask)
            p.drawImage(0,0,sheet)
            if repair:
                repair(p)
            if fade:
                p.setClipping(False)
                p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                g = QLinearGradient(0,fade[0],0,fade[1])
                g.setColorAt(0,Qt.transparent)
                g.setColorAt(1,Qt.black)
                p.fillRect(rect,g)

    def draw(self,p,angle=0,sy=1,x=0,y=0,sx=1):
        p.save()
        p.translate(self.pivot.x()+x,self.pivot.y()+y)
        p.rotate(angle)
        p.scale(sx,sy)
        p.drawImage(self.origin,self.image)
        p.restore()


def gradient(y, end, *colors):
    g = QLinearGradient(0,y,0,end)
    for i,c in enumerate(colors):
        g.setColorAt(i/(len(colors)-1),QColor(c))
    return g


class MilkDogArtwork:
    def __init__(self):
        sheet = QImage(str(ASSETS/'milk-dog-turnaround-v1.png'))
        if (sheet.width(),sheet.height()) != (1344,756):
            raise ValueError('需要原尺寸奶狗三视图 milk-dog-turnaround-v1.png')
        # Rebuild the muzzle before extracting either torso. Retain the
        # column-wise lighting and feather into the untouched clay.
        for x in range(191,280):
            for y in range(307,336):
                u = (y-307)/29
                a = curve((0,0,7,1),min(x-191,279-x,y-307,336-y))
                top,bot,src = (sheet.pixelColor(x,r).getRgb() for r in (306,336,y))
                sheet.setPixelColor(x,y,QColor(*(round(c+a*(l+(h-l)*u-c))
                    for l,h,c in zip(top[:3],bot,src))))
        def cut(*args):
            return Part(sheet,*args)

        # Overlap the hinges under the skull and rump. The outer contours
        # follow the inner edge of the white matte, excluding floor shadows.
        self.ears = (
            cut('M205 204 Q182 167 164 176 L114 205 Q98 213 105 234 Q115 279 129 269 Q141 264 149 243 L155 244 Q165 212 195 201 Z',(183,213)),
            cut('M271 204 Q291 169 307 176 Q322 179 362 206 Q376 214 368 239 Q358 279 344 269 Q334 264 325 243 L320 244 Q309 212 280 201 Z',(292,213)))
        # Fill the underside of the ear folds that become exposed in flight.
        for i,ear in enumerate(self.ears):
            with QPainter(ear.image) as p:
                p.setRenderHints(HINTS)
                p.translate(-ear.origin-ear.pivot)
                if i:
                    p.translate(475,0)
                    p.scale(-1,1)
                p.setCompositionMode(QPainter.CompositionMode_DestinationOver)
                p.fillPath(path('M137 232 Q162 170 195 198 L205 211 L189 244 L149 242 Z'),
                           gradient(185,244,'#583317','#331a0c','#66401d'))
        self.tail = cut('M321 373 Q353 347 350 294 C351 274 373 290 375 323 Q375 372 344 395 Z',(339,376))
        def hidden_shin(p):
            # Mirror the unobstructed ankle and paw from the far right.
            p.save()
            p.translate(573,0)
            p.scale(-1,1)
            p.drawImage(0,0,sheet)
            p.restore()

        def rear_shin(p):
            # The original foreleg covers the inner calf. Continue the
            # exposed brown fur across it, stopping above the dark toes.
            for y in range(466,574):
                g = QLinearGradient(339,0,361,0)
                g.setColorAt(0,QColor('#835621'))
                g.setColorAt(1,sheet.pixelColor(361,max(505,y)))
                p.fillRect(338,y,23,1,g)

        self.rear = (
            cut('M200 506 Q215 482 232 510 L230 574 Q236 597 228 601 L203 601 Q188 598 201 575 Z',(207,513),None,hidden_shin),
            cut('M339 482 C361 454 381 471 373 530 Q369 554 372 575 Q385 598 370 601 L345 601 Q337 597 343 574 Z',(346,491),None,rear_shin))
        self.paws = (
            cut('M133 481 Q165 445 191 481 Q205 512 196 590 L196 610 Q195 628 182 627 Q151 630 135 627 Q121 614 142 590 Q139 546 133 481 Z',(165,491)),
            cut('M286 481 Q315 445 345 481 Q344 512 337 590 L338 601 Q346 625 331 627 Q310 629 284 627 Q271 624 282 595 Q282 520 286 481 Z',(315,491)))

        # Restore the hidden curved belly behind the front legs using
        # neighbouring columns of cream fur, with a soft underside shadow.
        def belly(p):
            for y in range(467,552):
                c = sheet.pixelColor(236,min(y,549))
                c.setAlpha(round(255*curve((467,0,524,1),y)))
                g = QLinearGradient(130,0,370,0)
                for u,shade in ((0,127),(.38,100),(.56,100),(1,130)):
                    g.setColorAt(u,c.darker(shade))
                p.fillRect(130,y,240,1,g)

        crown = 'M149 315 C145 238 179 195 236 195 C298 195 327 246 326 311 '
        # Trace the complete front view, including the two partially hidden
        # hind paws. Only the exterior and the gap below the belly are cut.
        self.standing = cut(crown +
            'C324 371 343 365 365 399 Q390 435 375 516 '
            'Q365 558 373 576 Q384 600 366 601 L338 601 '
            'Q347 625 331 627 Q310 629 284 627 Q271 624 282 595 '
            'L281 547 Q260 552 236 550 L233 593 Q232 601 223 601 '
            'L196 601 Q197 626 182 627 Q151 630 135 627 '
            'Q121 614 142 590 C141 548 115 461 140 378 Q153 346 149 315 Z')
        self.body = cut(crown +
            'C324 371 343 365 365 399 Q387 453 367 492 '
            'C338 540 278 556 222 549 Q156 541 131 487 '
            'Q124 445 140 378 Q153 346 149 315 Z',(0,0),None,belly)
        # Keep the shoulder lighting local to the suspended rig. The soft
        # centre covers the cut edge while the outer rim fades into the fur.
        self.carry_frame = blank(480,650)
        self.shoulders = []
        for x in (165,315):
            patch = blank(128,128)
            with QPainter(patch) as p:
                g = QRadialGradient(64,64,64)
                for u,y,alpha in ((0,460,255),(.46,475,235),(.76,490,95),(1,490,0)):
                    c = sheet.pixelColor(x,y)
                    c.setAlpha(alpha)
                    g.setColorAt(u,c)
                p.fillRect(patch.rect(),g)
            self.shoulders.append(patch)

        # A single reclining silhouette joins both hips to the rib cage.
        # Feather the new shading into the original neck below the muzzle.
        self.lap = blank(320,205)
        with QPainter(self.lap) as p:
            p.translate(-80,-355)
            g = QRadialGradient(229,404,190)
            for u,c in ((0,'#f3da94'),(.55,'#e9ca7c'),(.81,'#d9b267'),(1,'#a57139')):
                g.setColorAt(u,QColor(c))
            p.fillRect(80,355,320,205,g)
            # Extend neck lighting sideways without picking up the white matte.
            for y in range(355,430):
                p.setOpacity(curve((355,1,430,0),y))
                left = round(148-(y-355)*.21)
                right = round(322+(y-355)*.49)
                p.drawImage(QRectF(left,y,right-left,1),sheet,QRectF(left,y,right-left,1))
                p.fillRect(80,y,left-80,1,sheet.pixelColor(left,y))
                p.fillRect(right,y,400-right,1,sheet.pixelColor(right-1,y))

        # Keep the skull and toe pads at their original height. Only the
        # spans between the neck, shoulders and ankles fold during rest.
        def split(part,y):
            x0,y0 = (part.origin+part.pivot).toTuple()
            im = part.image
            h = int(y-y0)
            return (im.copy(0,0,im.width(),h),im.copy(0,h-1,im.width(),im.height()-h+1),
                    QPointF(x0,y0))
        self.skull,self.ribs,self.head_origin = split(self.body,334)
        self.chin = blank(182,59)
        with QPainter(self.chin) as p:
            p.setRenderHints(HINTS)
            p.setClipPath(path('M3 0 L179 0 C180 77 2 77 3 0 Z'))
            p.drawImage(-147,-330,sheet)
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            p.fillRect(0,0,182,59,gradient(4,58,'#00855022','#66855022'))
            p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            p.fillRect(0,0,182,59,gradient(0,4,'#00000000','#ff000000'))
        self.hip = blank(96,128)
        with QPainter(self.hip) as p:
            p.setRenderHints(HINTS)
            g = QRadialGradient(38,50,77)
            for u,c in ((0,'#f1d78f'),(.56,'#dfbc71'),(.82,'#c69a52'),(1,'#895625')):
                g.setColorAt(u,QColor(c))
            p.setBrush(g)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(2,2,92,124))
        self.chest = blank(204,185)
        with QPainter(self.chest) as p:
            p.setRenderHints(HINTS)
            p.translate(102,96)
            p.scale(98,90)
            g = QRadialGradient(0,0,1)
            for stop,c in ((0,'#ffeedaaf'),(.52,'#dfebd2a0'),(1,'#00e2bc77')):
                g.setColorAt(stop,QColor(c))
            p.fillRect(QRectF(-1,-1,2,2),g)
        self.neck_frame = blank(455,650)
        self.cream = self.ribs.copy()
        with QPainter(self.cream) as p:
            p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
            p.translate(-self.head_origin.x(),-333)
            p.drawImage(80,355,self.lap)
            p.drawImage(135,375,self.chest)
        self.forelegs = [split(part,590) for part in self.paws]
        for i,(shin,_,origin) in enumerate(self.forelegs):
            with QPainter(shin) as p:
                p.setRenderHints(HINTS)
                p.translate(-origin)
                x = (169,310)[i]
                p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                g = QLinearGradient(x-30,0,x+30,0)
                for u,c in ((0,'#bd914b'),(.32,'#e5c477'),(.65,'#eacb80'),(1,'#c79c53')):
                    g.setColorAt(u,QColor(c))
                for y in range(460,590):
                    p.setOpacity(curve((548,1,589,0),y))
                    p.fillRect(x-40,y,80,1,g)
                p.setOpacity(1)
                # Bake the seated chest lighting into the solid shoulder.
                # Invert the seat translation and shin compression at rest.
                shift = (25,-26)[i]
                for y in range(460,542):
                    row = round(590+.88*(y-590)-62-333)
                    p.setOpacity(curve((481,1,541,0),y))
                    p.drawImage(int(self.head_origin.x())-shift,y,self.cream,
                                0,row,self.cream.width(),1)
        self.back = cut(
            'M1069 203 Q1101 190 1136 203 Q1157 169 1174 179 L1224 206 '
            'Q1242 217 1227 249 Q1215 293 1186 245 L1181 250 '
            'C1202 331 1172 310 1218 414 Q1236 468 1220 541 Q1211 590 1216 599 '
            'Q1230 629 1205 629 Q1153 631 1156 617 L1156 602 Q1130 605 1134 586 L1136 549 '
            'Q1110 555 1082 549 Q1076 565 1075 615 Q1075 632 1051 628 '
            'Q1001 632 1011 603 Q976 603 998 571 Q997 541 989 479 '
            'C981 378 1019 391 1015 310 Q1014 277 1023 251 L1017 244 '
            'Q991 294 977 250 Q964 217 983 206 L1028 179 Q1044 170 1069 203 Z')
        self.side_tail = cut('M824 377 C870 387 899 331 878 291 C861 256 921 294 915 343 Q912 393 852 412 Z',(850,394))
        self.side_ear = cut('M569 203 Q580 170 594 174 Q610 174 649 203 Q670 214 646 239 Q602 297 581 251 Q575 232 579 208 Z',(593,202))

        def under_ear(p):
            g = QLinearGradient(568,235,644,262)
            for i,(x,y) in enumerate(((563,229),(586,277),(637,267))):
                g.setColorAt(i/2,sheet.pixelColor(x,y))
            p.fillPath(path('M567 191 L626 181 L658 230 Q602 300 578 262 Z'),g)

        self.profile = cut(
            'M456 298 Q456 289 464 285 L478 277 Q477 257 486 251 Q490 229 510 214 '
            'Q533 154 572 194 Q629 191 647 248 C684 365 719 332 810 362 '
            'Q873 379 876 455 Q876 518 806 525 Q787 528 770 530 '
            'C645 574 525 524 518 433 C515 383 518 363 497 353 Q455 335 456 298 Z',
            (0,0),None,under_ear)
        # Far shins are partly occluded in the sheet. Extend the shaded
        # material behind the visible toes so a long stride can expose them.
        def shin(left,right):
            def paint(p):
                g = QLinearGradient(left,0,right,0)
                for i,x in enumerate((left,(left+right)//2,right)):
                    g.setColorAt(i/2,sheet.pixelColor(x,569))
                p.fillRect(left-10,460,right-left+14,120,g)
                if left==549:
                    p.save()
                    p.translate(1112,0)
                    p.scale(-1,1)
                    p.drawImage(QRectF(516,580,39,34),sheet,QRectF(516,580,39,34))
                    p.restore()
            return paint
        self.legs = (
            cut('M548 475 L586 475 L591 596 Q591 614 574 614 L524 612 Q508 602 524 583 Q529 577 543 579 Q551 564 541 489 Z',(567,510),None,shin(549,588)),
            cut('M765 479 L807 479 Q825 602 802 603 Q785 606 752 603 Q744 601 747 584 Q750 575 770 575 Q781 551 740 518 Z',(782,513),None,shin(773,812)),
            cut('M580 458 L670 456 Q671 515 647 598 Q642 627 627 628 Q567 634 563 624 Q556 610 570 596 Q574 592 587 594 Q599 574 580 458 Z',(628,495),(462,515)),
            cut('M768 445 L875 449 C877 490 863 505 874 540 Q879 572 864 611 Q861 623 805 618 Q792 611 805 594 Q811 589 817 591 Q825 565 807 555 Q764 524 768 445 Z',(821,495),(448,501)))
        self.eyes = [cut(f'M{x-22} 269 C{x-22} 237 {x+22} 237 {x+22} 269 C{x+22} 300 {x-22} 300 {x-22} 269 Z',(x,269)) for x in (188,283)]
        self.clean = blank(185,74)
        with QPainter(self.clean) as p:
            # Interpolate the original lighting across each occluded feature.
            p.translate(-143,-232)
            for x,y,w,h in ((188,269,33,36),(283,269,33,36)):
                for col in range(x-w,x+w):
                    for row in range(y-h,y+h):
                        radius = (((col-x)/w)**2+((row-y)/h)**2)**.5
                        if radius >= 1:
                            continue
                        # Avoid sampling the dark ear roots above the eyes.
                        sample = max(170,min(304,col))
                        top = sheet.pixelColor(sample,y-h)
                        bottom = sheet.pixelColor(sample,y+h)
                        u = (row-y+h)/(2*h)
                        color = QColor(*(round(a+(b-a)*u) for a,b in
                                         zip(top.getRgb()[:3],bottom.getRgb()[:3])))
                        color.setAlphaF(min(1,(1-radius)*5))
                        p.fillRect(col,row,1,1,color)
        self.grin = path('M-24 4 C-20 -10 9 -12 21 2 Q24 6 18 4 Q-4 -2 -24 4 Z')
        self.arc = path('M205 314 C219 329 249 331 266 314')
        self.pout = path('M218 326 Q235 313 252 326')
        self.smile = path('M-20 3 C-18 -8 10 -10 20 3 Q0 -2 -20 3 Z')
        self.sleep = path('M-19 -2 Q0 10 19 -2 Q1 17 -19 -2 Z')
        self.heart = path('M27 49 C-33 9 13 -12 27 9 C41 -12 87 9 27 49 Z')
        self.mouth = blank(118,90)
        with QPainter(self.mouth) as p:
            p.setRenderHints(HINTS)
            lip = path('M5 12 Q4 3 12 4 Q59 8 106 4 Q115 3 113 14 C106 49 85 84 59 84 C30 84 11 46 5 12 Z')
            for w in (9,6,3):
                p.setPen(QPen(QColor(117,56,21,24),w))
                p.drawPath(lip)
            p.setPen(QPen(gradient(4,81,'#734025','#eac07b','#ffe2a3'),1.2))
            p.setBrush(gradient(5,84,'#34180e','#190b08','#60251e'))
            p.drawPath(lip)
            p.setClipPath(lip)
            p.setPen(Qt.NoPen)
            p.setBrush(gradient(58,79,'#c47271','#723032'))
            p.drawEllipse(QRectF(40,59,38,21))
            # Each crown has its own convex highlight and occlusion shadow.
            for side in (-1,1):
                for offset,y,w,h,angle in ((6,10,13,16,0),(18,9,12,16,-4),
                        (28,8,9,16,-9),(36,7,8,13,-13),(6,70,13,9,-5),
                        (17,66,10,9,-29),(24,59,8,10,24),(28,51,6,10,21)):
                    p.save()
                    p.translate(59+side*offset,y)
                    p.rotate(side*angle)
                    p.scale(w,h)
                    p.setBrush(QColor(28,9,5,150))
                    p.drawRoundedRect(QRectF(-.55,-.43,1.1,1.09),.44,.38)
                    g = QRadialGradient(-.1,.18 if y<20 else -.17,.86)
                    for u,c in ((0,'#fffcf2'),(.48,'#eee0ca'),(.78,'#ab846a'),(1,'#604131')):
                        g.setColorAt(u,QColor(c))
                    p.setBrush(g)
                    p.drawRoundedRect(QRectF(-.52,-.5,1.04,1),.4,.36)
                    p.restore()
            p.fillRect(0,3,118,12,gradient(4,15,'#bc351909','#00351909'))

    def face(self,p,opening,dx,dy,laugh,frown,nap,blush):
        if opening<1 or dx or dy:
            p.drawImage(QRectF(143,232,185,72),self.clean,QRectF(0,0,185,72))
            for sign,eye in zip((-1,1),self.eyes):
                if opening>.01:
                    eye.draw(p,sy=opening,x=dx*.44,y=dy*.46*opening)
                if opening<.32:
                    p.save()
                    p.translate(eye.pivot)
                    p.scale(-sign,1)
                    p.setOpacity(1-opening/.32)
                    p.fillPath(self.sleep if nap else (self.grin if laugh else self.smile),QColor('#25140e'))
                    p.restore()
                if frown>0:
                    p.save()
                    p.translate(eye.pivot)
                    p.scale(-sign,1)
                    p.setOpacity(frown)
                    p.setPen(QPen(QColor('#704728'),3,Qt.SolidLine,Qt.RoundCap))
                    p.drawLine(-12,-19,15,-11)
                    p.restore()
        if blush:
            for x in (177,294):
                g = QRadialGradient(x,295,21)
                g.setColorAt(0,QColor(255,108,86,int(148*blush)))
                g.setColorAt(1,Qt.transparent)
                p.fillRect(x-21,274,42,42,g)
        p.save()
        p.setPen(QPen(QColor('#65341a'),3,Qt.SolidLine,Qt.RoundCap))
        if laugh:
            p.translate(235,304+15*(1-laugh))
            p.scale(.58+.46*laugh,.055+.945*laugh)
            p.drawImage(-59,-5,self.mouth)
        elif frown<0:
            p.setPen(QPen(QColor('#d19b59'),1))
            p.setBrush(gradient(310,333,'#31150f','#481e17','#c6776b'))
            p.drawEllipse(QRectF(225,309,21,24))
        elif frown:
            p.drawPath(self.pout)
        else:
            p.drawPath(self.arc)
        p.restore()

    def haunches(self,p,seat,rest):
        for i,leg in enumerate(self.rear):
            sign = 2*i-1
            x = (215,356)[i]
            foot = x+(237+sign*111-x)*seat
            p.save()
            p.translate(foot,601+20*seat-7*rest)
            p.shear(sign*.18*seat,0)
            p.scale(1+.35*seat,1+.28*seat)
            p.translate(-x,-601)
            # The ankle folds behind the thigh without flattening the toes.
            p.setClipRect(QRectF(x-35,477+81*seat,80,135))
            leg.draw(p)
            p.restore()

            p.save()
            p.translate(237+sign*(67+25*seat-6*rest),479+52*seat+7*rest)
            p.scale(sign*(.76+.24*seat),1-.26*rest)
            p.drawImage(-48,-64,self.hip)
            p.restore()
    def front(self,p,pose,seat,flap,wag,frown,rest,blush,carry=False):
        _,_,lid,angle,_,laugh,dx,dy,*limbs = pose
        active = any(limbs)
        standing = not active and not seat
        drop = 62*seat+168*rest
        self.tail.draw(p,wag+31*seat+12*rest,x=-7*seat,y=116*seat+53*rest)
        if not active and not standing:
            self.haunches(p,seat,rest)
        elif active:
            for i,kick in enumerate(limbs[2:]):
                p.save()
                p.translate(237,0)
                p.scale(2*i-1,1)
                p.translate(-237,0)
                self.rear[1].draw(p,19-55*kick,1.22-.24*kick,x=-36+13*kick,y=8*kick,sx=1.22)
                p.restore()

        def upper(q):
            q.save()
            q.translate(0,drop)
            for ear,sign in zip(self.ears,(-1,1)):
                ear.draw(q,-sign*(flap+18*rest),1.055+.12*rest,
                         x=sign*3,y=7*rest,sx=1.11)
            if standing:
                self.standing.draw(q)
            else:
                q.save()
                q.translate(237,334)
                q.scale(1-.44*rest,1-.79*rest)
                q.translate(-237,-334)
                origin = QPointF(self.head_origin.x(),333)
                q.drawImage(origin,self.ribs)
                q.setOpacity(seat)
                q.drawImage(origin,self.cream)
                q.restore()
                q.drawImage(self.head_origin,self.skull)
            q.save()
            q.setOpacity(1-(1-rest)**4)
            q.drawImage(147,330,self.chin)
            q.restore()
            self.face(q,lid,dx,dy,laugh,frown,rest,blush)
            q.restore()
        if abs(angle)<.01:
            upper(p)
        else:
            frame = self.neck_frame
            frame.fill(Qt.transparent)
            with QPainter(frame) as q:
                q.setRenderHints(HINTS)
                upper(q)
            p.save()
            p.setRenderHint(QPainter.Antialiasing,False)
            step = max(1,min(5,round(1/max(.01,abs(p.deviceTransform().m22())))))
            neck = round(348+drop)
            end = neck+115
            for y in (0,*range(neck,end,step),end):
                p.save()
                height = neck if not y else (650-end if y==end else min(step,end-y))
                p.setClipRect(QRectF(0,y,455,height),Qt.IntersectClip)
                p.translate(237,neck)
                p.rotate(angle*curve((neck,1,end,0),y))
                p.translate(-237,-neck)
                p.drawImage(0,0,frame)
                p.restore()
            p.restore()
        if standing:
            return
        for i,leg in enumerate(self.paws):
            sign = 2*i-1
            reach = limbs[i]
            if not active:
                shin,toes,origin = self.forelegs[i]
                shift = 237+sign*(46+17*rest)-(166,309)[i]
                p.save()
                p.translate(shift*seat,590)
                p.scale(1,1-.12*seat-.78*rest)
                p.drawImage(QPointF(origin.x(),origin.y()-590),shin)
                p.restore()
                p.drawImage(QPointF(origin.x()+shift*seat,589),toes)
            elif carry:
                leg.draw(p,-sign*32*reach,1-.12*reach,-sign*6*reach,-18*reach)
                p.save()
                p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                p.drawImage(QPointF(leg.pivot.x()-64,416-12*reach),self.shoulders[i])
                p.restore()
            else:
                leg.draw(p,-sign*80*reach,1-.16*reach,-sign*9*reach,-33*reach)

    def walk(self,p,phase):
        lift = 15*cos(phase)**2
        p.translate(686,490-lift)
        p.rotate(-2.4-.9*sin(2*phase))
        p.translate(-686,-490)
        self.side_tail.draw(p,11*sin(phase)+5*sin(2*phase),x=-6)
        for i,leg in enumerate(self.legs):
            if i==2:
                self.profile.draw(p)
                self.side_ear.draw(p,-4+13*sin(2*phase-.5))
            sign = 1 if i in (0,3) else -1
            swing = sign*sin(phase)
            up = max(0,sign*cos(phase))**1.5
            # Keep the planted toe at its depth on the floor during pitch.
            pitch = (2.4+.9*sin(2*phase))*pi/180
            stride = 27*swing
            foot = (554,780,608,839)[i]
            length = (104,90,133,124)[i]
            a = stride*pi/180
            correction = (lift+pitch*(foot-686)-sin(a)*(foot-leg.pivot.x())
                          +length*(1-cos(a))-56*up)
            p.save()
            if i<2:
                # Increase reach about the *fixed* hip, keeping the root
                # inside the body even at maximum extension.
                p.translate(0,leg.pivot.y())
                p.shear(-.28*swing,0)
                p.translate(0,-leg.pivot.y())
            # Stagger the hidden shoulder behind the near one on the
            # return stroke so the silhouette reads as four separate paws.
            offset = 35*max(0,-swing) if i==0 else 0
            leg.draw(p,stride,1+correction/(length*cos(a)),x=offset-7*swing)
            p.restore()

    def render(self,p,action,t,now,seat,look,direction,blink,previous=None,walk_time=None):
        special = action=='wag_hop'
        happy = special or action=='tickle'
        clock = t*1300/2200 if special else t
        base = 'tickle' if happy else ('pat' if action in ('nuzzle','protest') else action)
        if action=='doze':
            base = 'nap'  # Reuse eyelid timing, leaving the warm Zzz to the room.
        tracks = TRACKS.get(base,{})
        def val(key,default=0):
            return curve(tracks[key],clock) if key in tracks else default
        pulse = (1-cos(now*pi/1800))/2
        sx = val('press.sx',1)+.008*pulse
        sy = val('press.sy',1)+.015*pulse
        lid = val('lid.sy',blink)
        laugh = val('laugh.alpha')
        jump = val('jump.offsetY')*1.34
        limbs = (0,0,0,0)
        angle = frown = 0
        rest = 0
        if action in ('nap','doze'):
            rest = curve((0,0,1550,1,4840,1,5540,0),t)
            seat += (1-seat)*rest
            sx = 1+.008*pulse
            sy = 1+.015*pulse+.025*rest*sin(t*pi/1650)
        if special:
            sy = curve((0,1,218,.81,368,1.062,589,1.006,795,1.05,880,.84,
                        1020,1.03,1110,.91,1240,1.04,1350,1,1520,.92,1700,1),t)
            sx = 1+.68*(1-sy)
            jump = curve((0,0,310,0,440,-48,590,-72,735,-47,834,0,
                          1150,0,1320,-46,1500,0),t)
        if action=='pat':
            angle = (direction or 1)*curve((0,0,340,14,575,10,730,12,1020,0),t)
        if action=='sit':
            seat += (1-seat)*min(1,max(0,t/500))
        seat = seat*seat*(3-2*seat)
        # Keep subpixel seat motion on the intact standing silhouette.
        if seat*62 < .5:
            seat = 0
        rest *= seat
        if action in ('tilt','nuzzle','protest','wave'):
            angle = (direction or 1)*curve((0,0,370,15,830,9,1150,13,1650,0),t)
            if action=='nuzzle':
                lid = curve((0,1,100,0,1260,0,1540,1),t)
            if action=='protest':
                frown = curve((0,0,160,1,1290,1,1580,0),t)
                lid = 1-.38*frown
            if action=='wave':
                limbs = (0,curve((0,0,320,1,1250,1,1650,0),t)*(.8+.2*sin(t/70)),0,0)
        if action=='nod':
            dip = curve((0,0,245,1,540,0,810,.68,1220,0),t)
            sy -= .07*dip
            look = (look[0],look[1]+5*dip)
            lid = min(lid,curve((0,1,205,0,315,0,500,1),t))
        if action=='stretch':
            sy = curve((0,1,310,.954,990,1.06,1320,1.055,1940,.988,2240,1),t)
            lid = curve((0,1,250,0,1410,0,1750,1),t)
        if action in ('carry','bounce'):
            limbs = tuple(.12+.88*v for v in Artwork.struggle(t))
            # The whole suspended rig swings about the scruff in draw_view.
            sx = .936
            sy = 1.028+.006*sin(t/65)
            jump = -29+5*sin(t/92)
            look = (4*sin(t/170),-12)
            frown = -1
        if action=='land':
            sy = curve((0,1,120,.9,255,1.025,420,1),t)
            sx = 2-sy
        if action=='glance':
            u = curve((0,0,350,1,1530,1,1900,0),t)
            look = (curve((0,0,350,-8,830,-8,1100,8,1530,8,1900,0),t)+(1-u)*look[0],(1-u)*look[1])
        pose = (sx,sy,lid,angle,jump,laugh,*look,*limbs)
        if previous and t<125:
            u = curve((0,0,125,1),t)
            pose = tuple(a+(b-a)*u for a,b in zip(previous,pose))
        sx,sy,lid,angle,jump,laugh,*_ = pose
        wag = (26*sin(t/60) if action=='yard' else 5*sin(now/265))+laugh*34*sin(t/48)
        flap = 1.2*sin(now/410)+laugh*(14+12*sin(t/78))
        if action in ('pat','nuzzle'):
            flap -= (1-lid)*(7+3*sin(t/88))
        if action in ('carry','bounce'):
            wag = 32*sin(t/39)
            flap = 15+11*sin(t/56)
        if special:
            flight = -jump/72
            flap = flap*(1-flight)+19*flight
            # Tuck the paws at the apex while preserving room for the ears.
            pose = (sx,sy-.05*flight,*pose[2:])
        blush = max(laugh,1-lid if action in ('pat','nuzzle') else 0)
        turn = curve((0,0,175,1,1895,1,2070,0),t) if action=='walk' else 0
        spin = curve((1540,0,2150,4),t) if special else 0
        view = spin if spin else turn
        # Close the front eyes before the profile takes over. Keep this in
        # the returned pose in case a pointer interaction interrupts a turn.
        fold = sin(pi*view)**2
        if fold:
            pose = (*pose[:2],lid*(1-fold),*pose[3:])
        phase = (t if walk_time is None else walk_time)*pi/STEP_MS
        p.save()
        p.setRenderHints(HINTS)
        p.translate(-89,0)
        # Align heads as the dog turns. Add premultiplied views on a
        # transparent layer so their shared interior remains fully opaque.
        mix = curve((.38,0,.62,1),view%1)
        if 0<mix<1:
            layer = blank(580,760)
            with QPainter(layer) as q:
                q.setRenderHints(HINTS)
                q.setCompositionMode(QPainter.CompositionMode_Plus)
                camera = blank(580,760)
                for index,weight in ((int(view),1-mix),(int(view)+1,mix)):
                    camera.fill(Qt.transparent)
                    with QPainter(camera) as view_painter:
                        view_painter.translate(-89,0)
                        view_painter.setRenderHints(HINTS)
                        self.draw_view(view_painter,index,direction,phase,now,fold,pose,seat,
                                       flap,wag,frown,rest,blush,action=='carry')
                        # Apply the weight before Plus, which otherwise clamps
                        # the opaque sum before Qt interpolates painter opacity.
                        view_painter.resetTransform()
                        view_painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                        view_painter.fillRect(camera.rect(),QColor(0,0,0,round(255*weight)))
                    q.drawImage(0,0,camera)
            p.drawImage(89,0,layer)
        else:
            self.draw_view(p,int(view)+int(mix),direction,phase,now,fold,pose,seat,
                           flap,wag,frown,rest,blush,action=='carry')
        if blush or action=='wave':
            opacity = laugh if happy else curve((0,0,180,1,620,1,980,0),t)
            for i in range(2 if happy else 1):
                p.save()
                p.setOpacity(opacity)
                p.translate(522+58*laugh if not i else 146,126+126*seat-.062*min(t,1550)+35*i+138*laugh)
                p.scale(.85-.22*i,.85-.22*i)
                p.setPen(QPen(Qt.white,3))
                p.setBrush(gradient(0,48,'#ffa79e','#fb5f76','#d9405a'))
                p.drawPath(self.heart)
                p.restore()
        if action=='nap':
            p.setOpacity(val('dream.alpha'))
            p.setPen(QColor('#6572b2'))
            for i in range(3):
                p.setFont(QFont('Segoe UI',20+6*i,QFont.Bold))
                p.drawText(QPointF(462+36*i,115-36*i+val('drift.offsetY')+206*seat),'z')
        p.restore()
        return pose

    def draw_view(self,p,index,direction,phase,now,fold,pose,seat,flap,wag,frown,rest,blush,carry=False):
        sx,sy,_,_,jump = pose[:5]
        p.save()
        p.translate(379,715+jump)
        narrow = 1-.33*fold
        if index in (1,3):
            facing = (-direction or 1)*(1 if index==1 else -1)
            p.scale(facing*(1.109-.55*fold),1.17+.2*fold)
            p.translate(-691+113*fold,-631)
            self.walk(p,phase)
        elif index==2:
            p.scale(1.39*narrow,1.39)
            p.translate(-1103,-630)
            self.back.draw(p)
        else:
            p.scale(1.39*sx*narrow,1.39*sy)
            p.translate(-237,-629)
            if any(pose[10:]):
                p.translate(237,315)
                p.rotate(5*sin(now/156)*min(1,sum(pose[10:])/.6))
                p.translate(-237,-315)
            if carry:
                # SourceAtop must see only the dog, even on opaque backgrounds.
                self.carry_frame.fill(Qt.transparent)
                with QPainter(self.carry_frame) as q:
                    q.setRenderHints(HINTS)
                    self.front(q,pose,seat,flap,wag,frown,rest,blush,True)
                p.drawImage(0,0,self.carry_frame)
            else:
                self.front(p,pose,seat,flap,wag,frown,rest,blush)
        p.restore()
