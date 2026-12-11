"""Join a real TLS host and collect/pause in one Qt window, then return locally."""
import json,os,socket,ssl,subprocess,sys,time,traceback,urllib.request,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import prepare_tls
import lan_trust

def free_port():
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));return sock.getsockname()[1]

def main():
    quick='--quick-join' in sys.argv
    sample_on_join=quick and '--sample-on-join' in sys.argv
    folder=ROOT/'tests/.data'/('embedded-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    out=folder/'artifacts' if sample_on_join else ROOT.parent/('output/quick-join-2026-12-10/native' if quick else 'output/connection-trust-2026-12-10/native')
    out.mkdir(parents=True,exist_ok=True)
    prepare_tls.prepare(folder/'tls')
    prepare_tls.prepare(folder/'member-tls')
    local_port,remote_port=free_port(),free_port()
    local=f'http://127.0.0.1:{local_port}';remote=f'https://127.0.0.1:{remote_port}'
    admin_port=free_port();admin=f'http://127.0.0.1:{admin_port}' if quick else remote
    context=ssl.create_default_context(cafile=str(folder/'tls/soulband-ca.crt'))
    def request(base,path,data=None,token=None,method=None):
        req=urllib.request.Request(base+'/api'+path,data=None if data is None else json.dumps(data).encode(),method=method,headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+token} if token else {})})
        with urllib.request.urlopen(req,context=context if base==remote else None,timeout=5) as response:return json.load(response)
    processes=[]
    for port,name,secure in [(local_port,'local',False),(remote_port,'remote',True)]:
        env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(folder/(name+'.sqlite3'))}
        command=[sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)]
        if not secure:command=[sys.executable,'tests/run_connection_host.py','--port',str(port),'--lan-port',str(free_port()),'--tls-dir',str(folder/'local-tls')]
        if secure:command+=['--ssl-certfile',str(folder/'tls/server.crt'),'--ssl-keyfile',str(folder/'tls/server.key')]
        if secure and quick:command=[sys.executable,'tests/run_connection_host.py','--port',str(admin_port),'--lan-port',str(remote_port),'--tls-dir',str(folder/'tls')]
        processes.append(subprocess.Popen(command,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
    try:
        for base in (local,admin):
            for _ in range(100):
                try:request(base,'/health');break
                except OSError:time.sleep(.1)
        if quick:
            request(admin,'/connection/start',{})
            issued=request(admin,'/connection/join-invitation',{'member_id':'m2'})
            original=lan_trust.parse(issued['invitation'])
            # A real closed port first, then advertised LAN addresses. This tests
            # fallback without mocking the network or disabling TLS validation.
            quick_link=lan_trust.join_invitation([f'https://127.0.0.1:{free_port()}',*original['addresses']],original['ca'],original['code'],original['expires_at'])
            code=original['code']
        else:code=request(remote,'/access/code',{'member_id':'m2'})['code']
        os.environ['QT_QPA_PLATFORM']='windows'
        for key in ('QTWEBENGINE_CHROMIUM_FLAGS','QT_OPENGL','QTWEBENGINE_DISABLE_SANDBOX'):
            os.environ.pop(key,None)
        from qt_runtime import prepare_qt_runtime
        prepare_qt_runtime()
        from PySide6.QtCore import QTimer,QUrl,Qt,QPoint
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication,QMainWindow,QStackedWidget,QPushButton,QMessageBox
        from PySide6.QtWebEngineWidgets import QWebEngineView
        import peer_desktop
        peer_desktop.CA_FILE=folder/'member-tls/soulband-ca.crt'
        old_trust='--old-client-trust' in sys.argv
        if old_trust:lan_trust.context=lambda _pem:peer_desktop.tls_context()
        from member_mode import MemberMode
        from qt_cache import attach_chooser
        app=QApplication([]);window=QMainWindow();stack=QStackedWidget();window.setCentralWidget(stack)
        view=QWebEngineView();stack.addWidget(view);window.resize(1440,1000)
        notifier=QTimer(window);notifier.start(3000)
        mode=MemberMode(window,stack,view,local,notifier);attach_chooser(view,window,mode)
        phase={'value':0,'pending':False,'guards_checked':False};checks=[];result={'ok':False};token={'value':None}
        def shot(name,widget=None):(widget or window).grab().save(str(out/(name+'.png')));checks.append(name)
        def tick():
            if phase['pending']:return
            try:
                if phase['value']==0:
                    phase['pending']=True
                    def loaded(value):
                        phase['pending']=False
                        if value:phase['value']=1
                    view.page().runJavaScript("typeof ui!=='undefined'&&ui.state?(go('connection'),true):false",loaded)
                elif phase['value']==1:
                    if not phase['guards_checked']:
                        request(local,'/connection/start',{})
                        try:
                            blocked=json.loads(mode.open());assert not blocked['ok'] and mode.member is None and '主持联机' in blocked['error']
                            checks.append('active-host-mode-blocked')
                        finally:request(local,'/connection/stop',{})
                        request(local,'/sensing',{'enabled':True},method='PUT')
                        try:
                            blocked=json.loads(mode.open());assert not blocked['ok'] and mode.member is None and '暂停' in blocked['error']
                            checks.append('active-host-sampling-blocked')
                        finally:request(local,'/sensing',{'enabled':False},method='PUT')
                        phase['guards_checked']=True
                    phase['pending']=True
                    def click(value):
                        phase['pending']=False
                        if not value:return
                        p=json.loads(value);QTest.mouseClick(view.focusProxy() or view,Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier,QPoint(int(p['x']),int(p['y'])))
                        phase['value']=2
                    view.page().runJavaScript("(()=>{const e=document.querySelector('[data-action=connection-join]');if(!e)return null;const r=e.getBoundingClientRect();return JSON.stringify({x:r.x+r.width/2,y:r.y+r.height/2})})()",click)
                elif phase['value']==2 and mode.member:
                    assert stack.currentWidget() is mode.member and mode.member.window() is window
                    controls=mode.member.member_controls
                    if quick:
                        assert not controls['code'].isVisible() and not controls['code'].text()
                        shot('01-empty-single-invitation-form')
                        if sample_on_join:
                            controls['host'].setText(quick_link)
                        else:
                            app.clipboard().setText(quick_link)
                        phase['value']=30
                    else:
                        controls['host'].setText(remote);controls['code'].setText(code)
                        shot('01-join-form-same-window');controls['connect'].click();phase['value']=20
                elif phase['value']==30:
                    controls=mode.member.member_controls
                    def join():
                        dialog=app.activeModalWidget()
                        if not isinstance(dialog,QMessageBox):result['dialog_error']='missing quick join confirmation';app.exit(1);return
                        option=dialog.checkBox()
                        if option is None or option.isChecked():result['dialog_error']='sampling must be explicit';app.exit(1);return
                        if sample_on_join:option.click()
                        shot('02-single-join-confirmation',dialog)
                        dialog.button(QMessageBox.StandardButton.Yes).click()
                    phase['pending']=True;QTimer.singleShot(150,join)
                    controls['connect' if sample_on_join else 'paste'].click()
                    phase.update(value=3,pending=False)
                elif phase['value']==20:
                    controls=mode.member.member_controls
                    if '无法验证宿主证书' not in controls['status'].text() or not controls['connect'].isEnabled():return
                    assert not controls['account']
                    assert controls['diagnostics']['host_ca_confirmed'] is False
                    assert isinstance(controls['diagnostics']['tls']['verify_code'],int)
                    controls['copy_error'].click()
                    copied=json.loads(app.clipboard().text())
                    assert copied['tls']['verify_detail'] and copied['address']==remote
                    assert code not in app.clipboard().text()
                    checks.append('actual-openssl-error-copied-without-login-code')
                    shot('02-different-local-ca-rejected')
                    app.clipboard().setText(remote);phase['value']=22
                elif phase['value']==22:
                    controls=mode.member.member_controls
                    controls['paste'].click()
                    assert '不是“复制地址”' in controls['status'].text()
                    checks.append('ordinary-address-not-mistaken-for-invitation')
                    link=lan_trust.invitation(remote,(folder/'tls/soulband-ca.crt').read_text(encoding='ascii'))
                    app.clipboard().setText(link)
                    phase['value']=23
                elif phase['value']==23:
                    controls=mode.member.member_controls
                    assert lan_trust.parse(app.clipboard().text())['address']==remote
                    assert controls['paste'].isEnabled()
                    controls['paste'].click()
                    assert controls['host'].text()==remote
                    assert controls['status'].text().startswith('已导入旧版连接信息'),controls['status'].text()
                    def cancel():
                        dialog=app.activeModalWidget()
                        if not isinstance(dialog,QMessageBox):result['dialog_error']='missing cancel dialog';app.exit(1);return
                        shot('03-check-fingerprint-before-trust',dialog)
                        dialog.button(QMessageBox.StandardButton.Cancel).click()
                    phase['pending']=True;QTimer.singleShot(150,cancel);controls['connect'].click()
                    assert not controls['account']
                    phase.update(value=21,pending=False);checks.append('cancel-does-not-pair')
                elif phase['value']==21:
                    controls=mode.member.member_controls
                    def confirm():
                        dialog=app.activeModalWidget()
                        if not isinstance(dialog,QMessageBox):result['dialog_error']='missing trust dialog';app.exit(1);return
                        expected=lan_trust.certificate((folder/'tls/soulband-ca.crt').read_text(encoding='ascii'))['ca_sha256'].upper()
                        assert ''.join(expected[i:i+8] for i in range(0,64,8)) in dialog.text().replace(' ','')
                        dialog.button(QMessageBox.StandardButton.Yes).click()
                    phase['pending']=True;QTimer.singleShot(150,confirm);controls['connect'].click()
                    phase.update(value=3,pending=False)
                elif phase['value']==3 and mode.member.member_controls['account']:
                    controls=mode.member.member_controls;token['value']=controls['account']['token']
                    assert controls['account']['member_id']=='m2'
                    if quick:
                        assert controls['account']['base'] in original['addresses']
                        assert not controls['account']['base'].startswith('https://127.0.0.1:')
                        checks.append('unreachable-first-address-skipped-and-lan-identity-bound')
                    assert controls['collect'].isChecked()==sample_on_join
                    if sample_on_join:
                        checks.append('sampling-opted-in-on-invitation-confirmation')
                    else:
                        assert request(remote,'/state')['members'][1]['devices'][0].get('source')!='windows_live'
                        controls['collect'].click()
                    phase['value']=4
                elif phase['value']==3 and old_trust and '无法验证宿主证书' in mode.member.member_controls['status'].text():
                    raise AssertionError('旧版仅加载本机 CA 的方式在确认宿主后仍然无法连接')
                elif phase['value']==4:
                    state=request(remote,'/state');pc=state['members'][1]['devices'][0]
                    if pc.get('source')!='windows_live':return
                    assert not notifier.isActive()
                    phase['pending']=True
                    def identity(value):
                        phase['pending']=False
                        if value!='m2':return
                        shot('02-authorized-room-and-live-collection')
                        mode.member.member_controls['collect'].click();phase['value']=5
                    mode.member.member_controls['web'].page().runJavaScript("typeof ui!=='undefined'&&ui.state&&ui.state.members.find(m=>m.id==='m2').devices.find(d=>d.id==='pc').source==='windows_live'?ui.state.identity.member_id:''",identity)
                elif phase['value']==5:
                    pc=request(remote,'/state')['members'][1]['devices'][0]
                    if pc.get('signal')!='unknown':return
                    shot('03-sampling-paused-in-app')
                    back=next(b for b in mode.member.findChildren(QPushButton) if b.text()=='返回本机寝室');back.click();phase['value']=6
                elif phase['value']==6:
                    assert mode.member is None and stack.currentWidget() is view and notifier.isActive()
                    try:request(remote,'/state',token=token['value']);raise AssertionError('Exited member token should be revoked')
                    except urllib.error.HTTPError as exc:assert exc.code==401
                    shot('04-returned-to-local-room');result['ok']=True;app.exit(0)
            except Exception:traceback.print_exc();app.exit(1)
        timer=QTimer(window);timer.timeout.connect(tick);timer.start(350)
        QTimer.singleShot(75000,lambda:app.exit(1))
        window.show();view.setUrl(QUrl(local));exit_code=app.exec();mode.shutdown()
        assert exit_code==0 and result['ok'],(phase,result)
        (out/'results.json').write_text(json.dumps({'checks':checks,'count':len(checks),'quick_join':quick,'independent_room_ca':True,'lan_address_used':quick,'explicit_confirmation_required':True,'one_qapplication':True,'same_window':True,'tls_verified':True,'actual_windows_sampling':True,'native_windows_platform':True,'chromium_sandbox_enabled':True,'other_physical_computer':False},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'checks':checks,'count':len(checks),'phase':phase},ensure_ascii=False))
        window.close();window.deleteLater();app.processEvents()
    finally:
        for process in processes:process.terminate();process.wait(timeout=10)

if __name__=='__main__':main()
