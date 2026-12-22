"""Family clay puppets. Local origin is the body's centre line, at canvas x=379."""
from functools import lru_cache
from math import sin, cos, pi, tau
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient, QFont
if __package__:
    from .art import path, STEP_MS
else:
    from art import path, STEP_MS

FAMILY = {
    'milk_frog': ('奶蛙','dance','跳舞',23000),
    'milk_egg': ('奶蛋','wobble_hatch','不倒翁摇晃',2400),
    'milk_dog': ('奶狗','wag_hop','摇尾撒欢',2200),
    'milk_capy': ('奶豚','splash_wave','浪花摆尾',2400),
    'milk_mouse': ('奶鼠','nibble_cheese','咔嚓啃零食',2400),
    'soy_milk': ('豆奶','boss_spin','闪耀登场',2500),
}
EGG, DOG, FIN, MOUSE, SOY = 'milk_egg','milk_dog','milk_capy','milk_mouse','soy_milk'
GOLD = ('#fff5ac','#f9cf63','#c57b29')
COCOA = ('#aa805a','#674331','#351d18')
CREAM = ('#fff9e6','#ffe9bb','#e4af68')
HAIR = ('#936e57','#54372c','#281614')
GREEN = ('#dde694','#8ba446','#425124')
INK = '#54281b'
shape = lru_cache(maxsize=96)(path)


def material(p, colors):
    if isinstance(colors,str):
        p.setBrush(QColor(colors))
    else:
        g = QRadialGradient(.5,.5,.55,.34,.19)
        g.setCoordinateMode(QRadialGradient.ObjectBoundingMode)
        for stop,color in zip((0,.68,1),colors):
            g.setColorAt(stop,QColor(color))
        p.setBrush(g)
    p.setPen(Qt.NoPen)


