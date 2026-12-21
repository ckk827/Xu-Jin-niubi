"""Exercise actual desktop navigation and room animation on disposable storage."""
import os, sys, uuid, socket, json, sqlite3, time
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
folder=root/'tests/.data'/('room-'+uuid.uuid4().hex)
folder.mkdir(parents=True)
os.environ.update(SOULBAND_DB=str(folder/'room.sqlite3'), SOULBAND_CACHE_CONFIG=str(folder/'cache.json'), SOULBAND_MILK_UI='1')
from qt_runtime import prepare_qt_runtime
prepare_qt_runtime()
from PySide6.QtWidgets import QApplication,QStackedWidget,QSystemTrayIcon,QPushButton,QLabel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtCore import QUrl,QTimer,Qt,QPoint,QRectF
from PySide6.QtTest import QTest
import desktop,storage
from companion import Companion
from member_mode import MemberMode
from qt_cache import attach_chooser
from desktop_launcher import stop_child

app=QApplication([])
def setup_room(s):
    s.update(starter_steps=['settings'],mode='ollama',model='qwen3:8b',room_setup_pending=False,clock={'mode':'real'})
    s['tasks'] += [dict(id='t3',title='带走公共垃圾',owner='m2',due='今天',done=False),
                   dict(id='t4',title='补充洗手液',owner='m3',due='今天',done=True)]
    s['bills']=[dict(id='b1',title='垃圾袋',total_cents=1200,shares=[
        dict(member_id=m['id'],cents=300) for m in s['members']])]
storage.mutate(setup_room)
conn=sqlite3.connect(storage.DB_PATH,timeout=10)
try:
    conn.execute("""CREATE TABLE IF NOT EXISTS frog_memories (
        id TEXT PRIMARY KEY, owner TEXT NOT NULL, kind TEXT NOT NULL,
        text TEXT NOT NULL, recipients TEXT NOT NULL, expires INTEGER, updated REAL NOT NULL)""")
    conn.executemany("INSERT OR REPLACE INTO frog_memories VALUES (?,?,?,?,?,?,?)",[
        ("room-memory-demo","m1","room","我们一起在窗边种了荷叶",'[]',None,time.time()),
        ("personal-memory-demo","m1","personal","这是只属于我的私人小秘密",'[]',None,time.time()),
        ("short-memory-demo","m2","short","这是只告诉一诺的短期安排",'["m1"]',int(time.time())+3600,time.time()),
    ])
    conn.commit()
