"""Local-only companion integration test using a fresh demo DB and Qt WebEngine."""
import os, sys, socket, uuid, json
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
folder = root/'tests'/'.data'/('frog-ui-'+uuid.uuid4().hex)
folder.mkdir(parents=True)
os.environ.update(SOULBAND_DB=str(folder/'test.sqlite3'), SOULBAND_INITIAL_MODE='demo',
                  SOULBAND_CACHE_CONFIG=str(folder/'cache.json'), SOULBAND_FROG='1', SOULBAND_MILK_UI='1')
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
import desktop, httpx
desktop.prepare_qt_runtime()
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
import companion
from desktop_launcher import stop_child
base=f'http://127.0.0.1:{port}'
desktop.URL=base
server=desktop.ensure_server()
assert server
passed=[]
class Probe(companion.Companion):
    def __init__(self,window,tray,trial=False):
        super().__init__(window,tray,trial=True)
        self.phase=0
        self.probe=QTimer(self)
        self.probe.timeout.connect(self.check)
        self.probe.start(350)
        QTimer.singleShot(30000,lambda: QApplication.exit(3))

    def check(self):
        self.mode.host_view.page().runJavaScript("""JSON.stringify(typeof ui!=='undefined' && ui.state ?
          [ui.member,ui.page,ui.inbox,window.soulbandCompanion,document.querySelector('#toast').textContent,
           document.body.innerText.includes('test-private-body')] : null)""", self.received)

    def received(self,v):
        v=json.loads(v or 'null')
        if not v: return
        if self.phase==0:
            assert v[3] and v[0]=='m1',v
            self.navigate('affairs')
            self.phase=1
        elif self.phase==1 and v[1]=='affairs':
            self.window.close()
            with httpx.Client(trust_env=False) as client:
                client.post(base+'/api/messages',headers={'X-Member-Id':'m2'},json={
                    'text':'test-private-body','recipients':['m1'],'anonymous':True,
                    'request_key':'local-integration'}).raise_for_status()
            self.phase=2
        elif self.phase==2 and self.bubble.isVisible() and self.destination=="inbox":
            assert not self.window.isVisible() and 'test-private-body' not in v[4]
            assert 'test-private-body' not in self.bubble.text()
            self.bubble.click()
            self.phase=3
        elif self.phase==3 and v[2] and v[5]:
            assert self.window.isVisible() and not self.bubble.isVisible()
            state=httpx.get(base+'/api/state',trust_env=False).json()
            assert not state['reminders'][0]['read']
            self.phase=4
            QTimer.singleShot(3600,self.switch)

    def switch(self):
        assert not self.bubble.isVisible()
        self.notify({"kind":"peer_message"})
        self.mode.host_view.page().runJavaScript("selectDemoMember('m2');refresh(true)")
        QTimer.singleShot(3800,self.finish)

    def finish(self):
        assert not self.bubble.isVisible()
        passed.append(True)
        self.quit()

companion.Companion=Probe
sys.argv=['desktop.py','--qt-worker','--port',str(port)]
try:
    code=desktop.main()
    assert passed and code==0,code
    print('Qt companion shortcuts, hidden window, anonymous bubble, inbox, unread and deduplication passed')
finally:
    stop_child(server)
