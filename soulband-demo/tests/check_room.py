"""Exercise actual desktop navigation and room animation on disposable storage."""
import os, sys, uuid, socket
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
folder=root/'tests/.data'/('room-'+uuid.uuid4().hex)
folder.mkdir(parents=True)
os.environ.update(SOULBAND_DB=str(folder/'room.sqlite3'), SOULBAND_CACHE_CONFIG=str(folder/'cache.json'), SOULBAND_MILK_UI='1')
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtWidgets import QApplication,QStackedWidget,QSystemTrayIcon,QPushButton
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QUrl,QTimer,Qt,QPoint
from PySide6.QtTest import QTest
import desktop,storage
from companion import Companion
from member_mode import MemberMode
from qt_cache import attach_chooser
from desktop_launcher import stop_child

app=QApplication([])
def setup_room(s):
    s.update(mode='ollama',model='qwen3:8b',room_setup_pending=False,clock={'mode':'real'})
    s['tasks'] += [dict(id='t3',title='带走公共垃圾',owner='m2',due='今天',done=False),
                   dict(id='t4',title='补充洗手液',owner='m3',due='今天',done=True)]
    s['bills']=[dict(id='b1',title='垃圾袋',total_cents=1200,shares=[
        dict(member_id=m['id'],cents=300) for m in s['members']])]
storage.mutate(setup_room)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    desktop.URL='http://127.0.0.1:'+str(sock.getsockname()[1])
server=desktop.ensure_server()
try:
    stack=QStackedWidget()
    stack.resize(1360,1040)
    web=QWebEngineView()
    stack.addWidget(web)
    os.environ['SOULBAND_FIRST_RUN']='1'
    bridge=Companion(stack,QSystemTrayIcon(stack),trial=True)
    assert not bridge.pet.isVisible() and not bridge.pet.timer.isActive()
    bridge.toggle_pet()
    assert not bridge.pet.isVisible()
    first=storage.read()
    import app as host_app
    status=host_app.companion_status(first,'m1')
    bridge.sync('m1',dict(status,setup_pending=True))
    assert not bridge.pet.isVisible()
    bridge.sync('m1',dict(status,setup_pending=False))
    assert bridge.pet.isVisible()
    mode=MemberMode(stack,stack,web,desktop.URL,QTimer())
    mode.companion=bridge
    bridge.bind(mode)
    attach_chooser(web,stack,mode)
    stack.show()
    web.setUrl(QUrl(desktop.URL))
    for i in range(60):
        QTest.qWait(150)
        ready=[]
        web.page().runJavaScript("[...document.images].every(i=>i.complete && i.naturalWidth) ? document.querySelectorAll('.home-grid .task-line').length : 0",ready.append)
        QTest.qWait(80)
        if ready != [3]:continue
        QTest.qWait(650)
        stack.grab().save(str(folder/'home.png'))
        web.page().runJavaScript("document.querySelector('[data-action=home-bill]').click()")
        QTest.qWait(120)
        result=[]
        web.page().runJavaScript("document.querySelector('dialog[open]')?.innerText",result.append)
        QTest.qWait(120)
        assert result and '¥3.00' in result[0]
        web.page().runJavaScript("document.querySelector('dialog[open]').close()")
        web.page().runJavaScript("""{
          const input=document.querySelector('#home-draft');
          if(input){input.value='今天谁值日？';input.form.requestSubmit()}
        }""")
        break
    else:raise AssertionError('Dashboard images or tasks failed to load')
    QTest.qWait(600)
    print(folder,flush=True)
    stack.grab().save(str(folder/'room.png'))
    assert bridge.chat and bridge.chat.isVisible() and not bridge.chat.isWindow()
    assert not bridge.pet.isVisible() and not bridge.pet.timer.isActive()
    assert bridge.chat.entry.text()=='今天谁值日？'
    assert not bridge.chat.chat_model.isVisible()
    bridge.chat.model_toggle.click()
    assert bridge.chat.chat_model.isVisible()
    bridge.chat.model_toggle.click()
    room=bridge.chat.room
    from unittest.mock import Mock
    music=Mock()
    music.isPlaying.return_value=False
    bridge.pet.clips["dance"]=music
    bridge.pet.sound=True
    QTest.mouseClick(room.dance_button,Qt.LeftButton)
    music.play.assert_called_once()
    assert room.timer.interval()==16
    room.grab()
    room.react("idle")
    music.stop.assert_called_once()
    QTest.mouseClick(room.dance_button,Qt.LeftButton)
    assert room.action=="dance"
    assert not bridge.chat.windowIcon().pixmap(32,32).isNull()
    clip=Mock()
    bridge.pet.clips={'pat':clip,'tickle':clip,'nuzzle':clip}
    bridge.pet.sound=True
    touch=QPoint(round(room.x*room.width()/600),round(room.height()*.81-min(room.width(),room.height())*.23))
    QTest.mouseClick(room,Qt.LeftButton,pos=touch)
    clip.play.assert_called_once()
    bridge.pet.quiet=True
    QTest.mouseClick(room,Qt.LeftButton,pos=touch)
    clip.play.assert_called_once()
    bridge.pet.quiet=False
    QTest.mouseClick(room,Qt.LeftButton,pos=QPoint(30,room.height()-40))
    QTest.qWait(2300)
    assert room.x<200
    bridge.chat.replied.emit('nod')
    assert room.action=='nod'
    for width,height in [(800,650),(1650,940)]:
        stack.resize(width,height)
        QTest.qWait(450)
        assert bridge.chat.geometry().right()<web.width()
        assert bridge.chat.geometry().bottom()<web.height()
        assert room.isVisible() and not bridge.pet.isVisible()
    bridge.chat.entry.setText('private test')
    web.page().runJavaScript("document.querySelector('.nav [data-page=affairs]').click()")
    QTest.qWait(300)
    assert stack.currentWidget() is web and not room.timer.isActive() and not bridge.chat.entry.text()
    assert bridge.pet.isVisible() and bridge.pet.timer.isActive()
    bridge.pet.act('pat')
    assert clip.play.call_count>=2
    bridge.hide_pet()
    web.page().runJavaScript("document.querySelector('.nav [data-page=private]').click()")
    QTest.qWait(350)
    assert room.isVisible() and not bridge.pet.isVisible()
    bridge.leave_room()
    assert not bridge.pet.isVisible()
    bridge.open_chat()
    assert bridge.chat.isWindow() and bridge.chat.isVisible()
    bridge.chat.close()
    assert not bridge.pet.isVisible()
    bridge.toggle_pet()
    bridge.open_chat()
    assert not bridge.pet.isVisible()
    bridge.chat.close()
    assert bridge.pet.isVisible()
    bridge.shutdown()
    print('room OK')
finally:
    if server:stop_child(server)
