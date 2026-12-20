from frog import *
from PySide6.QtGui import QImage,QColor
from PySide6.QtTest import QTest

app=QApplication([])
pet=Frog(trial=True)
pet.show()
QTest.qWait(100)
out=HERE.parent/'output/frog-qt-compare'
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
        assert frame.save(str(out/f'qt-{i}.png'))
        for j,img in enumerate([QImage(str(out/f'frog-{ref}.png')),frame]):
            painter.drawImage(55+198*i,40+310*j,img.scaled(192,252,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        painter.drawText(130+198*i,318,['站立','摸头','戳肚子','打盹','走路','坐下'][i])
    painter.drawText(10,150,'WPF')
    painter.drawText(10,460,'Qt')
assert sheet.save(str(out/'compare.png'))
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
