"""Exercise actual demo APIs and capture the resulting Qt widgets in an isolated DB."""
import os, sys, uuid
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
folder=root/'tests'/'.data'/('pet-events-'+uuid.uuid4().hex)
folder.mkdir(parents=True)
os.environ.update(SOULBAND_DB=str(folder/'test.sqlite3'),SOULBAND_INITIAL_MODE='demo',
                  SOULBAND_CACHE_CONFIG=str(folder/'cache.json'))
from fastapi.testclient import TestClient
import app
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtWidgets import QApplication,QMainWindow,QSystemTrayIcon
from PySide6.QtGui import QPainter,QImage,QColor,QFont
from PySide6.QtCore import Qt,QRect
from PySide6.QtTest import QTest
from companion import Companion

client=TestClient(app.app,client=('127.0.0.1',12345))
qt=QApplication([])
win=QMainWindow()
bridge=Companion(win,QSystemTrayIcon(win),trial=True)
pet=bridge.pet
preview='--preview' in sys.argv
if preview:
    pet.move(pet.screen().availableGeometry().center()-pet.rect().center())
    pet.follow=pet.play=False
sheet=QImage(1280,464,QImage.Format_ARGB32_Premultiplied)
sheet.fill(QColor('#f8f7ef'))

def refresh():
    state=client.get('/api/state').raise_for_status().json()
    bridge.sync('m1',state['identity']['companion'])
    return state

def capture(i,label,action,delay):
    assert pet.action==action,pet.action
    QTest.qWait(delay)
    with QPainter(sheet) as p:
        p.setRenderHint(QPainter.Antialiasing)
        x=i*320
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(['#e2efe7','#ffedbf','#fce5e4','#e8e7f7'][i]))
        p.drawRoundedRect(x+8,10,304,444,26,26)
        p.setPen(QColor('#234f44'))
        p.setFont(QFont('Microsoft YaHei',13,QFont.Bold))
        p.drawText(QRect(x,22,320,38),Qt.AlignCenter,label)
        if bridge.bubble.isVisible():
            b=bridge.bubble.grab()
            p.drawPixmap(x+160-bridge.bubble.width()//2,76,b)
        p.drawPixmap(x+160-pet.width()//2,138,pet.grab())
    if preview:
        QTest.qWait(3800-delay)
    bridge.bubble.hide()
    pet.act('idle')
    QTest.qWait(160)

QTest.qWait(200)
refresh()
assert bridge.destination=='affairs'
capture(0,'今日待办','tilt',370)
refresh()
assert not bridge.bubble.isVisible()
client.post('/api/proposals/generate').raise_for_status()
proposal=refresh()['proposals'][-1]['id']
assert bridge.destination=='agreement'
capture(1,'公约待审核','glance',450)
client.post('/api/tasks/t1/toggle').raise_for_status()
refresh()
capture(2,'完成任务','tickle',370)
for i in range(1,5):
    client.post(f'/api/proposals/{proposal}/approve',headers={'X-Member-Id':f'm{i}'}).raise_for_status()
refresh()
assert pet.quiet and not bridge.bubble.isVisible()
capture(3,'安静时段','nap',2100)
client.put('/api/clock',json={'date':'2026-10-28','time':'07:00'}).raise_for_status()
refresh()
assert not pet.quiet
bridge.shutdown()
out=root.parent/'output'/'frog-qt-compare'
out.mkdir(exist_ok=True,parents=True)
assert sheet.save(str(out/'companion-events.png'))
print('Duty, dedup, draft, completion, quiet interval and end passed')
