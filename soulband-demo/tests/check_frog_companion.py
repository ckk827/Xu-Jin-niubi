"""Exercise the integrated shell without touching the user's preferences or DB."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtCore import QTimer, Qt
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
        action = next(a for a in menu.actions() if a.text() == label)
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
    QTest.qWait(200)
    QTimer.singleShot(100, click)
    QTest.mouseClick(pet, Qt.RightButton, pos=pet.rect().center())


def verify():
    window.close()
    QTest.qWait(150)
    assert not window.isVisible() and pet.isVisible()
    QTest.mouseDClick(pet, Qt.LeftButton, pos=pet.rect().center())
    QTest.mouseRelease(pet, Qt.LeftButton, pos=pet.rect().center())
    assert not window.isVisible() and pet.action == 'tickle'
    choose("打开宿伴主窗口")
    assert window.isVisible()
    choose("隐藏奶蛙")
    assert not pet.isVisible() and not pet.timer.isActive()
    bridge.toggle.trigger()
    assert pet.isVisible() and pet.timer.isActive()
    choose("退出宿伴和奶蛙")


QTimer.singleShot(100, verify)
QTimer.singleShot(5000, lambda: app.exit(1))
assert app.exec() == 0 and bridge.stopping and not pet.timer.isActive()
print("Companion close, double click, reopen, hide, restore and exit passed")
