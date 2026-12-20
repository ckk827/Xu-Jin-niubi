"""Qt playback state and window transitions on an isolated profile. Requires audio output."""
import os
import sys
import uuid
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / "tests/.data" / ("audio-" + uuid.uuid4().hex)
folder.mkdir(parents=True)
os.environ.update(SOULBAND_PET_CONFIG=str(folder/"pet.ini"), SOULBAND_DB=str(folder/"test.sqlite3"))
sys.path.insert(0, str(root))
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtWidgets import QApplication, QMainWindow, QSystemTrayIcon
from PySide6.QtMultimedia import QSoundEffect
from PySide6.QtCore import Qt, QPoint, QUrl
from PySide6.QtTest import QTest
from companion import Companion
from frog_room import FrogRoom

app = QApplication([])
win = QMainWindow()
bridge = Companion(win, QSystemTrayIcon(win))
pet = bridge.pet
room = FrogRoom(pet)
win.setCentralWidget(room)
win.resize(600,600)
win.show()
pet.play = False
pet.sound = True
QTest.qWait(600)
assert all(c.status()==QSoundEffect.Status.Ready for c in pet.clips.values())
for i in range(8):
    bridge.room_visibility(True)
    win.showNormal()
    QTest.qWait(65)
    room.react("idle")
    QTest.mouseClick(room, Qt.LeftButton, pos=QPoint(300,320))
    QTest.qWait(45)
    assert room.action=="pat" and pet.clips["pat"].isPlaying(), i
    if i%2:
        win.showMinimized()
    else:
        win.hide()
    QTest.qWait(65)
    bridge.room_visibility(False)
    QTest.mouseClick(pet,Qt.LeftButton,pos=QPoint(pet.width()//2,round(pet.height()*.62)))
    QTest.qWait(45)
    assert pet.action=="tickle" and pet.clips["tickle"].isPlaying(), i
win.showNormal()
QTest.qWait(150)
for y, expected in [(320,"pat"),(320,"nuzzle"),(400,"tickle"),(400,"tickle"),(400,"protest")]:
    QTest.mouseClick(room,Qt.LeftButton,pos=QPoint(300,y))
    QTest.qWait(40)
    assert room.action==expected and pet.clips[expected].isPlaying(), (expected,room.action)
pet.clips["pat"].setSource(QUrl())
pet.play_effect("pat")
QTest.qWait(75)
assert pet.clips["pat"].isPlaying()
steps=[]
original_play=pet.play_effect
def observe(name):
    original_play(name)
    if name.startswith("step"):
        steps.append((name,pet.clips[name].isPlaying()))
pet.play_effect=observe
pet.act("walk",-1)
QTest.qWait(1100)
assert steps==[("step0",True),("step1",True),("step0",True)],steps
pet.act("idle")
steps.clear()
room.walk(490)
QTest.qWait(1100)
assert steps==[("step0",True),("step1",True),("step0",True)],steps
steps.clear()
pet.quiet=True
QTest.qWait(500)
assert steps and not any(playing for _,playing in steps),steps
steps.clear()
pet.quiet=False
pet.sound=False
pet.act("walk",1)
QTest.qWait(650)
assert steps and not any(playing for _,playing in steps),steps
steps.clear()
bridge.shutdown()
print("Playback state, 8 window cycles, taps, source recovery, footsteps and mute OK")
