"""Exercise the integrated shell without touching the user's preferences or DB."""
from pathlib import Path
import uuid
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QPainter, QPixmap, QColor
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon
from PySide6.QtTest import QTest
from companion import Companion

app = QApplication([])
window = QMainWindow()
tray = QSystemTrayIcon(window)
bridge = Companion(window, tray, trial=True)
pet = bridge.pet
window.show()


def choose(label):
    def click():
        menu = app.activePopupWidget()
        def press(title):
            item = next(i for i in menu.items if i.accessibleName() == title)
            QTest.mouseClick(item, Qt.LeftButton, pos=item.rect().center())
        if label.startswith("退出"):
            press("奶蛙偏好")
        if label == "坐下":
            press("陪我玩")
        press(label)
    QTest.qWait(200)
    QTimer.singleShot(100, click)
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())


def inspect_menu():
    menu = app.activePopupWidget()
    folder = Path(__file__).parent / '.data' / ('bubbles-' + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    print(folder, flush=True)

    def press(label):
        item = next(i for i in menu.items if i.accessibleName() == label)
        QTest.mouseClick(item, Qt.LeftButton, pos=item.rect().center())
        QTest.qWait(220)

    def snap(name):
        assert menu.area.contains(menu.geometry())
        bounds = pet.geometry().united(menu.geometry()).adjusted(-22,-22,22,22)
        pix = QPixmap(bounds.size())
        pix.fill(QColor('#202725'))
        with QPainter(pix) as painter:
            for widget in [pet,menu]:
                painter.drawPixmap(widget.pos()-bounds.topLeft(),widget.grab())
        pix.save(str(folder / (name+'.png')))

    try:
        snap('main')
        press('寝室事务')
        snap('dorm')
        press('返回')
        press('奶蛙偏好')
        press('自主散步')
        assert pet.stroll
        press('自主散步')
        snap('prefs')
        press('奶蛙大小')
        press('75%')
    finally:
        if menu.isVisible():menu.reject()


def verify():
    window.close()
    QTest.qWait(150)
    assert not window.isVisible() and pet.isVisible()
    QTest.mouseDClick(pet, Qt.LeftButton, pos=pet.rect().center())
    QTest.mouseRelease(pet, Qt.LeftButton, pos=pet.rect().center())
    assert not window.isVisible() and pet.action == 'tickle'
    QTimer.singleShot(350, inspect_menu)
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())
    assert pet.percent==75 and not pet.menu_open
    pet.move(pet.screen().availableGeometry().topLeft())
    pet.act('walk',1)
    start=pet.start
    samples=[]
    def watch_walk():
        menu=app.activePopupWidget()
        for _ in range(2):
            QTest.qWait(200)
            samples.append((pet.action,pet.start,pet.x(),menu.pos()))
        menu.reject()
    QTimer.singleShot(150,watch_walk)
    QTest.mouseClick(pet,Qt.RightButton,pos=pet.rect().center())
    assert all(row[:2]==('walk',start) for row in samples)
    assert samples[1][2]>samples[0][2] and samples[1][3]==samples[0][3]
    def check_left():
        menu=app.activePopupWidget()
        assert not menu.left and menu.area.contains(menu.geometry())
        next(i for i in menu.items if i.accessibleName()=='陪我玩').click()
        QTest.qWait(200)
        assert menu.area.contains(menu.geometry())
        next(i for i in menu.items if i.accessibleName()=='歪头').click()
    QTimer.singleShot(250, check_left)
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())
    assert pet.action=='tilt'
    tilt_start=pet.start
    def reopen_play(back):
        menu = app.activePopupWidget()
        try:
            assert menu.page == 'play'
            if back:
                next(i for i in menu.items if i.accessibleName()=='返回').click()
                assert menu.page == 'main'
        finally:
            QTest.keyClick(menu,Qt.Key_Escape)
    QTimer.singleShot(250, lambda: reopen_play(False))
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())
    assert pet.resume_play_menu
    assert pet.action=='tilt' and pet.start==tilt_start
    QTimer.singleShot(250, lambda: reopen_play(True))
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())
    assert pet.isVisible() and not pet.menu_open and not pet.resume_play_menu
    choose("打开宿伴")
    assert window.isVisible()
    choose("隐藏奶蛙")
    assert not pet.isVisible() and not pet.timer.isActive()
    bridge.toggle.trigger()
    assert pet.isVisible() and pet.timer.isActive()
    choose("退出宿伴和奶蛙")


QTimer.singleShot(100, verify)
QTimer.singleShot(12000, lambda: app.exit(1))
assert app.exec() == 0 and bridge.stopping and not pet.timer.isActive()
print("Companion close, double click, reopen, hide, restore and exit passed")
