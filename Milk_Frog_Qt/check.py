import struct
import wave
from pathlib import Path
from frog import *
from PySide6.QtGui import QImage,QColor
from PySide6.QtTest import QTest

app=QApplication([])
pet=Frog(trial=True)
pet.show()
QTest.qWait(100)
out=HERE.parent/'output/frog-qt-compare'
compare='--compare' in sys.argv
if compare:
    out.mkdir(parents=True,exist_ok=True)
sheet=QImage(1250,660,QImage.Format_ARGB32)
sheet.fill(QColor('#e9ede5'))
with QPainter(sheet) as painter:
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    for i,(name,t,s,ref) in enumerate([('idle',0,0,'preview-1200'),('pat',380,0,'preview-380'),('tickle',380,0,'preview-1580'),('nap',2000,0,'preview-4600'),('walk',750,0,'preview-7150'),('idle',0,1,'seat-980')]):
        frame=QImage(464,608,QImage.Format_ARGB32_Premultiplied)
        frame.fill(Qt.transparent)
        with QPainter(frame) as p:
            p.scale(.8,.8)
            pet.art.render(p,name,t,0,s,(0,0),-1,1)
        assert frame.pixelColor(232,350).alpha()>200 and not frame.pixelColor(0,0).alpha()
        if compare: assert frame.save(str(out/f'qt-{i}.png'))
        for j,img in enumerate([QImage(str(out/f'frog-{ref}.png')),frame]):
            painter.drawImage(55+198*i,40+310*j,img.scaled(192,252,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        painter.drawText(130+198*i,318,['站立','摸头','戳肚子','打盹','走路','坐下'][i])
    painter.drawText(10,150,'WPF')
    painter.drawText(10,460,'Qt')
if compare: assert sheet.save(str(out/'compare.png'))
for size in [50,75,100,125,150]:
    pet.zoom(size)
    pet.touch.count=0
    for y,expected in [(0.3,'pat'),(.3,'nuzzle'),(.62,'tickle'),(.62,'tickle'),(.62,'protest')]:
        QTest.mouseClick(pet,Qt.LeftButton,pos=QPoint(pet.width()//2,int(y*pet.height())))
        assert pet.action==expected,pet.action
pet.zoom(100)
QTest.mousePress(pet,Qt.LeftButton,pos=pet.rect().center())
QTest.qWait(430)
assert pet.action=='carry'
QTest.mouseRelease(pet,Qt.LeftButton,pos=pet.rect().center())
assert pet.action=='land'
pet.sitting=True
QTest.qWait(540)
assert pet.seat==1
QTest.mousePress(pet,Qt.LeftButton,pos=pet.rect().center())
QTest.qWait(900)
assert pet.action=='carry' and pet.seat==0 and max(pet.pose[-4:])>.25
QTest.mouseRelease(pet,Qt.LeftButton,pos=pet.rect().center())
QTest.qWait(750)
assert pet.seat==1 and not any(pet.pose[-4:])
pet.act('walk',-1)
x=pet.x()
QTest.qWait(600)
assert pet.x()<x and pet.seat==0
def choose(label):
    menu=app.activePopupWidget()
    if menu:
        def press(title):
            item = next(i for i in menu.items if i.accessibleName() == title)
            QTest.mouseClick(item, Qt.LeftButton, pos=item.rect().center())
        if label.startswith("退出"):
            assert menu.page == 'play'
            press("返回")
            press("奶蛙偏好")
        if label == "坐下":
            press("陪我玩")
        press(label)

QTimer.singleShot(120,lambda:choose('坐下'))
QTest.mouseClick(pet,Qt.RightButton,pos=pet.rect().center())
assert pet.sitting
QTimer.singleShot(120,lambda:choose('退出奶蛙'))
QTest.mouseClick(pet,Qt.RightButton,pos=pet.rect().center())
assert not pet.isVisible()
print('Qt rendering, five sizes, repeated taps, hold, release, sitting and walking passed')

from PySide6.QtGui import QFont

preview=QImage(1160,6*818,QImage.Format_RGB32)
preview.fill(QColor('#fffdf8'))


def draw(action,t,seat=0,scale=.5):
    frame=QImage(int(580*scale),int(760*scale),QImage.Format_ARGB32_Premultiplied)
    frame.fill(Qt.transparent)
    with QPainter(frame) as p:
        p.scale(scale,scale)
        pose=pet.art.render(p,action,t,t,seat,(0,0),1,1)
    assert len(pose)>=12
    return frame


with QPainter(preview) as painter:
    painter.setFont(QFont('Microsoft YaHei UI',19,QFont.Bold))
    painter.setPen(QColor('#593c2c'))
    for i,(key,(name,action,label,ms)) in enumerate(FAMILY.items()):
        pet.growth={'active_character':key,'characters':[
            dict(key=k,level=5 if k==key else 1,max_level=5,xp=100) for k in FAMILY]}
        assert pet.character==key and pet.can_bounce and DURATION[action]==ms
        menu=BubbleMenu(pet,pet.pos())
        menu.show_page('play')
        next(b for b in menu.items if b.accessibleName()==label).click()
        menu.result_action()
        assert pet.action==action
        menu.deleteLater()
        middle=int(ms*{'milk_dog':.64,'milk_egg':.53,'milk_capy':.46}.get(key,.5))
        for state,t,s in [('idle',0,0),('idle',0,1),(action,middle,0),('walk',750,0),
                          ('carry',800,0),('nap',2000,0)]:
            im=draw(state,t,s)
            assert not im.pixelColor(0,0).alpha()
            assert sum(im.pixelColor(x,y).alpha()>180 for x in range(0,290,10)
                       for y in range(0,380,10))>100,(key,state)
        for col,(state,t,title) in enumerate([('idle',900,'待机'),(action,middle,label)]):
            x,y=580*col,818*i
            if (i+col)%2:
                painter.fillRect(x,y,580,818,QColor('#f1f6f0'))
            painter.drawImage(x,y,draw(state,t,scale=1))
            painter.drawText(x,y+746,580,66,Qt.AlignCenter,name+'  ·  '+title)
            start=monotonic()
            for n in range(120):
                draw(state,n*ms//120)
            print(key,state,'%.3f ms/frame'%((monotonic()-start)*1000/120),flush=True)
        if i:
            for state in ('pat','nuzzle','tickle','protest','nod','tilt','glance','stretch','land','bounce','wave'):
                draw(state,210)
            pet.set_character('milk_frog')
            assert not pet.can_bounce
dest=Path(os.environ['TEMP'])/'multi_pet_preview.png'
assert preview.save(str(dest))
print(dest)

# Check the photographic rig in the same 580 x 760 viewport used by Frog.
pet.set_character('milk_dog')
dog = pet.art._dog
source = QImage(str(HERE.parent/'Milk_Frog_Family/milk-dog-turnaround-v1.png'))
standing = draw('idle',0,scale=1)
# Original pupil, forehead, cream chest and toe samples, allowing interpolation.
for x,y in ((189,272),(282,272),(235,219),(240,470),(157,610)):
    expected = source.pixelColor(x,y).getRgb()
    actual = standing.pixelColor(round(290+(x-237)*1.39),round(715+(y-629)*1.39)).getRgb()
    assert max(abs(a-b) for a,b in zip(expected,actual))<15,(x,y,expected,actual)
assert dog.mouth.pixelColor(59,15).red()>180 and dog.mouth.pixelColor(59,70).red()>180
assert dog.mouth.pixelColor(59,40).red()<60
for action in ('idle','sit','pat','nuzzle','tickle','protest','nod','tilt','glance',
               'stretch','wave','nap','land','bounce','carry','walk','wag_hop'):
    for t in range(0,DURATION.get(action,1400),40):
        frame = draw(action,t)
        alpha = bytes(frame.constBits())[3::4]
        assert not any(alpha[:290]+alpha[-290:]+alpha[::290]+alpha[289::290]),(action,t)
        assert max(alpha)>240,(action,t)
        if action in ('sit','tilt','protest','nuzzle'):
            assert max(alpha[350*290:])>240,(action,t)
for direction in (-1,1):
    sample = QImage(580,760,QImage.Format_ARGB32_Premultiplied)
    sample.fill(Qt.transparent)
    with QPainter(sample) as p:
        pose = dog.render(p,'walk',780,780,0,(0,0),direction,1,walk_time=450)
    assert sample.pixelColor(290+direction*250,330).alpha()>240
    with QPainter(sample) as p:
        assert dog.render(p,'carry',0,780,0,(0,0),direction,1,pose)==pose
# Fixed clock isolates the joint motion from breathing and wagging.
levels = (0,.35,.7,1)
frames = [draw('idle',0,s,1) for s in levels]
tops = []
for frame in frames:
    alpha = bytes(frame.constBits())[3::4]
    tops.append(next(y for y in range(760) if alpha[y*580+290]>200))
    assert not any(alpha[:580]+alpha[-580:]+alpha[::580]+alpha[579::580])
    assert max(alpha[707*580:])>240
assert all(a<b for a,b in zip(tops,tops[1:])),tops
for s,frame in zip(levels,frames):
    for step in (-.0001,.0001):
        if 0<=s+step<=1:
            near = draw('idle',0,s+step,1)
            diff = sum(abs(a-b) for a,b in zip(bytes(frame.constBits()),bytes(near.constBits())))
            assert diff < 580*760*.5,(s,step,diff)
# Four distinct, grounded toe pads, including both outer hind paws.
for x in (136,226,354,444):
    assert sum(0<frames[-1].pixelColor(x,y).red()<160 and
               frames[-1].pixelColor(x,y).alpha()>220 for y in range(645,715))>=25,x
with wave.open(str(HERE.parent/'Milk_Frog_Family/sounds/wag_hop.wav'),'rb') as sound:
    assert sound.getparams()[:3]==(1,2,44100) and sound.getcomptype()=='NONE'
    n = sound.getnframes()
    assert 2<=n/44100<=2.2
    samples = struct.unpack(f'<{n}h',sound.readframes(n))
    peak = max(map(abs,samples))
    rms = (sum(x*x for x in samples)/n)**.5
    assert samples[0]==samples[-1]==0 and 0<peak<32767
    print('wag_hop.wav',n/44100,'s, peak',peak,'RMS',round(rms))

for action in ('idle','sit','nap','walk','carry','wag_hop'):
    duration = DURATION.get(action,2400)
    start = monotonic()
    for i in range(120):
        draw(action,i*duration//120)
    elapsed = (monotonic()-start)*1000/120
    print('milk_dog',action,'%.3f ms/frame (290x380)'%elapsed,flush=True)
    assert elapsed<8,(action,elapsed)

review = QImage(2320,1636,QImage.Format_RGB32)
review.fill(QColor('#fffaf1'))
with QPainter(review) as painter:
    font = QFont('Microsoft YaHei UI')
    font.setPixelSize(27)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor('#593c2c'))
    for i,(label,action,t,s) in enumerate((
            ('小奶蛙 · 待机','idle',0,0),('奶狗 · 正面待机','idle',0,0),
            ('奶狗 · 摸头眯眼笑','pat',346,0),('奶狗 · 摇尾撒欢','wag_hop',600,0),
            ('奶狗 · 四足走路','walk',1140,0),('奶狗 · 拎起挣扎','carry',1740,0),
            ('奶狗 · 自然坐姿','sit',500,0),('奶狗 · 趴睡打盹','nap',2160,0))):
        pet.set_character('milk_dog' if i else 'milk_frog')
        frame = draw(action,t,s,1)
        x,y = 580*(i%4),818*(i//4)
        if (i+i//4)%2:
            painter.fillRect(x,y,580,818,QColor('#eef5ef'))
        painter.drawImage(x,y,frame)
        painter.drawText(x,y+740,580,66,Qt.AlignCenter,label)
        if i:
            assert pet.art._dog is dog
            alpha = bytes(frame.constBits())[3::4]
            assert not any(alpha[:580]+alpha[-580:]+alpha[::580]+alpha[579::580]),label
dest = Path(os.environ['TEMP'])/'milk_dog_studio_review.png'
assert review.save(str(dest))
print(dest)

# Milk egg uses the same logical viewport and device scale as the dog.
pet.set_character('milk_egg')
egg = pet.art._egg
assert DURATION['wobble_hatch'] == 2400
photo = QImage(str(HERE.parent/'Milk_Frog_Family/milk-egg-front-v1.png'))
front = draw('idle',0,scale=1)
for x,y in ((467,303),(743,303),(605,208),(601,382),(355,693),(606,970)):
    expected = photo.pixelColor(x,y).getRgb()
    actual = front.pixelColor(round(290+(x-606)*.555),round(715+(y-1068)*.555)).getRgb()
    assert max(abs(a-b) for a,b in zip(expected,actual))<15,(x,y,actual,expected)
assert front.pixelColor(290,713).alpha()>240 and not front.pixelColor(290,716).alpha()
for x,y in ((467,303),(743,303),(606,394)):
    c = egg.shell.pixelColor(x-184,y-110)
    assert c.red()>200 and c.green()>150 and c.alpha()==255

def egg_pose(action,t,side=1,previous=None):
    sample = QImage(580,760,QImage.Format_ARGB32_Premultiplied)
    sample.fill(Qt.transparent)
    with QPainter(sample) as p:
        pose = egg.render(p,action,t,t,0,(0,0),side,1,previous)
    alpha = bytes(sample.constBits())[3::4]
    assert not any(alpha[:580]+alpha[-580:]+alpha[::580]+alpha[579::580]),(action,t,side)
    return pose

for t,angle in ((320,-26),(790,22),(1190,-16),(1530,11)):
    assert egg_pose('wobble_hatch',t)[2] == angle
for side in (-1,1):
    walking = egg_pose('walk',863,side)
    assert walking[4] == side and egg_pose('walk',2070,side)[4] == 0
    assert egg_pose('carry',0,side,walking) == walking
    assert egg_pose('nap',2160,side)[2] == 18*side
assert egg_pose('land',98)[:2] == (1.14,.84)
assert egg_pose('land',219)[:2] == (.95,1.06)
with wave.open(str(HERE.parent/'Milk_Frog_Family/sounds/wobble_hatch.wav'), 'rb') as sound:
    assert sound.getparams()[:3] == (1,2,44100) and sound.getcomptype() == 'NONE'
    n = sound.getnframes()
    samples = struct.unpack(f'<{n}h', sound.readframes(n))
    peak = max(map(abs,samples))
    rms = (sum(x*x for x in samples)/n)**.5
    assert 2.2 <= n/44100 <= 2.4 and 0 < peak < 32767
    assert samples[0] == samples[-1] == 0
    print('wobble_hatch.wav', n/44100, 's, peak', peak, 'RMS', round(rms))

for action in ('idle','sit','nap','walk','carry','land','pat','nuzzle','tickle',
               'protest','tilt','nod','glance','stretch','wave','bounce','wobble_hatch'):
    duration = DURATION.get(action,2400)
    for t in range(0,duration,32):
        frame = draw(action,t)
        alpha = bytes(frame.constBits())[3::4]
        assert not any(alpha[:290]+alpha[-290:]+alpha[::290]+alpha[289::290]),(action,t)
        assert max(alpha)>240 and frame.pixelColor(145,190).alpha()>240,(action,t)
        if action not in ('bounce','carry','walk','wobble_hatch'):
            assert max(alpha[354*290:])>240,(action,t)
    start = monotonic()
    for i in range(120):
        draw(action,i*duration//120)
    elapsed = (monotonic()-start)*1000/120
    print('milk_egg',action,'%.3f ms/frame (290x380)'%elapsed,flush=True)

review = QImage(2320,1636,QImage.Format_RGB32)
review.fill(QColor('#fffaf1'))
with QPainter(review) as painter:
    painter.setFont(font)
    painter.setPen(QColor('#593c2c'))
    for i,(label,action,t) in enumerate((
            ('小奶蛙 · 待机','idle',0),('奶蛋 · 正面待机','idle',0),
            ('奶蛋 · 摸头眯眼笑','pat',320),('奶蛋 · 不倒翁摇晃','wobble_hatch',320),
            ('奶蛋 · 摇摆走路','walk',863),('奶蛋 · 拎起挣扎','carry',873),
            ('奶蛋 · 乖巧窝坐','sit',500),('奶蛋 · 斜倚打盹','nap',2160))):
        pet.set_character('milk_egg' if i else 'milk_frog')
        frame = draw(action,t,scale=1)
        x,y = 580*(i%4),818*(i//4)
        if (i+i//4)%2:
            painter.fillRect(x,y,580,818,QColor('#eef5ef'))
        painter.drawImage(x,y,frame)
        painter.drawText(x,y+740,580,66,Qt.AlignCenter,label)
assert pet.art._egg is egg
dest = Path(os.environ['TEMP'])/'milk_egg_studio_review.png'
assert review.save(str(dest))
print(dest)

pet.set_character('milk_mouse')
mouse = pet.art._mouse
assert DURATION['nibble_cheese']==2400
with wave.open(str(HERE.parent/'Milk_Frog_Family/sounds/nibble_cheese.wav'),'rb') as sound:
    assert sound.getparams()[:3]==(1,2,44100) and sound.getcomptype()=='NONE'
    n=sound.getnframes()
    samples=struct.unpack(f'<{n}h',sound.readframes(n))
    peak=max(map(abs,samples))
    rms=(sum(x*x for x in samples)/n)**.5
    assert 2.2<=n/44100<=2.4 and peak<32767 and 1300<rms<1400
    assert samples[0]==samples[-1]==0
    print('nibble_cheese.wav',n/44100,'s, peak',peak,'RMS',round(rms))

def mouse_pose(action,t,side=1):
    frame=QImage(580,760,QImage.Format_ARGB32_Premultiplied)
    frame.fill(Qt.transparent)
    with QPainter(frame) as p:
        return mouse.render(p,action,t,t,0,(0,0),side,1)

mouse_frames = (
    ('正面待机','idle',0),('自然坐姿','sit',500),('歪头','tilt',500),
    ('左右张望','glance',530),('咔嚓啃零食','nibble_cheese',910),
    ('碎步走路','walk',785),('拎起挣扎','carry',737),('安详打盹','nap',2160))
for suffix,bg,fg in (('', '#fffaf1','#593c2c'),('_dark','#181a1f','#fff3d6')):
    review.fill(QColor(bg))
    with QPainter(review) as painter:
        painter.setFont(font)
        painter.setPen(QColor(fg))
        for i,(label,action,t) in enumerate(mouse_frames):
            x,y=580*(i%4),818*(i//4)
            painter.drawImage(x,y,draw(action,t,scale=1))
            painter.drawText(x,y+740,580,66,Qt.AlignCenter,label)
    dest=Path(os.environ['TEMP'])/f'milk_mouse_studio_review{suffix}.png'
    assert review.save(str(dest))
    print(dest,flush=True)
    if suffix:
        for i,(_,action,t) in enumerate(mouse_frames):
            x,y=580*(i%4),818*(i//4)
            tile=review.copy(x,y,580,735)
            # Blue stays low on yellow clay and charcoal, including antialiased edges.
            assert max(bytes(tile.constBits())[::4])<205,action
            if action in ('idle','sit'):
                # Probe the bridge and both cheeks below the sockets, above the smile.
                drop=mouse_pose(action,t)[0]
                for x in (227,260,290,320,353):
                    y0=round(715+(411+drop-1137)*.605)
                    values=[tile.pixelColor(x,row).green() for row in range(y0,y0+18)]
                    assert max(abs(a-b) for a,b in zip(values,values[1:]))<=4,(action,x,values)

for action in ('idle','sit','nap','walk','carry','land','pat','nuzzle','tickle',
               'protest','tilt','nod','glance','stretch','wave','bounce','nibble_cheese'):
    duration=DURATION.get(action,2400)
    for side in (-1,1):
        for t in range(0,duration,24):
            frame=QImage(290,380,QImage.Format_ARGB32_Premultiplied)
            frame.fill(Qt.transparent)
            with QPainter(frame) as p:
                p.scale(.5,.5)
                pose=pet.art.render(p,action,t,t,0,(0,0),side,1)
            alpha=bytes(frame.constBits())[3::4]
            assert not any(alpha[:290]+alpha[-290:]+alpha[::290]+alpha[289::290]),(action,t,side)
            assert frame.pixelColor(145,190).alpha()>240,(action,t)
    start=monotonic()
    for i in range(120):
        draw(action,i*duration//120)
    elapsed=(monotonic()-start)*1000/120
    print('milk_mouse',action,'%.3f ms/frame (290x380)'%elapsed,flush=True)
    assert elapsed<6,(action,elapsed)


photo=QImage(str(HERE.parent/'Milk_Frog_Family/milk-mouse-front-v1.png'))
front=draw('idle',0,scale=1)
for x,y in ((540,365),(756,368),(647,278),(407,223),(894,219),(645,790),(504,1103)):
    original=photo.pixelColor(x,y).getRgb()
    actual=front.pixelColor(round(290+(x-647)*.605),round(715+(y-1137)*.605)).getRgb()
    assert max(abs(a-b) for a,b in zip(original,actual))<15,(x,y,original,actual)
assert front.pixelColor(200,712).alpha()>240 and not front.pixelColor(200,716).alpha()

for side in (-1,1):
    assert mouse_pose('walk',785,side)[4]==side
    assert mouse_pose('walk',2070,side)[4]==0
assert mouse_pose('glance',530)[6]<0<mouse_pose('glance',1330)[6]
assert all(abs(mouse_pose('glance',t)[3])<=4 for t in range(0,1901,40))
for t in (520,910,1320,1550):
    pose=mouse_pose('nibble_cheese',t)
    assert pose[5]==1 and pose[7]>0 and pose[9]==1
for t in (752,1750):
    assert mouse_pose('nibble_cheese',t)[5]==0
print('Milk mouse portrait, gaze, blinks and walk transitions passed')

# Exercise real Qt loading and transport without changing the user's preferences.
assert set(SIGNATURES) == {'dance','wag_hop','wobble_hatch','nibble_cheese','splash_wave','boss_spin'}
pet.act('idle')
pet.sitting=False
pet.seat=pet.seat_progress=0
pet.sound=True
pet.follow=pet.play=False
pet.show()
for key,(_,action,_,duration) in FAMILY.items():
    pet.set_character(key)
    file = ASSETS/'sounds'/f'{action}.wav'
    with wave.open(str(file),'rb') as wav:
        assert wav.getsampwidth()==2 and any(wav.readframes(wav.getnframes()))
    pet.sources[action]=QUrl.fromLocalFile(str(file))
    pet.load_effect(action)
    for interrupt in ('switch','mute','quiet','hide'):
        pet.act(action)
        clip=pet.clips[action]
        assert pet.timer.interval()==16
        for _ in range(100):
            if clip.isPlaying():
                break
            QTest.qWait(10)
        assert clip.source()==pet.sources[action] and clip.status()==QSoundEffect.Status.Ready
        assert clip.isPlaying() and clip.volume()>0, (key,action,interrupt)
        if action=='boss_spin':
            bubble=pet.speech
            assert isinstance(bubble,PetSpeechBubble) and bubble.isVisible()
            assert bubble.text=='本小姐就是豆奶啦'
            assert pet.screen().availableGeometry().contains(bubble.geometry())
        if interrupt=='switch':
            pet.act('nod')
        elif interrupt=='mute':
            pet.sound=False
        elif interrupt=='quiet':
            pet.quiet=True
        else:
            pet.hide()
        QTest.qWait(30)
        assert not clip.isPlaying(),(key,interrupt)
        if interrupt!='mute':
            assert pet.speech is None
        pet.quiet=False
        pet.sound=True
        pet.show()
    print(key,action,'Qt playback and interruption passed',flush=True)
pet.sound=False
pet.act('boss_spin')
QTest.qWait(350)
assert pet.speech is not None
QTest.qWait(2200)
assert pet.speech is None and not pet.findChildren(PetSpeechBubble)
pet.hide()

pet.set_character('milk_capy')
states = ('idle','sit','nap','walk','carry','land','pat','nuzzle','tickle',
          'protest','tilt','nod','glance','stretch','wave','bounce','splash_wave')
for action in states:
    duration = DURATION.get(action,4400)
    step = 1 if action in ('tickle','splash_wave') else 16
    for side in (-1,1) if step>1 else (1,):
        for t in range(0,duration+1,step):
            frame=QImage(232,304,QImage.Format_ARGB32_Premultiplied)
            frame.fill(Qt.transparent)
            with QPainter(frame) as p:
                p.scale(.4,.4)
                if action=='bounce':
                    p.translate(290,380)
                    p.scale(.91,1.0405) if side>0 else p.scale(1.0405,.91)
                    p.translate(-290,-380)
                pet.art.render(p,action,t,t,0,(0,0),side,1)
            alpha=frame.constBits()[3::4]
            border=bytes(alpha[:464])+bytes(alpha[-464:])+b''.join(
                bytes(alpha[x::232]) for x in (0,1,230,231))
            assert not any(border),(action,t,side)

review=QImage(928,680,QImage.Format_RGB32)
review.fill(QColor('#f1f7f5'))
with QPainter(review) as p:
    p.setPen(QColor('#27493e'))
    p.setFont(QFont('Microsoft YaHei UI',11,QFont.Bold))
    for row,(action,label,times) in enumerate([
            ('splash_wave','浪花摆尾',(510,920,1220,1550)),
            ('tickle','拍拍肚子',(0,95,205,275))]):
        for col,t in enumerate(times):
            x,y=232*col,340*row
            if (row+col)%2:
                p.fillRect(x,y,232,340,QColor('#fff9e9'))
            p.drawImage(x,y,draw(action,t,scale=.4))
            p.drawText(x,y+304,232,32,Qt.AlignCenter,f'{label}   {t} ms')
dest=Path(os.environ['TEMP'])/'milk_capy_pat_belly_review.png'
assert review.save(str(dest))
print('Milk capy margins passed',dest)
