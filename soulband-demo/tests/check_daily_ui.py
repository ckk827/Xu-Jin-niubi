"""Check the main milk UI with a disposable private database."""
import os, socket, subprocess, sys, time, uuid
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
folder = root / 'tests/.data' / ('daily-' + uuid.uuid4().hex)
folder.mkdir(parents=True)
env = dict(os.environ, SOULBAND_DB=str(folder/'test.sqlite3'), SOULBAND_CACHE_CONFIG=str(folder/'cache.json'),
           SOULBAND_MILK_UI='1', SOULBAND_FIRST_RUN='1', SOULBAND_INITIAL_MODE='unconfigured')
with socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
base=f'http://127.0.0.1:{port}'
print(folder,flush=True)
subprocess.run([sys.executable,'configure_test.py'],cwd=root,env=env,check=True)
server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--port',str(port)],cwd=root,env=env,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    with httpx.Client(base_url=base,trust_env=False) as c, sync_playwright() as pw:
        for _ in range(100):
            try:
                if c.get('/api/health').is_success: break
            except httpx.ConnectError: time.sleep(.15)
        assert c.get('/api/state').json()['clock']['mode']=='real'
        b=pw.chromium.launch(channel="msedge",headless=True)
        p=b.new_page(viewport={'width':1366,'height':880})
        p.set_default_timeout(5000)
        errors=[]
        p.on('pageerror',lambda e: (errors.append(str(e)),print(e,flush=True)))
        p.goto(base)
        def click(label):
            p.get_by_role("button",name=label,exact=True).first.click()
        def snap(name):
            p.screenshot(path=str(folder/(name+'.png')),full_page=True)
        expect(p.locator('h1')).to_have_text('你好呀，我是奶蛙！')
        snap('first-hello')
        click('认识一下吧')
        p.locator('#profile-name').fill('小禾')
        click('创建本机账户')
        expect(p.locator('h1')).to_have_text('欢迎来到宿伴')
        p.reload()
        expect(p.locator('.milk-hero')).to_contain_text('小禾')
        snap('welcome')
        click('创建寝室')
        expect(p.locator('#room-member-count')).to_be_attached()
        click('取消')
        c.put('/api/room/setup',json={'member_count':3}).raise_for_status()
        p.reload()
        expect(p.locator('h1')).to_have_text('为寝室选择 AI')
        c.put('/api/settings',json={'mode':'ollama','model':'qwen3:8b'}).raise_for_status()
        p.reload()
        expect(p.locator('h1')).to_have_text('我们的寝室')
        expect(p.locator('.home-grid .task-line')).to_have_count(0)
        expect(p.locator('.milk-grid:has(.milk-stack)')).not_to_contain_text('模型连接已保存')
        snap('home')
        click('奶蛙修炼手册')
        for key in ('agreement','affairs','settings'):
            p.locator('[data-step="'+key+'"]').click()
            expect(p.locator('.guide-focus')).to_be_visible()
            click('我知道了')
            expect(p.locator('[data-step="'+key+'"]')).to_contain_text('✓')
        click('收起手册')
        p.reload()
        expect(p.locator('.guide-launch')).to_be_visible()
        assert c.get('/api/state').json()['identity']['starter']==['agreement','affairs','settings']
        c.post('/api/tasks',json={'title':'室友值日','owner':'m2','due':'今天'}).raise_for_status()
        for name in ('清洁用品','误记账单'):
            c.post('/api/bills',json={'title':name,'amount':'12','participants':['m1']}).raise_for_status()
        p.reload()
        click('共同生活')
        expect(p.get_by_role('button',name='完成室友值日',exact=True)).to_be_disabled()
        p.once('dialog',lambda dialog:dialog.accept())
        click('撤销账单')
        expect(p.locator('#bill-history article')).to_have_count(1)
        click('确认本人已结清')
        expect(p.locator('#bill-history article')).to_have_count(2)
        p.locator('#bill-history summary').click()
        expect(p.locator('#bill-history')).to_contain_text('已撤销')
        expect(p.locator('#bill-history button')).to_have_count(0)
        click('设置')
        p.get_by_role('radio',name='大奶蛙').check()
        p.locator('#profile-name').fill('小雨')
        click('保存个人资料')
        expect(p.locator('.profile-heading .avatar img')).to_have_attribute('src','/static/milk/frog.png')
        expect(p.locator('.identity b')).to_have_text('小雨')
        expect(p.locator('#member-add-form,#participation-form')).to_have_count(0)
        expect(p.locator('.settings-menu button')).to_have_count(5)
        click('两端均提示')
        expect(p.locator('.radio-group [aria-pressed=true]')).to_have_text('两端均提示')
        p.wait_for_timeout(350)
        snap('preferences')
        click('高级设置')
        p.locator('#clock-tools summary').click()
        expect(p.locator('#clock-form')).to_be_visible()
        c.put('/api/clock',json={'mode':'simulation','date':'2026-10-28','time':'07:00'}).raise_for_status()
        p.reload()
        p.locator('.clock-alert').click()
        p.once('dialog',lambda d:d.accept())
        click('恢复北京时间')
        expect(p.locator('.clock-alert')).to_have_count(0)
        click('模型与存储')
        expect(p.locator('#settings-form')).to_be_visible()
        expect(p.locator('.settings-menu [aria-current]')).to_have_text('模型与存储')
        click('设备采集')
        expect(p.locator('.sensing-panel')).to_be_visible()
        expect(p.locator('#participation-form')).to_be_visible()
        click('成员与联机')
        expect(p.locator('#member-add-form')).to_be_visible()
        p.locator('[data-action="member-devices"][data-member="m2"]').click()
        expect(p.locator('#connection-member')).to_have_value('m2')
        click('我们的寝室')
        click('全部动态')
        expect(p.locator('h1')).to_have_text('寝室动态')
        click('返回寝室')
        for width in (1366,390):
            p.set_viewport_size({'width':width,'height':850})
            for key in ['overview','affairs','agreement','workflows','private','connection','settings']:
                if key=='workflows':
                    click('调整与协商')
                elif key=='connection':
                    click('设置')
                    click('成员与联机')
                else:
                    p.locator('nav [data-page="'+key+'"]').click()
                expect(p.locator('h1')).to_be_visible()
                if width==1366 and key in ['affairs','private','connection','settings']:
                    if key=='connection':
                        expect(p.get_by_text('返回设置',exact=True)).to_have_count(0)
                        expect(p.locator('.connection-member').first).to_be_visible()
                    if key in ['connection','settings']:
                        expect(p.locator('#toast.visible')).to_have_count(0,timeout=6500)
                        p.wait_for_timeout(300)
                    snap(key)
                if width==390 and key in ['overview','settings']:snap(key+'-mobile')
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (width,key)
        c.put('/api/settings',json={'mode':'demo','model':'demo'}).raise_for_status()
        c.post('/api/demands', json={'text':'希望每天23:30到07:00保持安静'}).raise_for_status()
        proposal=c.post('/api/proposals/generate').raise_for_status().json()
        p.reload()
        click('寝室公约')
        approve=p.locator('[data-action=approve]')
        expect(approve).to_be_enabled()
        approve.click()
        expect(p.locator('.review-member.confirmed')).to_have_count(1)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        p.set_viewport_size({'width':1366,'height':920})
        for num in [2,3]:
            picker=p.locator('#identity-select')
            picker.scroll_into_view_if_needed()
            rect=picker.bounding_box()
            p.mouse.click(rect['x']+rect['width']/2,rect['y']+rect['height']/2)
            p.locator('.select-menu-item').nth(num-1).click()
            expect(approve).to_have_text('以成员 '+str(num)+'身份确认')
            expect(p.locator('.review-member.confirmed')).to_have_count(num-1)
            if num==2:
                p.locator('.milk-review').evaluate("el=>el.scrollIntoView({block:'center'})")
                p.locator('.panel:has(.milk-review)').screenshot(path=str(folder/'review.png'))
            approve.click()
            expect(p.locator('.review-member.confirmed')).to_have_count(num)
        expect(approve).to_have_text('已全员确认生效')
        expect(p.locator('.compact-clauses li').first).to_be_visible()
        expect(p.locator('.compact-clauses + details p').first).not_to_be_visible()
        p.evaluate('window.scrollTo(0,0)')
        expect(p.locator('#toast')).to_have_text('全员已确认，公约已生效。')
        snap('agreement')
        p.get_by_text('条款来源与提醒方式',exact=True).click()
        expect(p.locator('.compact-clauses + details p').first).to_be_visible()
        expect(p.locator('.review-switch')).to_have_count(0)
        assert c.get('/api/state').json()['active_id']==proposal['id']
        click('设置')
        click('成员与联机')
        expect(p.locator('#member-add-form')).to_have_count(0)
        expect(p.get_by_text('添加成员前',exact=False)).to_be_visible()
        assert not errors,errors
        b.close()
        print('daily UI OK')
finally:
    server.terminate()
    server.wait(timeout=10)