finally:
    conn.close()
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
        stack.activateWindow()
        QTest.qWait(350)
        from Milk_Frog_Qt.bubble_menu import BubbleMenu
        bridge.pet.growth = {"level": 3, "xp": 60}
        menu = BubbleMenu(bridge.pet, bridge.pet.geometry().center())
        menu.show()
        QTest.qWait(200)
        menu.set_level_visible(True)
        assert menu.level.isVisible() and "Lv.3" in menu.level.text()
        menu.set_level_visible(False)
        assert not menu.level.isVisible()
        menu.set_level_visible(True)
        menu.close()
        assert not menu.level.isVisible() and bridge.pet.timer.isActive()
        stack.activateWindow()
        QTest.qWait(200)
        stack.grab().save(str(folder/'home.png'))
        # Hit the real launcher at its screen position while the cover is breathing.
        for selector in ['.guide-launch','.manual-close']*4:
            rect=[]
            web.page().runJavaScript(f'''(()=>{{
              const r=document.querySelector("{selector}")?.getBoundingClientRect();
              return r ? JSON.stringify([r.left+r.width/2,r.top+r.height/2]) : '';
            }})()''',rect.append)
            QTest.qWait(100)
            assert rect and rect[0], (selector,rect)
            point=QPoint(*map(round,json.loads(rect[0])))
            QTest.mouseClick(web.focusProxy() or web,Qt.LeftButton,Qt.NoModifier,point)
            QTest.qWait(180)
        visible=[]
        web.page().runJavaScript("!!document.querySelector('.guide-launch')",visible.append)
        QTest.qWait(100)
        assert visible==[True],visible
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
    button=room.dance_button
    assert not button.toolTip() and not button.hitButton(QPoint(2,2))
    assert room.background.size()==room.size()*room.devicePixelRatioF()
    assert room.background.devicePixelRatioF()==room.devicePixelRatioF()
    old_items=(room.bed,room.computer,room.dance_button,room.balcony)
    new_items=(room.duty_note,room.memory_album)
    fx=300*room.width()/600
    fy=470*room.height()/600
    fs=min(room.width(),room.height())/600
    frog_default=QRectF(fx-135*fs,fy-265*fs,270*fs,290*fs).toAlignedRect()
    for item in new_items:
        assert item.isVisible() and item.geometry().width()>0 and item.geometry().height()>0
        assert item.accessibleName()
        assert not item.geometry().intersects(frog_default), (item.accessibleName(),item.geometry(),frog_default)
        for old in old_items:
            assert not item.geometry().intersects(old.geometry()), (item.accessibleName(),old.accessibleName(),item.geometry(),old.geometry())
        assert item.hitButton(item.rect().center())
    assert not room.duty_note.geometry().intersects(room.memory_album.geometry())
    room_timers=[t for t in room.findChildren(QTimer) if t.parent() is room]
    assert len(room_timers)==2 and any(t is room.timer for t in room_timers) and any(t is room.light_timer for t in room_timers), room_timers
    from frog_room import duty_entries, filter_room_memories
    mixed=[
        dict(id="r1",owner="m1",kind="room",text="公共回忆"),
        dict(id="p1",owner="m1",kind="personal",text="私人秘密"),
        dict(id="s1",owner="m2",kind="short",text="短期秘密"),
    ]
    filtered=filter_room_memories(mixed)
    assert filtered==[dict(id="r1",owner="m1",kind="room",text="公共回忆")], filtered
    assert all(row["kind"]=="room" for row in filtered)
    assert all(row["text"] not in ("私人秘密","短期秘密") for row in filtered)
    tuple_rows=[("r2","m3","room","寝室团聚"),("p2","m3","personal","私人旧事"),("s2","m3","short","短期安排")]
    assert [row["text"] for row in filter_room_memories(tuple_rows)]==["寝室团聚"]
    sample_state={"members":[{"id":"m1","name":"小林"}],"tasks":[
        {"id":"x","title":"倒垃圾","owner":"m1","due":"今天","done":False},
        {"id":"y","title":"明天任务","owner":"m1","due":"明天","done":False},
        {"id":"z","title":"扫地","owner":"m1","due":"2026-10-28","done":True}]}
    assert duty_entries(sample_state,"2026-10-28")==[
        {"title":"倒垃圾","owner":"小林","done":False},
        {"title":"扫地","owner":"小林","done":True}]
    QTest.mouseMove(stack.windowHandle(),room.mapTo(stack,QPoint(12,12)))
    QTest.qWait(80)
    assert room.childAt(button.geometry().center()) is button
    QTest.mouseMove(stack.windowHandle(),button.mapTo(stack,button.rect().center()))
    QTest.qWait(420)
    assert button.highlight and room.speaker is button, (button.underMouse(),button.isVisible(),button.geometry(),room.size())
    room.grab().save(str(folder/"hover.png"))
    QTest.mouseMove(stack.windowHandle(),room.mapTo(stack,QPoint(12,12)))
    QTest.qWait(100)
    assert not button.highlight and room.speaker is None
    from unittest.mock import Mock, patch
    music=Mock()
    music.isPlaying.return_value=False
    bridge.pet.clips["dance"]=music
    bridge.pet.sound=True
    QTest.mouseClick(room.dance_button,Qt.LeftButton)
    assert room.phase=="approach" and not music.play.called and room.speaker is None
    for phase in ("pickup","carry","perform"):
        QTest.qWait(room.duration+100)
        assert room.phase==phase,room.phase
        room.grab().save(str(folder/(phase+".png")))
    music.play.assert_called_once()
    assert room.timer.interval()==16
    room.grab()
    room.react("idle")
    music.stop.assert_called_once()
    QTest.mouseClick(room.dance_button,Qt.LeftButton)
    assert room.phase=="approach"
    for _ in range(3):
        room.start -= room.duration+1
        room.step()
    assert room.action=="dance"
    room.start -= 11200
    room.step()
    room.grab().save(str(folder/"return.png"))
    room.start -= 12000
    room.step()
    assert room.action=="idle" and room.dance_button.isVisible()
    room.grab().save(str(folder/"pond.png"))
    computer=room.computer
    assert not computer.toolTip() and not computer.hitButton(QPoint(2,2))
    QTest.mouseMove(stack.windowHandle(),computer.mapTo(stack,computer.rect().center()))
    for _ in range(20):
        QTest.qWait(60)
        if room.speaker is computer:break
    assert room.speaker is computer
    room.grab().save(str(folder/"desktop-hover.png"))
    QTest.mouseClick(computer,Qt.LeftButton)
    assert room.phase=="desk" and not button.isVisible()
    for phase in ("mount","playing","dismount","return",None):
        room.start -= room.duration+1
        room.step()
        assert room.phase==phase,room.phase
        if phase=="playing":
            QTest.qWait(360)
            room.grab().save(str(folder/"computer.png"))
    assert computer.isVisible() and button.isVisible() and room.x==300
    computer.click()
    room.advance()
    room.advance()
    bridge.chat.replied.emit("nod")
    assert room.phase=="dismount"
    room.advance()
    assert room.action=="nod" and room.phase is None
    room.walk(300,470)
    room.advance()
    bed=room.bed
    pillow=QPoint(round(room.width()*200/1254),round(room.height()*180/1254))
    assert bed.hitButton(bed.mapFrom(room,pillow)) and not bed.hitButton(QPoint(2,2))
    QTest.mouseMove(stack.windowHandle(),room.mapTo(stack,pillow))
    QTest.qWait(410)
    assert room.speaker is bed
    room.grab().save(str(folder/"bed-hover.png"))
    QTest.mouseClick(stack.windowHandle(),Qt.LeftButton,pos=room.mapTo(stack,pillow))
    assert room.phase=="bedside" and not computer.isVisible()
    for phase in ("climb","tuck","sleep","wake","descend","return",None):
        room.start -= room.duration+1
        room.step()
        assert room.phase==phase,room.phase
        if phase in ("climb","tuck","sleep"):
            room.start -= int(.5*room.duration)
            room.step()
            room.grab().save(str(folder/f"{phase}.png"))
    assert room.x==300 and computer.isVisible() and bed.isVisible()
    bed.click()
    room.advance()
    room.start -= 900
    before=room.position()
    bridge.chat.replied.emit("nod")
    assert room.phase=="descend" and abs(room.position()[1]-before[1])<10
    room.advance()
    assert room.action=="nod"
    bed.click()
    for _ in range(3):
        room.advance()
    QTest.mouseClick(room,Qt.LeftButton,pos=pillow)
    assert room.phase=="wake"
    for _ in range(3):
        room.advance()
    assert room.phase is None and room.x==300
    bed.click()
    for _ in range(3):
        room.advance()
    QTest.mouseClick(room,Qt.LeftButton,pos=QPoint(30,room.height()-40))
    assert room.phase=="wake"
    room.advance()
    room.advance()
    assert room.phase is None and room.action=="walk" and room.target==100
    room.walk(300,470)
    room.advance()
    balcony=room.balcony
    assert balcony.hitButton(balcony.rect().center()) and not balcony.hitButton(QPoint(3,3))
    assert room.light_timer.isActive()
    room.set_light(12)
    QTest.mouseMove(stack.windowHandle(),balcony.mapTo(stack,balcony.rect().center()))
    QTest.qWait(410)
    assert room.speaker is balcony
    room.grab().save(str(folder/"balcony.png"))
    QTest.mouseClick(balcony,Qt.LeftButton)
    assert room.phase=="door" and all(not item.isVisible() for item in room.items)
    room.advance()
    assert room.phase=="watch"
    room.start -= 2700
    for hour,name in ((12,"day"),(18,"sunset"),(23,"night")):
        room.set_light(hour)
        room.grab().save(str(folder/f"{name}.png"))
        key=room.background.cacheKey()
        room.grab()
        assert room.background.cacheKey()==key
    room.advance()
    assert room.phase=="return"
    room.advance()
    assert all(item.isVisible() for item in room.items)
    balcony.click()
    room.advance()
    room.start -= 1200
    bridge.chat.replied.emit("nod")
    assert room.phase=="watch"
    room.start -= 750
    room.step()
    assert room.action=="nod" and room.phase is None
    room.refresh_light()
    room.walk(300,470)
    room.advance()
    # Exercise autonomous decisions without waiting for wall-clock minutes.
    QTest.mouseMove(stack.windowHandle(),room.mapTo(stack,room.rect().center()))
    QTest.qWait(60)
    old_play,old_stroll=bridge.pet.play,bridge.pet.stroll
    bridge.pet.play=True
    bridge.pet.stroll=False
    assert room.visit_weights(23)[0]==0 and room.visit_weights(8)[2]==0
    def due():
        room.next_move=room.next_visit=0
        room.step()
    bridge.pet.quiet=True
    due()
    assert room.action=="idle" and not room.phase
    bridge.pet.quiet=False
    bridge.chat.entry.setText("draft")
    due()
    assert not room.phase
    bridge.chat.entry.clear()
    bridge.pet.play=False
    due()
    assert room.action=="idle" and not room.phase
    bridge.pet.stroll=True
    due()
    assert room.action=="walk" and room.autonomous
    bridge.pet.stroll=False
    room.step()
    assert room.action=="idle"
    bridge.pet.play=True
    with patch("frog_room.random.choices",return_value=[1]):
        due()
    assert room.phase=="door" and room.autonomous and room.visit_weights(18)[1]==0
    room.advance()
    QTest.keyClicks(bridge.chat.entry,"hi")
    assert not room.autonomous and room.pending==("idle",None)
    bridge.chat.entry.clear()
    room.advance()
    assert room.phase is None and room.action=="idle"
    with patch("frog_room.random.choices",return_value=[2]):
        due()
    for _ in range(3):
        room.advance()
    assert room.phase=="sleep"
    bridge.chat.replied.emit("nod")
    assert room.phase=="wake"
    room.advance()
    room.advance()
    assert room.action=="nod" and not room.autonomous
    room.advance()
    with patch("frog_room.random.choices",return_value=[0]):
        due()
    for _ in range(5):
        room.advance()
    assert room.action=="idle" and not room.autonomous and room.next_visit>room.start
    bridge.chat.queue=Mock()
    due()
    assert room.action=="tilt"
    room.advance()
    due()
    assert room.action=="idle" and not room.phase
    bridge.chat.queue=None
    room.step()
    assert not room.listened
    bridge.pet.play,bridge.pet.stroll=old_play,old_stroll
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
    assert room.action=="walk"
    QTest.qWait(room.duration+250)
    assert room.x<200
    bridge.chat.replied.emit('nod')
    assert room.action=='nod'
    room.duty_note.click()
    QTest.qWait(80)
    duty=room.duty_dialog
    assert duty is not None and duty.isVisible()
    duty_text="\n".join(label.text() for label in duty.findChildren(QLabel))
    assert "今日值日便签" in duty_text
    assert "带走公共垃圾" in duty_text and "补充洗手液" in duty_text
    assert "已完成" in duty_text and "待完成" in duty_text
    assert "核对本周公共用品清单" not in duty_text
    members={m["id"]:m["name"] for m in storage.read()["members"]}
    assert members["m2"] in duty_text and members["m3"] in duty_text
    go_buttons=[b for b in duty.findChildren(QPushButton) if b.text()=="去共同生活查看"]
    assert len(go_buttons)==1
    with patch.object(bridge,"leave_room") as leave_room:
        go_buttons[0].click()
        QTest.qWait(40)
        leave_room.assert_called_once_with("affairs")
    assert room.duty_dialog is None
    with patch("frog_room.load_today_duty",side_effect=RuntimeError("test")):
        room.duty_note.click()
        QTest.qWait(60)
        duty=room.duty_dialog
        assert duty is not None
        assert "暂时读不到今日轮值" in "\n".join(label.text() for label in duty.findChildren(QLabel))
        duty.close()
        QTest.qWait(30)
    room.memory_album.click()
    QTest.qWait(60)
    album=room.album_dialog
    assert album is not None and album.isVisible()
    album_text="\n".join(label.text() for label in album.findChildren(QLabel))
    assert "我们一起在窗边种了荷叶" in album_text
    assert "这是只属于我的私人小秘密" not in album_text
    assert "这是只告诉一诺的短期安排" not in album_text
    album.close()
    QTest.qWait(30)
    with patch("frog_room.load_room_memories",return_value=[]):
        room.memory_album.click()
        QTest.qWait(60)
        album=room.album_dialog
        assert album is not None
        assert "还没有共享的寝室回忆，去聊天里保存并公开给寝室吧" in "\n".join(label.text() for label in album.findChildren(QLabel))
        album.close()
        QTest.qWait(30)
    for width,height in [(800,650),(1650,940)]:
        stack.resize(width,height)
        QTest.qWait(450)
        assert bridge.chat.geometry().right()<web.width()
        assert bridge.chat.geometry().bottom()<web.height()
        assert room.isVisible() and not bridge.pet.isVisible()
    bridge.chat.entry.setText('private test')
    web.page().runJavaScript("document.querySelector('.nav [data-page=affairs]').click()")
    QTest.qWait(300)
    assert stack.currentWidget() is web and not room.timer.isActive() and not room.light_timer.isActive() and not bridge.chat.entry.text()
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
    bridge.sync('locked',dict(setup_pending=True))
    assert bridge.waiting and not bridge.pet.isVisible()
    storage.mutate(lambda state: state.update(profile_ready=True))
    web.page().runJavaScript("void api('/local-account/password','POST',{password:crypto.getRandomValues(new Uint32Array(4)).join(0)})")
    for _ in range(40):
        QTest.qWait(100)
        if mode.local_cookies:break
    assert mode.local_cookies
    import httpx
    with httpx.Client(base_url=desktop.URL,trust_env=False) as client:
        assert client.get('/api/state').status_code==401
        client.cookies.update(mode.local_cookies)
        assert client.get('/api/state').status_code==200
    web.page().runJavaScript("void api('/local-account/logout','POST',{})")
    QTest.qWait(600)
    assert not mode.local_cookies
    bridge.shutdown()
    print('room OK')
finally:
    if server:stop_child(server)
