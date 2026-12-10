"""Mouse-only dropdown and bulk deletion checks with real background state changes."""
import json,os,socket,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'output/demand-stability-2026-12-10'

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(ROOT/'tests/.data'/('pointer-'+uuid.uuid4().hex+'.sqlite3'))}
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    errors=[];checks=[]
    try:
        for _ in range(100):
            try:urllib.request.urlopen(base+'/api/health',timeout=1).close();break
            except OSError:time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1000})
            if '--negative-control' in sys.argv:
                page.route('**/static/dom_patch.js*',lambda route:route.fulfill(content_type='application/javascript',body="function patchApplication(html){document.getElementById('app').innerHTML=html;}"))
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            def shot(name):page.screenshot(path=str(OUT/(name+'.png')),full_page=True);checks.append(name)
            page.goto(base);page.get_by_role('button',name='诉求与公约',exact=True).click()
            expect(page.get_by_text('执行反馈与再次协商',exact=True)).to_have_count(0)
            first=page.locator('[data-demand-id=r1]')
            first.get_by_role('button',name='编辑诉求：',exact=False).click()
            page.locator('#edit-demand-text').fill('希望访客离开前整理公共区域')
            page.get_by_role('button',name='保存诉求',exact=True).click()
            expect(first).to_contain_text('希望访客离开前整理公共区域')
            shot('01-demand-edited')
            page.locator('#demand-text').fill('正在输入的诉求不能丢失')
            page.evaluate('window.keptLayout=document.querySelector(".layout");window.keptInput=document.querySelector("#demand-text");window.keptNav=document.querySelector(".nav")')
            for n in range(12):
                r=page.request.post(base+'/api/tasks',data={'title':'background-'+str(n),'owner':'m1','due':'2026-12-10'})
                assert r.ok
                page.evaluate('refresh()')
                assert page.evaluate('window.keptLayout===document.querySelector(".layout")&&window.keptNav===document.querySelector(".nav")&&window.keptInput===document.querySelector("#demand-text")')
                expect(page.locator('#demand-text')).to_have_value('正在输入的诉求不能丢失')
                assert page.evaluate('document.activeElement===window.keptInput')
            shot('02-twelve-live-updates-preserve-layout-and-input')
            p=page.request.post(base+'/api/proposals/generate').json()
            for n in range(1,5):assert page.request.post(base+f"/api/proposals/{p['id']}/approve",headers={'X-Member-Id':f'm{n}'}).ok
            assert page.request.post(base+'/api/analyze').ok
            before=page.request.get(base+'/api/state').json()
            page.evaluate('refresh()')
            page.get_by_role('button',name='删除诉求',exact=True).click()
            page.locator('[name=delete-demand][value=r1]').check();page.locator('[name=delete-demand][value=r3]').check()
            page.get_by_role('button',name='删除所选诉求',exact=True).click()
            shot('03-demand-delete-confirmation')
            page.get_by_role('button',name='确认删除',exact=True).click()
            expect(page.locator('[data-demand-id=r1]')).to_have_count(0)
            after=page.request.get(base+'/api/state').json()
            assert after['proposals']==before['proposals'] and after['active_id']==before['active_id']
            shot('04-selected-demands-deleted-covenant-preserved')
            page.get_by_role('button',name='协商与工具',exact=True).click()
            expect(page.get_by_text('提醒后的反馈',exact=True)).to_be_visible()
            expect(page.locator('#feedback-target')).to_contain_text('阿泽')
            page.get_by_role('button',name='已改善',exact=True).click()
            assert page.request.get(base+'/api/state').json()['feedbacks'][-1]['result']=='improved'
            shot('05-feedback-only-with-reminder-context')
            phone=browser.new_page(viewport={'width':390,'height':844})
            phone.goto(base);phone.get_by_role('button',name='诉求与公约',exact=True).click()
            assert phone.evaluate('document.documentElement.scrollWidth<=innerWidth')
            phone.screenshot(path=str(OUT/'06-phone-demand-management.png'),full_page=True)
            checks.append('06-phone-demand-management')
            browser.close()
        assert not errors,errors
        (OUT/'results.json').write_text(json.dumps({'checks':checks,'count':len(checks),'errors':errors,'mouse_selection':True},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'count':len(checks),'errors':errors}))
    finally:server.terminate();server.wait(timeout=10)

if __name__=='__main__':main()
