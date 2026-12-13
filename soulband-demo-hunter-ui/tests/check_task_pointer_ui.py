"""Mouse-only dropdown and bulk deletion checks with real background state changes."""
import json,os,socket,subprocess,sys,time,urllib.request,uuid
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'output/task-pointer-2026-12-10'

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
                def broken_menu(route):
                    response=route.fetch()
                    route.fulfill(response=response,body=response.text().replace("(select.closest('dialog[open]') || document.body).appendChild(menu)","document.body.appendChild(menu)"))
                page.route('**/static/select_menu.js*',broken_menu)
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            def shot(name):page.screenshot(path=str(OUT/(name+'.png')),full_page=True);checks.append(name)
            def select(id,label):
                el=page.locator('#'+id);el.scroll_into_view_if_needed();box=el.bounding_box()
                page.mouse.click(box['x']+box['width']-15,box['y']+box['height']/2)
                expect(page.locator('dialog #select-menu')).to_be_visible()
                page.locator('#select-menu').get_by_role('option',name=label,exact=True).click()
                expect(page.locator('#select-menu')).to_have_count(0)
            page.goto(base);page.get_by_role('button',name='公共事务',exact=True).click()
            buttons=page.locator('.affairs-actions button').all_text_contents()
            assert buttons[:2]==['新增任务','删除任务'],buttons
            page.get_by_role('button',name='任务设置',exact=True).click()
            select('task-setting-select','新建任务设置')
            select('setting-source','清运垃圾与清理公共地面')
            expect(page.locator('#setting-title')).to_have_value('清运垃圾与清理公共地面')
            select('setting-mode','每日自动循环')
            expect(page.locator('#setting-days')).not_to_be_visible()
            shot('01-mouse-dropdowns-in-dialog')
            page.locator('#setting-title').fill('保留中的输入')
            page.evaluate('window.keptForm=document.querySelector("#task-setting-form");window.keptApp=document.querySelector(".layout")')
            response=page.request.post(base+'/api/tasks',data={'title':'另一端新增任务','owner':'m2','due':'2026-12-10'})
            assert response.ok
            page.wait_for_timeout(3400)
            page.get_by_role('button',name='上移阿泽',exact=True).click()
            page.wait_for_timeout(400)
            expect(page.locator('#setting-preview')).to_contain_text('阿泽 → 小林')
            assert page.evaluate('window.keptForm===document.querySelector("#task-setting-form")')
            assert page.evaluate('window.keptApp===document.querySelector(".layout")')
            expect(page.locator('#setting-title')).to_have_value('保留中的输入')
            shot('02-background-change-keeps-form-and-arrow-click')
            page.get_by_role('button',name='关闭',exact=True).click()
            page.wait_for_timeout(3500)
            page.get_by_role('button',name='任务设置',exact=True).click()
            page.locator('#setting-title').fill('鼠标新建排班')
            page.locator('#setting-days').fill('2')
            page.get_by_role('button',name='保存并启用任务设置',exact=True).click()
            expect(page.get_by_role('button',name='设置任务：鼠标新建排班',exact=True)).to_be_visible()
            page.get_by_role('button',name='任务设置',exact=True).click()
            select('task-setting-select','鼠标新建排班')
            expect(page.locator('#setting-title')).to_have_value('鼠标新建排班')
            shot('03-existing-setting-selected-with-mouse')
            page.get_by_role('button',name='关闭',exact=True).click()
            page.get_by_role('button',name='删除任务',exact=True).click()
            page.locator('[name=delete-task]').nth(0).check();page.locator('[name=delete-task]').nth(1).check()
            page.get_by_role('button',name='删除所选任务',exact=True).click()
            shot('04-bulk-delete-confirmation')
            page.get_by_role('button',name='取消',exact=True).click()
            assert len(page.request.get(base+'/api/state').json()['tasks'])==5
            page.get_by_role('button',name='删除任务',exact=True).click()
            page.locator('[name=delete-task]').nth(0).check();page.locator('[name=delete-task]').nth(1).check()
            page.get_by_role('button',name='删除所选任务',exact=True).click();page.get_by_role('button',name='确认删除',exact=True).click()
            page.wait_for_function('ui.state.tasks.length===3')
            shot('05-only-selected-tasks-deleted')
            page.get_by_role('button',name='删除任务',exact=True).click();page.locator('#task-delete-all').check()
            page.get_by_role('button',name='删除所选任务',exact=True).click();page.get_by_role('button',name='确认删除',exact=True).click()
            expect(page.get_by_role('button',name='删除任务',exact=True)).to_have_count(0)
            assert not page.request.get(base+'/api/state').json()['tasks']
            shot('06-empty-list-hides-delete-entry')
            browser.close()
        assert not errors,errors
        (OUT/'results.json').write_text(json.dumps({'checks':checks,'count':len(checks),'errors':errors,'mouse_selection':True},ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'count':len(checks),'errors':errors}))
    finally:server.terminate();server.wait(timeout=10)

if __name__=='__main__':main()
