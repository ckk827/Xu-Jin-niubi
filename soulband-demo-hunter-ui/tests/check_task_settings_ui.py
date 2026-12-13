"""Real Edge interaction with task CRUD, ordered schedules and the live worker."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / 'output/tasks-2026-12-09'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    env = {**os.environ, 'SOULBAND_INITIAL_MODE':'demo',
           'SOULBAND_DB':str(ROOT/'tests/.data'/('task-ui-'+uuid.uuid4().hex+'.sqlite3'))}
    log = (OUT/'browser-server.log').open('w',encoding='utf-8')
    process = subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],
                               cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    checks, errors = [], []
    def select_delete(page, title):
        page.get_by_role('button',name='删除任务',exact=True).click()
        page.locator('.batch-task-choice').filter(has_text=title).first.locator('input').check()
        page.get_by_role('button',name='删除所选任务',exact=True).click()
    def shot(page, name):
        page.screenshot(path=str(OUT/(name+'.png')),full_page=True)
        checks.append(name)
    try:
        for _ in range(120):
            try:urllib.request.urlopen(base+'/api/health',timeout=1).close();break
            except OSError:time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1080})
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            def state():return page.request.get(base+'/api/state').json()
            def clock(day, stamp):
                response=page.request.put(base+'/api/clock',data={'date':day,'time':stamp,'mode':'simulation'})
                assert response.ok,response.text()
            def wait_tasks(setting_id, count):
                page.wait_for_function('([id,n])=>ui.state.tasks.filter(t=>t.setting_id===id).length===n',arg=[setting_id,count])
            page.goto(base)
            page.get_by_role('button',name='公共事务',exact=True).click()
            expect(page.get_by_role('button',name='任务设置',exact=True)).to_be_visible()
            expect(page.get_by_role('button',name='轮值排班',exact=True)).to_have_count(0)
            shot(page,'01-affairs-edit-delete-entry')
            page.get_by_role('button',name='新增任务',exact=True).click()
            page.locator('#task-title').fill('检查门窗测试')
            page.get_by_role('button',name='创建公共任务',exact=True).click()
            expect(page.get_by_role('button',name='编辑任务：检查门窗测试',exact=True)).to_be_visible()
            page.get_by_role('button',name='编辑任务：检查门窗测试',exact=True).click()
            page.locator('#edit-task-title').fill('检查门窗已调整')
            page.locator('#edit-task-standard').fill('核对门锁和窗户')
            page.get_by_role('button',name='保存单次任务',exact=True).click()
            expect(page.get_by_role('button',name='编辑任务：检查门窗已调整',exact=True)).to_be_visible()
            shot(page,'02-single-task-edited')
            select_delete(page, '检查门窗已调整')
            shot(page,'03-delete-confirmation')
            page.get_by_role('button',name='取消',exact=True).click()
            expect(page.get_by_role('button',name='编辑任务：检查门窗已调整',exact=True)).to_be_visible()
            select_delete(page, '检查门窗已调整')
            page.get_by_role('button',name='确认删除',exact=True).click()
            expect(page.get_by_role('button',name='编辑任务：检查门窗已调整',exact=True)).to_have_count(0)
            shot(page,'04-single-task-deleted')
            page.get_by_role('button',name='任务设置',exact=True).click()
            page.locator('#setting-source').select_option('t1')
            expect(page.locator('#setting-title')).to_have_value('清运垃圾与清理公共地面')
            page.locator('#setting-title').fill('整理公共桌面')
            page.locator('#setting-standard').fill('公共物品归位并擦净桌面')
            page.locator('#setting-start').fill('2026-12-20')
            page.locator('#setting-days').fill('3')
            page.locator('[name=setting-member][value=m2]').uncheck()
            page.locator('[name=setting-member][value=m4]').uncheck()
            page.get_by_role('button',name='上移一诺',exact=True).click()
            expect(page.locator('#setting-preview')).to_contain_text('一诺 → 小林')
            shot(page,'05-task-setting-ordered-members')
            page.get_by_role('button',name='保存并启用任务设置',exact=True).click()
            expect(page.get_by_role('button',name='设置任务：整理公共桌面',exact=True)).to_be_visible()
            setting=next(s for s in state()['task_settings'] if s['title']=='整理公共桌面')
            generated=[t for t in state()['tasks'] if t.get('setting_id')==setting['id']]
            assert [t['owner'] for t in generated]==['m3','m1','m3'],generated
            assert [t['due'] for t in generated]==['2026-12-20','2026-12-21','2026-12-22']
            assert all(t['standard']=='公共物品归位并擦净桌面' for t in generated)
            shot(page,'06-three-days-generated')
            page.get_by_role('button',name='设置任务：整理公共桌面',exact=True).click()
            page.locator('#setting-days').fill('5')
            page.get_by_role('button',name='保存任务设置',exact=True).click()
            wait_tasks(setting['id'],5)
            shot(page,'07-existing-setting-extended-without-duplicates')
            clock('2026-12-09','07:59')
            page.get_by_role('button',name='任务设置',exact=True).click()
            page.locator('#setting-title').fill('每日检查门窗')
            page.locator('#setting-mode').select_option('daily')
            page.locator('#setting-start').fill('2026-12-09')
            expect(page.locator('#setting-days')).not_to_be_visible()
            page.locator('[name=setting-member][value=m3]').uncheck()
            page.locator('[name=setting-member][value=m4]').uncheck()
            page.get_by_role('button',name='上移阿泽',exact=True).click()
            shot(page,'08-daily-schedule-before-eight')
            page.get_by_role('button',name='保存并启用任务设置',exact=True).click()
            expect(page.get_by_role('button',name='设置任务：每日检查门窗',exact=True)).to_be_visible()
            daily=next(s for s in state()['task_settings'] if s['title']=='每日检查门窗')
            assert not [t for t in state()['tasks'] if t.get('setting_id')==daily['id']]
            clock('2026-12-09','08:00')
            wait_tasks(daily['id'],1)
            today=next(t for t in state()['tasks'] if t.get('setting_id')==daily['id'])
            assert (today['due'],today['owner'])==('2026-12-09','m2')
            shot(page,'09-live-worker-generated-only-today')
            select_delete(page, '每日检查门窗')
            page.get_by_role('button',name='确认删除',exact=True).click()
            wait_tasks(daily['id'],0)
            clock('2026-12-09','08:01')
            page.wait_for_timeout(2400)
            assert not [t for t in state()['tasks'] if t.get('setting_id')==daily['id']]
            shot(page,'10-deleted-daily-task-not-resurrected')
            page.get_by_role('button',name='设置任务：每日检查门窗',exact=True).click()
            page.locator('#setting-enabled').uncheck()
            page.get_by_role('button',name='保存任务设置',exact=True).click()
            expect(page.get_by_text('每日循环已暂停',exact=False)).to_be_visible()
            clock('2026-12-10','08:00')
            page.wait_for_timeout(2400)
            assert not [t for t in state()['tasks'] if t.get('setting_id')==daily['id']]
            shot(page,'11-paused-schedule-no-task')
            page.get_by_role('button',name='设置任务：每日检查门窗',exact=True).click()
            page.locator('#setting-enabled').check()
            page.get_by_role('button',name='保存任务设置',exact=True).click()
            wait_tasks(daily['id'],1)
            assert next(t for t in state()['tasks'] if t.get('setting_id')==daily['id'])['owner']=='m1'
            shot(page,'12-resume-continues-calendar-order')
            page.get_by_role('button',name='设置任务：每日检查门窗',exact=True).click()
            page.get_by_role('button',name='删除此设置',exact=True).click()
            page.get_by_role('button',name='确认删除',exact=True).click()
            expect(page.get_by_role('button',name='设置任务：每日检查门窗',exact=True)).to_have_count(0)
            assert len([t for t in state()['tasks'] if t.get('setting_id')==daily['id']])==1
            shot(page,'13-remove-setting-keeps-generated-work')
            phone=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
            phone.on('pageerror',lambda e:errors.append(str(e)))
            phone.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
            phone.goto(base)
            phone.get_by_role('button',name='公共事务',exact=True).click()
            assert phone.evaluate('document.documentElement.scrollWidth<=innerWidth')
            shot(phone,'14-phone-task-list')
            phone.get_by_role('button',name='设置任务：整理公共桌面',exact=True).click()
            expect(phone.locator('#setting-title')).to_have_value('整理公共桌面')
            assert phone.locator('#modal').evaluate('(el)=>el.scrollWidth<=el.clientWidth+1')
            shot(phone,'15-phone-task-setting')
            phone.get_by_role('button',name='关闭',exact=True).click()
            phone.get_by_role('button',name='删除任务',exact=True).click()
            phone.locator('[name=delete-task]').first.check()
            phone.get_by_role('button',name='删除所选任务',exact=True).click()
            shot(phone,'16-phone-delete-confirmation')
            phone.get_by_role('button',name='取消',exact=True).click()
            browser.close()
        assert not errors,errors
        result={'count':len(checks),'checks':checks,'errors':errors,'database':env['SOULBAND_DB'],
                'browser':'Microsoft Edge','phone_hardware':False,'worker_clock':'simulation; real worker tick'}
        (OUT/'ui-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        process.terminate();process.wait(timeout=10);log.close()


if __name__=='__main__':main()
