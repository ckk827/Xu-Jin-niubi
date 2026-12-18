"""Check the main milk UI with a disposable private database."""
import os, socket, subprocess, sys, time, uuid
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
folder = root / 'tests/.data' / ('daily-' + uuid.uuid4().hex)
folder.mkdir(parents=True)
env = dict(os.environ, SOULBAND_DB=str(folder/'test.sqlite3'), SOULBAND_CACHE_CONFIG=str(folder/'cache.json'),
           SOULBAND_MILK_UI='1', SOULBAND_INITIAL_MODE='unconfigured')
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
        expect(p.locator('h1')).to_have_text('欢迎来到宿伴')
        snap('welcome')
        click('创建寝室')
        expect(p.locator('#room-member-count')).to_be_attached()
        click('取消')
        c.put('/api/room/setup',json={'member_count':3}).raise_for_status()
        p.reload()
        expect(p.locator('h1')).to_have_text('为寝室选择 AI')
        c.put('/api/settings',json={'mode':'ollama','model':'qwen3:8b'}).raise_for_status()
        p.reload()
        expect(p.locator('h1')).to_have_text('寝室概览')
        expect(p.locator('.milk-tasks progress')).to_have_count(0)
        expect(p.locator('.milk-stack')).not_to_contain_text('模型连接已保存')
        snap('home')
        click('设置')
        p.locator('#profile-name').fill('小雨')
        click('保存我的昵称')
        expect(p.locator('.identity b')).to_have_text('小雨')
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
        click('返回设置')
        click('设备采集')
        expect(p.locator('.sensing-panel')).to_be_visible()
        for width in (1366,390):
            p.set_viewport_size({'width':width,'height':850})
            for key in ['overview','affairs','agreement','workflows','private','connection','settings']:
                p.locator('nav [data-page="'+key+'"]').click()
                expect(p.locator('h1')).to_be_visible()
                if width==390 and key in ['overview','settings']:snap(key+'-mobile')
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (width,key)
        c.put('/api/settings',json={'mode':'demo','model':'demo'}).raise_for_status()
        c.post('/api/demands', json={'text':'希望每天23:30到07:00保持安静'}).raise_for_status()
        proposal=c.post('/api/proposals/generate').raise_for_status().json()
        p.reload()
        click('诉求与公约')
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
        expect(p.locator('.review-switch')).to_have_count(0)
        assert c.get('/api/state').json()['active_id']==proposal['id']
        assert not errors,errors
        b.close()
        print('daily UI OK')
finally:
    server.terminate()
    server.wait(timeout=10)
