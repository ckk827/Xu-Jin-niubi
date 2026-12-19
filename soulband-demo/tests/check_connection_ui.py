"""Actual TLS listener, pairing and device page using isolated state and CA."""
import json,os,socket,ssl,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import lan_trust
OUT=ROOT.parent/'output/quick-join-2026-12-10/browser'
def free_port():
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));return sock.getsockname()[1]

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    folder=ROOT/'tests/.data'/('connection-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    local,lan=free_port(),free_port();base=f'http://127.0.0.1:{local}'
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(folder/'state.sqlite3')}
    code="import sys;from pathlib import Path;import uvicorn,app,connection_api;connection_api.PORT=int(sys.argv[1]);connection_api.TLS_DIR=Path(sys.argv[2]);uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[3]),log_level='warning')"
    log=(OUT/'server.log').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-c',code,str(lan),str(folder/'tls'),str(local)],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    checks=[];errors=[]
    def tls_request(path,body=None,token=None):
        context=ssl.create_default_context(cafile=str(folder/'tls/soulband-ca.crt'))
        request=urllib.request.Request(f'https://127.0.0.1:{lan}/api'+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+token} if token else {})})
        with urllib.request.urlopen(request,context=context,timeout=15) as response:return json.load(response)
    try:
        for _ in range(120):
            try:urllib.request.urlopen(base+'/api/health',timeout=1).close();break
            except OSError:time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1080},permissions=['clipboard-read','clipboard-write'])
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            def shot(name):page.screenshot(path=str(OUT/(name+'.png')),full_page=True);checks.append(name)
            page.goto(base);page.get_by_role('button',name='设备联机',exact=True).click()
            expect(page.get_by_role('heading',name='设备联机',exact=True)).to_be_visible()
            expect(page.get_by_role('button',name='生成配对码',exact=True)).to_be_disabled()
            shot('01-local-only')
            page.get_by_role('button',name='开启局域网联机',exact=True).click()
            expect(page.get_by_role('button',name='关闭联机',exact=True)).to_be_visible(timeout=30000)
            assert tls_request('/health')['ok']
            own_computer=page.locator('section.panel').filter(has=page.get_by_text('这台电脑',exact=True))
            own_computer.get_by_role('button',name='绑定这台电脑',exact=True).click()
            expect(own_computer.get_by_text('当前绑定：小林',exact=True)).to_be_visible()
            host_state=tls_request('/state')
            assert host_state['local_sensor']['member_id']=='m1'
            host_pc=host_state['members'][0]['devices'][0]
            assert host_pc['source']=='windows_live' and host_pc['error'] is None and isinstance(host_pc['locked'],bool)
            checks.append('host_can_bind_own_pc_while_holding_room')
            advertised=page.request.get(base+'/api/connection/status').json()['addresses'][0]
            page.locator('#connection-device').select_option('pc')
            page.get_by_role('button',name='复制加入邀请',exact=True).click()
            expect(page.locator('#toast')).to_contain_text('复制加入邀请')
            copied=page.evaluate('navigator.clipboard.readText()')
            public=lan_trust.parse(copied)
            assert public['address']==advertised
            assert public['ca']==(folder/'tls/soulband-ca.crt').read_text(encoding='ascii')
            shown=' '.join(public['ca_sha256'].upper()[i:i+8] for i in range(0,64,8))
            expect(page.locator('.connection-fingerprint')).to_contain_text(shown)
            assert page.request.get(base+'/api/connection/invitation',params={'address':'https://example.org:8766'}).status==409
            assert public['code'] and public['addresses'][0]==advertised
            assert page.get_by_role('button',name='复制地址',exact=True).count()==0
            shot('02-one-join-invitation-copied')
            page.locator('#connection-device').select_option('phone')
            context=ssl.create_default_context(cafile=str(folder/'tls/soulband-ca.crt'))
            with urllib.request.urlopen(advertised+'/api/health',context=context,timeout=15) as response:
                assert json.load(response)['ok']
            try:
                urllib.request.urlopen(urllib.request.Request(advertised+'/api/state',headers={'X-Forwarded-For':'127.0.0.1','X-Member-Id':'m1'}),context=context,timeout=10)
                raise AssertionError('Unpaired LAN caller must not gain host privileges')
            except urllib.error.HTTPError as exc:assert exc.code==401
            shot('02-https-open-in-app')
            page.locator('#connection-member').select_option('m2')
            page.get_by_role('button',name='生成配对码',exact=True).click()
            expect(page.locator('[data-pair-code]')).to_be_visible()
            phone_code=page.locator('[data-pair-code]').inner_text()
            page.once('dialog',lambda d:d.accept())
            page.locator('[data-action="connection-cancel"][data-member="m2"][data-device="phone"]').click()
            expect(page.locator('[data-pair-code]')).to_have_count(0)
            page.get_by_role('button',name='生成配对码',exact=True).click()
            expect(page.locator('[data-pair-code]')).to_be_visible()
            phone_code=page.locator('[data-pair-code]').inner_text()
            pair=tls_request('/mobile/pair',{'code':phone_code,'installation_id':'connection-test-phone'})
            assert pair['member_id']=='m2',pair
            shot('03-phone-code-bound-to-member')
            page.locator('#connection-device').select_option('pc')
            page.get_by_role('button',name='复制加入邀请',exact=True).click()
            expect(page.locator('#toast')).to_contain_text('已为阿泽复制加入邀请')
            member_code=lan_trust.parse(page.evaluate('navigator.clipboard.readText()'))['code']
            assert page.locator('[data-pair-code]').count()==0
            paired=tls_request('/access/redeem',{'code':member_code,'platform':'pc'})
            assert paired['member_id']=='m2'
            assert tls_request('/state',token=paired['token'])['local_sensor']['member_id']=='m1'
            headers={'Authorization':'Bearer '+paired['token'],'X-Member-Id':'m1'}
            assert page.request.get(base+'/api/state',headers=headers).json()['identity']['member_id']=='m2'
            assert page.request.post(base+'/api/connection/stop',headers=headers).status==403
            assert page.request.get(base+'/api/connection/status',headers=headers).status==403
            tls_request('/demands',{'text':'联机客户端提交的真实测试诉求'},paired['token'])
            assert any(d['text']=='联机客户端提交的真实测试诉求' and d['member_id']=='m2' for d in page.request.get(base+'/api/state').json()['demands'])
            page.get_by_role('button',name='刷新连接状态',exact=True).click()
            expect(page.locator('.connection-member').filter(has_text='阿泽')).to_contain_text('手机 · 已配对')
            expect(page.locator('.connection-member').filter(has_text='阿泽')).to_contain_text('电脑 · 已配对')
            shot('04-computer-paired-shared-state')
            page.once('dialog',lambda d:d.accept())
            page.locator('.connection-member').filter(has_text='阿泽').get_by_role('button',name='解除',exact=True).nth(1).click()
            expect(page.locator('.connection-member').filter(has_text='阿泽')).to_contain_text('电脑 · 未配对')
            assert page.request.get(base+'/api/state',headers=headers).status==401
            shot('05-revoke-selected-member')
            own_computer.get_by_role('button',name='暂停采集',exact=True).click()
            expect(own_computer.get_by_role('button',name='绑定这台电脑',exact=True)).to_be_visible()
            assert tls_request('/state')['members'][0]['devices'][0]['signal']=='unknown'
            page.get_by_role('button',name='关闭联机',exact=True).click()
            expect(page.get_by_role('button',name='开启局域网联机',exact=True)).to_be_visible()
            with socket.socket() as sock:assert sock.connect_ex(('127.0.0.1',lan))!=0
            assert page.request.get(base+'/api/health').ok
            shot('06-stop-keeps-local-service')
            page.get_by_role('button',name='开启局域网联机',exact=True).click()
            expect(page.get_by_role('button',name='关闭联机',exact=True)).to_be_visible(timeout=30000)
            assert tls_request('/health')['ok']
            page.get_by_role('button',name='创建新寝室',exact=True).click()
            dialog = page.get_by_role('dialog')
            expect(dialog.get_by_label('寝室人数（包含房主）')).to_have_value('4')
            dialog.get_by_role('button',name='取消',exact=True).click()
            expect(page.locator('#connection-member option')).to_have_count(4)
            page.get_by_role('button',name='创建新寝室',exact=True).click()
            dialog.get_by_label('寝室人数（包含房主）').select_option('2')
            with page.expect_response(lambda r: r.url.endswith('/api/connection/new-room') and r.request.method=='POST') as response:
                dialog.get_by_role('button',name='归档旧寝室并创建',exact=True).click()
            assert response.value.ok, response.value.text()
            assert Path(response.value.json()['previous_archive']).is_file()
            expect(page.get_by_text('2 人 · 已开启',exact=True)).to_be_visible(timeout=30000)
            expect(page.locator('#connection-member option')).to_have_count(2)
            assert tls_request('/health')['ok']
            shot('07-existing-room-count-selection-and-archive')
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            shot('07-mobile-page-no-overflow')
            page.get_by_role('button',name='关闭联机',exact=True).click()
            expect(page.get_by_role('button',name='开启局域网联机',exact=True)).to_be_visible()
            browser.close()
        assert not errors,errors
        result={'count':len(checks),'checks':checks,'errors':errors,'actual_tls':True,'shared_business_state':True,'test_ports':[local,lan],'physical_devices':False}
        (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False))
    finally:server.terminate();server.wait(timeout=10);log.close()

if __name__=='__main__':main()
