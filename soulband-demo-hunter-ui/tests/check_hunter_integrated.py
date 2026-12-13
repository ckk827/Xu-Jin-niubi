"""Real host APIs and browser for the independent codex UI; isolated state only."""
import json,os,socket,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'output/hunter-title-icons-2026-12-11'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    folder=ROOT/'tests/.data'/('hunter-integrated-'+uuid.uuid4().hex);folder.mkdir(parents=True)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(folder/'state.sqlite3'),'SOULBAND_CACHE_CONFIG':str(folder/'cache.json')}
    log=(folder/'server.log').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    errors=[];checks=[]
    def api(path,body=None,who='m1',method=None):
        req=urllib.request.Request(base+'/api'+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json','X-Member-Id':who},method=method)
        with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
    try:
        for _ in range(100):
            try:api('/health');break
            except OSError:time.sleep(.1)
        assert api('/health')
        for name in ['小竹','小禾']:api('/members',{'name':name})
        assert len(api('/state')['members'])==6
        proposal=api('/proposals/generate',{})
        for i in range(1,7):api(f'/proposals/{proposal["id"]}/approve',{},who=f'm{i}')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1050})
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            def assert_title_art():
                plain=page.locator('.panel-title>svg,.panel-title>.panel-head>svg,.section-title h2>svg,.bench-summary>svg')
                assert plain.count()==0,'标题必须统一使用怪猎风格插画，不能混用线框图标'
                for art in page.locator('.panel-title .hunter-icon,.section-title h2 .hunter-icon,.bench-summary>.hunter-icon').all():
                    assert art.evaluate('(e)=>e.complete&&e.naturalWidth>0'),'标题图片未加载'
            page.goto(base);expect(page.get_by_role('heading',name='寝室概览',exact=True)).to_be_visible()
            assert '怪猎风格-整合' in page.title()
            for key,label in [('overview','寝室概览'),('agreement','诉求与公约'),('affairs','公共事务'),('workflows','协商与工具'),('private','私密沟通'),('connection','设备联机'),('models','模型连接'),('settings','演示与设置'),('inbox','我的提醒')]:
                if key=='inbox':page.get_by_title('我的提醒',exact=True).click()
                else:page.get_by_role('button',name=label,exact=True).click()
                expect(page.locator('.content h1')).to_be_visible()
                if key!='inbox':expect(page.locator('.nav button.active')).to_have_text(label)
                page.wait_for_function('Array.from(document.images).every(e=>e.complete&&e.naturalWidth>0)')
                page.wait_for_timeout(150)  # Capture the final navigation color after its 100 ms transition.
                assert_title_art()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),key
                if key=='agreement':
                    expect(page.locator('.approval')).to_have_count(6)
                    expect(page.locator('.approval')).to_have_count(6)
                    assert page.locator('.hunter-clause-art').count()>0
                    assert page.locator('.clause-block').count()==page.locator('.panel .clause-block').count()
                    assert page.locator('.approval-list').locator('xpath=ancestor::section[contains(@class,"panel")]').count()==1
                if key=='overview':
                    delta=page.evaluate('Math.abs(document.querySelector(".overview-member-title").getBoundingClientRect().top-document.querySelector(".overview-covenant>.panel-title").getBoundingClientRect().top)')
                    assert delta<2,('overview top alignment',delta)
                if key=='connection':
                    page.wait_for_function('ui.connection !== undefined && ui.connection !== null')
                    gap=page.evaluate('document.querySelector(".settings-grid").getBoundingClientRect().top-document.querySelector(".connection-local").getBoundingClientRect().bottom')
                    assert gap>=20,('connection gap',gap)
                assert page.locator('.nav .hunter-icon').count()==8
                page.screenshot(path=str(OUT/(key+'-desktop.png')),full_page=True)
                page.set_viewport_size({'width':390,'height':844})
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),key+' phone'
                
                page.screenshot(path=str(OUT/(key+'-phone.png')),full_page=True)
                page.set_viewport_size({'width':1440,'height':1050})
                checks.append('desktop-phone-'+key)
            # Reintroduce the reported mistake in the disposable browser DOM: the guard must reject it.
            page.get_by_role('button',name='演示与设置',exact=True).click()
            rejected=page.evaluate('''()=>{const host=document.querySelector('.bench-summary');host.insertAdjacentHTML('afterbegin','<svg data-title-regression></svg>');return true}''')
            try:
                assert_title_art()
            except AssertionError:
                rejected=True
            else:
                rejected=False
            page.locator('[data-title-regression]').evaluate('(e)=>e.remove()')
            assert rejected,'标题混用检查没有捕获旧错误'
            assert_title_art()
            checks.append('ordinary-heading-icon-rejected-and-stylized-heading-accepted')
            page.get_by_role('button',name='私密沟通',exact=True).click()
            page.locator('#private-text').fill('晚上能听见唱歌，有点影响我的休息')
            page.locator('#private-request').fill('准备休息后请先暂停唱歌')
            page.get_by_role('button',name='帮我整理表达',exact=True).click()
            expect(page.locator('#peer-message-form')).to_be_visible()
            expect(page.locator('#private-context')).to_be_visible()
            page.screenshot(path=str(OUT/'private-draft.png'),full_page=True)
            checks.append('real-private-form-retains-context-and-message-flow')
            page.get_by_role('button',name='公共事务',exact=True).click()
            page.get_by_role('button',name='任务设置',exact=True).click()
            expect(page.locator('#task-setting-form')).to_be_visible()
            page.screenshot(path=str(OUT/'task-settings-desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            page.screenshot(path=str(OUT/'task-settings-phone.png'),full_page=True)
            page.keyboard.press('Escape')
            # Supported new-room API resets only this test DB and archives its previous room.
            old=api('/state')
            api('/connection/new-room',{'member_count':2,'current_room_id':old.get('room_id')})
            assert len(api('/state')['members'])==2
            api('/settings',{'mode':'demo','model':'qwen2.5:7b'},method='PUT')
            for i in (1,2):api('/demands',{'text':'希望23点到7点保持安静。'},who=f'm{i}')
            p=api('/proposals/generate',{})
            api('/proposals/'+p['id']+'/approve',{},who='m1')
            page.reload();page.get_by_role('button',name='诉求与公约',exact=True).click()
            expect(page.locator('.approval')).to_have_count(2)
            expect(page.locator('.approval.done')).to_have_count(1)
            page.screenshot(path=str(OUT/'two-member-partial-phone.png'),full_page=True)
            checks.append('two-and-six-member-real-records-and-partial-approval')
            browser.close()
        assert not errors,errors
        report={'name':'怪猎风格-整合','checks':checks,'count':len(checks),'errors':errors,'database':str(folder/'state.sqlite3'),'real_backend':True,'model_mode':'explicit simulation for UI acceptance','physical_phone':False}
        (OUT/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True,indent=2))
    finally:
        server.terminate();server.wait(timeout=10);log.close()


if __name__=='__main__':main()
