"""Use real Qt mouse events on the modal dropdown, with an isolated database."""
import json,os,socket,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def main():
    out=ROOT.parent/'output/task-pointer-2026-12-10';out.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(ROOT/'tests/.data'/('qt-pointer-'+uuid.uuid4().hex+'.sqlite3'))}
    os.environ.update(QT_QPA_PLATFORM='offscreen',QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu',QT_OPENGL='software')
    from qt_runtime import prepare_qt_runtime
    prepare_qt_runtime()
    from PySide6.QtCore import QTimer,QUrl,Qt,QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from PySide6.QtWebEngineWidgets import QWebEngineView
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/health',timeout=1).close();break
            except OSError:time.sleep(.1)
        app=QApplication([]);view=QWebEngineView();view.resize(1400,1000)
        phase={'value':0,'busy':False};ok={'value':False}
        def point(value):
            phase['busy']=False
            if not value:return
            data=json.loads(value)
            QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(round(data['x']),round(data['y'])))
            phase['value']+=1
        def checked(value):
            phase['busy']=False
            if value:
                ok['value']=True;view.grab().save(str(out/'qt-dropdown.png'));app.exit(0)
        def tick():
            if phase['busy']:return
            phase['busy']=True
            if phase['value']==0:
                script="typeof ui!=='undefined'&&ui.state?(ui.page='affairs',render(),openTaskSettings(),true):false"
                def opened(value):
                    phase['busy']=False
                    if value:phase['value']=1
                view.page().runJavaScript(script,opened)
            elif phase['value']==1:
                view.page().runJavaScript("(()=>{const el=document.querySelector('#setting-source');if(!el)return null;el.scrollIntoView({block:'center'});const r=el.getBoundingClientRect();return JSON.stringify({x:r.right-15,y:r.top+r.height/2})})()",point)
            elif phase['value']==2:
                view.page().runJavaScript("(()=>{const menu=document.querySelector('dialog #select-menu');if(!menu)return null;const el=[...menu.children].find(e=>e.textContent==='清运垃圾与清理公共地面');const r=el.getBoundingClientRect();return JSON.stringify({x:r.x+20,y:r.y+r.height/2})})()",point)
            else:view.page().runJavaScript("document.querySelector('#setting-source')?.value==='t1'&&document.querySelector('#setting-title')?.value==='清运垃圾与清理公共地面'",checked)
        timer=QTimer(view);timer.timeout.connect(tick);timer.start(350)
        QTimer.singleShot(25000,lambda:app.exit(1))
        view.setUrl(QUrl(base));view.show();code=app.exec()
        assert code==0 and ok['value'],'Qt mouse selection failed; phase='+str(phase)
        (out/'qt-results.json').write_text(json.dumps({'real_qt_mouse_dropdown':True,'selected':'t1','offscreen':True,'sandbox_disabled':False},indent=2),encoding='utf-8')
        print('Qt mouse dropdown selected t1 successfully')
        view.close();view.deleteLater();app.processEvents()
    finally:server.terminate();server.wait(timeout=10)

if __name__=='__main__':main()