@lru_cache(maxsize=64)
def disc(color,soft=False):
    # Reuse radial materials across scales, including animated cheeks.
    img=QImage(192,192,QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    with QPainter(img) as p:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if soft:
            g=QRadialGradient(96,96,96)
            g.setColorAt(0,QColor(color))
            g.setColorAt(1,Qt.transparent)
            p.setBrush(g)
            p.setPen(Qt.NoPen)
        else:
            material(p,color)
        p.drawEllipse(QRectF(0,0,192,192))
    return img


def oval(p,x,y,w,h,color=GOLD):
    p.drawImage(QRectF(x-w,y-h,2*w,2*h),disc(color))


def sculpt(p,code,palette=GOLD):
    material(p,palette)
    p.drawPath(shape(code))


def line(p,code,color=INK,width=4):
    p.setPen(QPen(QColor(color),width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawPath(shape(code))


def haze(p,x,y,w,h,color):
    p.drawImage(QRectF(x-w,y-h,2*w,2*h),disc(color,True))


TRUNKS = {
    EGG: 'M0 108 C-225 108 -375 675 -98 695 Q0 706 98 695 C375 675 225 108 0 108Z',
    DOG: 'M0 126 C-175 126 -154 300 -163 382 C-168 469 -248 682 -76 691 Q0 700 76 691 C248 682 168 469 163 382 C154 300 175 126 0 126Z',
    MOUSE: 'M0 173 C-135 173 -114 300 -160 385 C-254 555 -193 692 0 692 C193 692 254 555 160 385 C114 300 135 173 0 173Z',
    FIN: 'M-37 116 C-138 116 -174 190 -170 257 C-134 366 -221 405 -207 537 C-189 679 8 686 108 609 Q151 583 195 594 C120 500 194 455 109 254 Q70 112 -37 116Z',
    SOY: 'M-46 387 C-38 464 -137 408 -150 561 Q-177 704 0 689 Q177 704 150 561 C137 408 38 464 46 387Z',
}
FACE = {EGG:(79,236), DOG:(82,254), FIN:(65,211), MOUSE:(68,262), SOY:(79,279)}


@lru_cache(maxsize=5)
def trunk(k):
    img=QImage(520,760,QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    with QPainter(img) as p:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(260,0)
        sculpt(p,TRUNKS[k], ('#fffda3','#f5db57','#cd9437') if k==MOUSE else GOLD)
        p.save()
        p.setClipPath(shape(TRUNKS[k]))
        haze(p,-121,394,80,185,'#55ffffff')
        haze(p,0,696,240,47,'#80532512')
        x,y,w,h = {FIN:(-68,517,132,145),SOY:(0,598,114,97),
                   MOUSE:(0,562,123,112),DOG:(0,563,118,128),EGG:(0,535,152,147)}[k]
        p.setOpacity(.64 if k in (MOUSE,EGG) else .91)
        oval(p,x,y,w,h,CREAM)
        p.restore()
        if k==SOY:
            for s in (-1,1):
                oval(p,s*165,303,39,49)
                oval(p,s*170,305,21,31,('#cb793b','#f1af66','#ffe494'))
            oval(p,0,261,174,165)
            sculpt(p,'M-151 338 C-176 223 -53 143 34 127 C102 172 156 216 167 283 C224 128 87 30 40 64 C-95 9 -233 129 -192 344 L-181 453 Q-147 469 -125 460 Q-149 402 -151 338Z',HAIR)
            for code in ('M-175 287 Q-175 117 32 83','M-174 208 Q-116 64 21 76','M47 81 Q151 102 172 199'):
                line(p,code,'#26ffe7ce',6)
            line(p,'M38 71 Q49 95 34 127','#734e3d',5)
            for s in (-1,1):
                p.save()
                p.scale(s,1)
                sculpt(p,'M43 225 Q49 193 113 222 Q126 230 109 227 Q80 218 50 229 Q42 232 43 225Z',HAIR)
                p.restore()
            haze(p,0,332,29,17,'#905f2512')
            oval(p,0,324,16,12)
        elif k==FIN:
            haze(p,-98,278,76,34,'#70512207')
            sculpt(p,'M-88 238 Q-188 238 -182 266 C-178 294 -116 292 -72 268',GOLD)
            line(p,'M-175 266 Q-122 278 -84 261','#6a3a1e',3)
        else:
            haze(p,0,326,98,56,'#504c2007')
        ex,ey=FACE[k]
        for s in (-1,1):
            x=s*ex+(-63 if k==FIN else 0)
            haze(p,x,ey,56,55,'#655c3314')
            haze(p,x*1.19,ey+56,55,28,'#65ff805c')
    return img

def face(p,k,opening,dx,dy,wink,joy,chew,angry):
    ex,ey=FACE[k]
    for s in (-1,1):
        p.save()
        p.translate(s*ex+(-63 if k==FIN else 0),ey)
        p.scale(s,1)
        lid=opening*(1-wink if s==1 else 1)
        if lid<.14:
            line(p,'M-34 5 Q0 -16 34 4' if joy or wink or angry else 'M-30 0 Q0 16 30 0','#301a12',7)
        else:
            p.scale(.78 if k==FIN and s<0 else 1,lid)
            if k==SOY:
                oval(p,0,0,43,34,('#fffefa','#fff9ed','#bf8965'))
                sculpt(p,'M-43 7 C-39 -55 27 -26 60 -31 L43 -15 L51 -15 L39 -8 Q13 -49 -43 7Z','#301710')
            else:
                oval(p,0,0,33,35,('#86622b','#ad8039','#ffe7a2'))
            p.translate(dx*s,dy)
            if k==SOY:
                oval(p,0,0,30,31,('#c2854c','#663315','#24120d'))
            elif k!=DOG:
                oval(p,0,0,28,31,GREEN)
            oval(p,0,1,20 if k in (SOY,DOG) else 16,22 if k in (SOY,DOG) else 18,('#42362e','#19140f','#080506'))
            oval(p,-8*s,-9,5,5,'#fffdf4')
            oval(p,7*s,10,2,2,'#aaffffff')
            if angry:
                line(p,'M-24 -33 L26 -46',INK,7)
        p.restore()
        if chew:
            oval(p,s*80,322,40+13*chew,29+9*chew,('#ffe49d','#ffce78','#edac48'))
    if k==FIN:
        return
    if k==DOG:
        oval(p,0,302,24,17,COCOA)
        oval(p,-8,295,6,3,'#afdacac1')
    if joy or chew:
        p.save()
        p.translate(0,325 if k==DOG else 310)
        p.scale(.46 if chew else 1,.35+.65*max(joy,chew))
        sculpt(p,'M-61 0 Q0 9 61 0 C42 92 -42 92 -61 0Z',('#260e0a','#491912','#792e1a'))
        oval(p,0,52,28,12,('#ffb2a2','#ff8077','#d95b52'))
        if k==DOG:
            sculpt(p,'M-47 3 Q0 9 47 3 Q44 21 0 19 Q-44 21 -47 3Z',CREAM)
        p.restore()
    elif k==SOY:
        sculpt(p,'M-44 362 Q0 355 44 362 Q0 394 -44 362Z',('#ffce89','#e99054','#b15730'))
        line(p,'M-44 362 Q0 372 44 362','#a45931',3)
    else:
        p.save()
        p.translate(0,333 if k==DOG else 302)
        if k==EGG:
            oval(p,0,-3,53,11,('#ffe294','#f6c364','#be782f'))
        line(p,'M-49 8 Q0 -12 49 8' if angry else 'M-52 0 Q0 18 52 0',INK,3)
        p.restore()


def behind(p,k,beat,step,seat):
    if k==SOY:
        sculpt(p,'M-180 431 Q-246 63 0 68 Q191 48 171 284 L182 449 Q0 431 -180 454Z',HAIR)
    if k==DOG:
        p.save()
        p.translate(144,573)
        p.rotate(-13+beat*39+step*13)
        oval(p,32,-57,28,80)
        p.restore()
    if k==MOUSE:
        line(p,'M128 633 C226 698 267 574 235 567 C204 560 200 602 228 600','#ce8c35',17)
        line(p,'M128 630 C226 695 267 571 235 564 C204 557 200 599 228 597','#ffe58a',11)
    if k==FIN:
        sculpt(p,'M90 433 Q161 327 228 432 Q237 449 209 449 Q162 447 125 502Z')
        p.save()
        p.translate(157,571)
        p.rotate(31*beat+step*13)
        sculpt(p,'M-56 12 Q17 27 34 -82 Q117 -45 51 16 Q124 43 90 114 Q13 99 -56 12Z')
        p.restore()
        return
    for s in (-1,1):
        p.save()
        p.scale(s,1)
        if k in (DOG,MOUSE):
            p.save()
            p.translate(110,173 if k==DOG else 222)
            p.rotate(beat*(29 if k==DOG else 14)+step*9)
            if k==DOG:
                sculpt(p,'M-68 8 Q-18 -78 16 -61 L119 1 C162 44 99 145 75 125 Q48 111 23 34 L0 68Z',COCOA)
                sculpt(p,'M-5 -52 Q8 -71 26 -57 L119 1 C162 44 99 145 75 125 Q53 114 22 5 Q12 -49 -5 -52Z',('#c39969','#866942','#51351f'))
            else:
                oval(p,38,-37,101,105)
                oval(p,38,-37,81,85,('#d5834a','#f8ab78','#ffe496'))
                haze(p,45,-4,76,58,'#99ffe4b0')
            p.restore()
        p.translate(92+seat*39,675-33*max(0,s*step))
        p.rotate(s*step*19)
        oval(p,0,0,45+seat*9,37+seat*5,COCOA if k in (EGG,SOY) else GOLD)
        p.restore()


def arms(p,k,beat,step,lift,reach,limbs):
    for i,s in enumerate((-1,1)):
        p.save()
        p.scale(s,1)
        x,y={EGG:(205,455),DOG:(156,427),FIN:(133,373),MOUSE:(150,412),SOY:(117,487)}[k]
        p.translate(x,y)
        p.rotate(-21+step*s*24-102*lift[i]-limbs[i]*108-(32*beat if k==FIN else 0))
        if k==FIN:
            sculpt(p,'M-41 -3 C-19 -101 58 5 23 179 Q14 217 -12 174 Q-49 87 -41 -3Z')
        else:
            p.rotate(149*reach)
            p.scale(1,1+.23*reach)
            haze(p,-9,64,48,96,'#7053240e')
            if k==SOY:
                oval(p,0,44,34,79,GOLD)
                p.save()
                clip=QPainterPath()
                clip.addEllipse(QRectF(-34,44-79,68,158))
                p.setClipPath(clip)
                oval(p,0,104,36,42,COCOA)
                p.restore()
            else:
                oval(p,0,44,34,79,COCOA if k==EGG else GOLD)
        p.restore()


def snack(p,reach,chew):
    p.save()
    p.translate(0,504-180*reach+6*chew)
    p.scale(reach,reach)
    sculpt(p,'M-75 0 L19 -35 L75 -3 L75 71 L-75 71Z',('#fff393','#ffbe16','#d06906'))
    sculpt(p,'M-75 0 L19 -35 L75 -3Z','#fff080')
    for x,y,r in ((-35,20,10),(25,43,16),(51,13,6),(-10,56,7)):
        oval(p,x,y,r,r,('#ad5704','#ee8703','#ffe372'))
    for s in (-1,1):
        oval(p,76*s,56,30,33)
    p.restore()


@lru_cache(maxsize=1)
def star():
    img=QImage(84,84,QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    with QPainter(img) as p:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(42,42)
        haze(p,0,0,41,41,'#caffd035')
        sculpt(p,'M0 -28 Q4 -3 21 0 Q4 3 0 28 Q-4 3 -21 0 Q-4 -3 0 -28Z','#ffbd20')
        oval(p,0,0,5,8,'#fffdee')
    return img


def sparks(p,k,u,energy,heart):
    p.save()
    p.setOpacity(energy)
    for i in range(10):
        a=tau*(i+.5)/10+.34*u
        f=(u*2+i*.37)%1
        p.save()
        x=(191+64*f)*cos(a)
        y=335+(254+36*f)*sin(a)
        if k==MOUSE:
            x=(1 if i%2 else -1)*(80+92*f)
            y=343+158*f*f-66*f
        p.translate(x,y)
        size=(.35+.65*sin(pi*f))
        p.scale(size,size)
        if k==FIN:
            water=('#44ffffff','#889feaff','#cf47bcea')
            if i%3:
                oval(p,0,0,21,21,water)
            else:
                p.rotate(125+360*a/tau)
                sculpt(p,'M0 -34 Q-31 6 -12 17 Q0 24 12 17 Q31 6 0 -34Z',water)
            oval(p,-7,-9,6,4,'#efffffff')
        elif k==DOG:
            p.scale(.8,.8)
            p.translate(-27,-25)
            p.setBrush(QColor('#ff7278'))
            p.setPen(Qt.NoPen)
            p.drawPath(heart)
        elif i%2 and k in (SOY,MOUSE):
            p.rotate(720*f)
            line(p,'M0 -13 L0 13','#ffac19' if k==MOUSE else ('#ff7786' if i%3 else '#52cfc1'),10)
        else:
            p.drawImage(-42,-42,star())
        p.restore()
    p.restore()

def render_family(art,p,action,t,now,seat,look,direction,blink,previous,walk_time):
    k=art.character
    _,signature,_,duration=FAMILY[k]
    special=action==signature
    u=min(1,max(0,t/duration)) if special else 0
    energy=min(1,u*6,(1-u)*6)
    beat=energy*sin(tau*u*{DOG:9,MOUSE:7,FIN:3}.get(k,2))
    breath=(1-cos(now*pi/1800))/2
    sx,sy=1+.009*breath+.052*seat,1+.017*breath-.157*seat
    dx,dy=look
    angle=jump=step=joy=wink=reach=chew=0
    lift=(0,0)
    limbs=(0,)*4
    if action=='walk':
        phase=(t if walk_time is None else walk_time)*pi/STEP_MS
        step=sin(phase)*direction
        angle=5*step
        jump=-23*abs(step)
        dx=direction*6
    elif action=='carry':
        limbs=tuple(v*min(1,t/145) for v in art.struggle(t))
        step=limbs[2]-limbs[3]
        angle=5*sin(t/143)
        sx*=.94
        sy*=1.03
    elif action=='bounce':
        angle=8*sin(t/139)
        height=.18 if k in (EGG,FIN) else .53
        lift=(height,height)
        joy=.78
    elif action=='nap':
        blink=0
        sy-=.08+.024*sin(t/430)
        angle=8
    elif action=='land':
        squash=.19*sin(pi*min(1,t/420)*2)*(1-min(1,t/420))
        sx+=squash
        sy-=squash
    elif action=='glance':
        dx=-9*sin(t*tau/1900)
    elif action in ('tilt','nuzzle','protest','wave'):
        amount=sin(pi*t/1650)
        angle=direction*amount*(13 if action=='tilt' else 10*sin(t/93))
        if action=='wave':
            extent=.24 if k in (EGG,FIN) else 1
            lift=(extent*amount*(1+.21*sin(t/61)),0)
        elif action=='nuzzle':
            blink*=max(0,1-3*amount)
        elif action=='protest':
            lift=(.6*amount,.6*amount)
    elif action in ('pat','nod','stretch','tickle'):
        period={'pat':1050,'nod':1320,'stretch':2240,'tickle':1300}[action]
        pulse=sin(pi*t/period)
        blink*=max(0,1-3*pulse)
        if action=='stretch':
            sy+=.07*pulse
            sx-=.08*pulse
            lift=(pulse,pulse)
        elif action=='tickle':
            joy=pulse
            angle=8*pulse*sin(t/60)
            jump=-42*pulse*abs(sin(t/115))
        else:
            dip=pulse*(.65-.35*cos(t/85))
            sy-=.12*dip
            sx+=.06*dip
            dy+=6*dip
    elif special:
        if k==EGG:
            angle=energy*(23-11*u)*sin(tau*(2*u+.15))
            sy-=.063*abs(beat)
            jump=-12*abs(beat)
        elif k==DOG:
            hop=max(0,sin(tau*(2*u-.17)))
            jump=-97*hop
            sy-=.09*energy*(1-hop)
            lift=(.63*hop,.63*hop)
            angle=9*energy*cos(tau*u)
            joy=energy
            blink*=1-energy
        elif k==FIN:
            jump=-72*energy*(.64+.36*cos(tau*2*u))
            angle=energy*15*sin(tau*(1.5*u+.07))
            sy-=.045*energy
        elif k==MOUSE:
            reach=min(1,energy*energy)
            chew=reach*(.55+.45*cos(tau*8*u))
            sy-=.042*chew
            dy+=6*reach
        elif k==SOY:
            turn=min(1,u/.46)
            sx*=1-.65*sin(pi*turn)**2
            angle=energy*(17*sin(tau*turn)-10)
            jump=-63*energy*sin(pi*min(1,u/.77))
            wink=min(1,max(0,(u-.38)*12),max(0,(.84-u)*12))
            lift=(.34*energy,1.03*energy)
    pose=(sx,sy,blink,angle,jump,joy,dx,dy,*limbs)
    if previous and t<125:
        pose=tuple(a+(b-a)*t/125 for a,b in zip(previous,pose))
    sx,sy,blink,angle,jump,joy,dx,dy,*limbs=pose
    p.save()
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    p.translate(379-89,0)
    haze(p,0,708,210+jump*.55,22,'#684d2c12')
    if special and k==EGG:
        haze(p,0,335,290,327,'#fffee582')
        p.setPen(QPen(QColor(255,201,63,int(160*energy)),7))
        p.drawEllipse(QRectF(-240,99,480,529))
    p.save()
    p.translate(0,710+jump)
    p.scale(.91*sx,.91*sy)
    p.translate(0,-710)
    p.translate(0,406)
    p.rotate(angle)
    p.translate(0,-406)
    behind(p,k,beat,step,seat)
    p.drawImage(-260,0,trunk(k))
    if k==SOY and .115<u<.345:
        sculpt(p,'M-179 450 Q-238 62 0 57 Q228 52 179 450 Q0 473 -179 450Z',HAIR)
    else:
        face(p,k,blink,dx,dy,wink,joy,chew,action=='protest')
    arms(p,k,beat,step,lift,reach,limbs)
    if reach:
        snack(p,reach,chew)
    p.restore()
    if special:
        sparks(p,k,u,energy,art.heart)
    elif action=='nap':
        p.setPen(QColor('#6572b2'))
        p.setFont(QFont('Segoe UI',26,QFont.Bold))
        for i in range(3):
            p.drawText(QPointF(135+36*i,183-42*i+16*sin(t/315+i)),'z')
    elif action in ('pat','nuzzle','wave'):
        p.translate(145,119-60*min(1,t/1100))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#ff7779'))
        p.drawPath(art.heart)
    p.restore()
    return pose
