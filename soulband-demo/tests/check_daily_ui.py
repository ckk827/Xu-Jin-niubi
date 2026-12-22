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
        b=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-gpu'] if os.getenv('MANUAL_BENCH') else [])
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
        p.locator('#profile-account').fill('daily-user')
        p.locator('#profile-name').fill('小禾')
        secret=uuid.uuid4().hex
        p.locator('#new-password').fill(secret)
        p.locator('#repeat-password').fill(secret+'x')
        click('创建本机账户')
        expect(p.locator('#toast')).to_contain_text('不一致')
        p.locator('#repeat-password').fill(secret)
        click('创建本机账户')
        expect(p.locator('h1')).to_have_text('欢迎来到宿伴')
        c.post('/api/local-account/login',json={'password':secret}).raise_for_status()
        p.reload()
        expect(p.locator('.milk-hero')).to_contain_text('小禾')
        snap('welcome')
        click('创建寝室')
        expect(p.locator('#room-member-count')).to_be_attached()
        click('取消')
        c.put('/api/room/setup',json={'member_count':3}).raise_for_status()
        p.reload()
        expect(p.locator('h1')).to_have_text('为寝室选择 AI')
        # Save the actual settings form without downloading a model or starting a service.
        p.route('**/api/settings/local-setup',lambda route:route.fulfill(json={'running':False}))
        rect=p.locator('#model-mode').bounding_box()
        p.mouse.click(rect['x']+30,rect['y']+rect['height']/2)
        p.locator('.select-menu-item').filter(has_text='Ollama').click()
        click('保存并准备本地模型')
        expect(p.locator('h1')).to_have_text('我们的寝室')
        expect(p.locator('.home-grid .task-line')).to_have_count(0)
        expect(p.locator('.milk-grid:has(.milk-stack)')).not_to_contain_text('模型连接已保存')
        p.emulate_media(reduced_motion='no-preference')
        expect(p.locator('.gift-hello')).to_contain_text('小禾')
        expect(p.locator('.manual-layer')).to_have_count(0)
        snap('greeting')
        click('看看礼物')
        p.wait_for_timeout(1180)
        snap('lift')
        expect(p.locator('.gift-offer .guide-launch')).to_be_enabled()
        snap('gift')
        click('收下奶蛙修炼手册')
        expect(p.locator('.gift-dock .guide-launch')).to_be_visible()
        p.wait_for_timeout(820)
        snap('dock')
        click('奶蛙修炼手册')
        expect(p.locator('.manual-voice')).to_contain_text('制定寝室公约')
        click('收起手册')
        p.reload()
        expect(p.locator('.guide-launch')).to_be_visible()
        expect(p.locator('.guide-pal')).to_have_count(0)
        expect(p.locator('.gift-scene')).to_have_count(0)
        book = p.locator('.guide-book')
        expect(book).to_have_css('width','69px')
        expect(book).to_have_css('height','81px')
        expect(book.locator('img')).to_have_css('width','48px')
        expect(book).to_have_css('animation-iteration-count','infinite')
        original = p.viewport_size
        for width in (390, 960, 1440):
            p.set_viewport_size({'width':width,'height':750})
            expect(book).to_be_in_viewport(ratio=1)
        p.set_viewport_size(original)
        snap('home')
        p.evaluate("void act(()=>new Promise(resolve=>window.finishBusy=resolve))")
        p.locator('.guide-launch').click()
        expect(p.locator('.manual-layer')).to_be_visible()
        click('收起手册')
        p.evaluate("window.finishBusy()")
        p.wait_for_function("!ui.busy")
        if os.getenv('MANUAL_BENCH'):
            print(p.evaluate("""async()=>{
              const frame=()=>new Promise(requestAnimationFrame);
              const times={};
              async function measure(action,target){
                await frame();
                const start=performance.now();
                document.querySelector('[data-action="'+action+'"]').click();
                do { await frame(); if(performance.now()-start>5000)throw Error(action); }
                while(!document.querySelector(target+':not(:disabled)'));
                await frame();
                (times[action]??=[]).push(Math.round(performance.now()-start));
              }
              for(let i=0;i<8;i++){
                await measure('starter-open','.manual-close');
                await measure('starter-visit','.guide-note');
                await measure('starter-close','.guide-launch');
                await measure('starter-open','.manual-close');
                await measure('starter-close','.guide-launch');
              }
              return times;
            }"""),flush=True)
            b.close()
            sys.exit(0)
        click('奶蛙修炼手册')
        spread=p.locator('.manual-spread')
        expect(spread.locator('.manual-row')).to_have_count(3)
        expect(spread.locator('.manual-tick')).to_have_count(0)
        def section(key):
            tab=spread.locator(f'[data-action="manual-section"][data-section="{key}"]')
            tab.click()
            expect(tab).to_have_attribute('aria-pressed','true')
        for key,label in [('daily','每天 00:00 刷新'),('weekly','每周一 04:00 刷新')]:
            section(key)
            if key=='weekly': expect(spread).to_contain_text('本周和奶蛙聊天 5 次')
            expect(spread.locator('.manual-list')).to_contain_text(label)
            expect(spread.locator('.manual-row')).to_have_count(2 if key=='daily' else 3)
            snap(key)
        section('starter')
        for width in (390,800,1366):
            p.set_viewport_size({'width':width,'height':750})
            assert spread.evaluate('el=>el.scrollWidth<=el.clientWidth')
            if width==390:
                section('weekly')
                assert spread.evaluate('el=>el.scrollWidth<=el.clientWidth')
                snap("manual-narrow")
                section('starter')
        p.set_viewport_size(original)
        p.keyboard.press("Escape")
        expect(spread).to_have_count(0)
        expect(p.locator('.guide-launch')).to_be_focused()
        click('奶蛙修炼手册')
        growth=p.locator('.frog-growth')
        expect(growth).to_contain_text('Lv.1')
        expect(growth).to_contain_text('累计 0 经验')
        def practice(key,again=False):
            p.locator('[data-step="'+key+'"]').click()
            nav=p.locator('.nav [data-page="'+key+'"].guide-focus')
            if not again and key=='agreement':
                snap('spot')
            shade=p.locator('#practice-shade')
            assert shade.evaluate('''el=>{
                const r=el.getBoundingClientRect(),layout=document.querySelector('.layout').getBoundingClientRect();
                return r.left===0&&r.top===0&&r.right>=layout.right&&r.bottom===innerHeight&&r.width<=innerWidth;
            }''')
            nav.click()
            expect(shade.locator('path')).to_have_count(1)
            expect(p.locator('#practice-panel')).to_be_visible()
            if key=='settings':
                expect(p.locator('.home-award')).to_contain_text('温暖的家')
                p.locator('#practice-panel label').filter(has_text='小奶蛙').click()
                click('下一步')
            p.locator('#trial-text').fill('练习内容')
            if key=='agreement' and not again:
                before=p.locator('#trial-text').element_handle()
                c.put('/api/profile',json={'name':'小禾','avatar':'little'}).raise_for_status()
                p.evaluate('refresh(false)')
                assert before.evaluate('el=>el===document.querySelector("#trial-text")')
                expect(p.locator('#trial-text')).to_have_value('练习内容')
                snap('practice')
            click('下一步')
            if key=='affairs':
                p.locator('#trial-amount').fill('12.50')
                click('下一步')
                participants=p.locator('#practice-panel input[type=checkbox]')
                participants.first.check()
                participants.nth(1).check()
                click('下一步')
            p.locator('.practice-submit button').click()
            result=p.locator('.practice-result')
            expect(result).to_contain_text('练习内容')
            if key=='agreement':
                result.get_by_text('生成公约草案').click()
                expect(result).to_contain_text('公约草案 · 待确认')
                result.get_by_text('确认此版本').click()
                result.get_by_text('模拟全员确认').click()
                expect(result).to_contain_text('已生效')
            if key=='affairs':
                result.get_by_text('记一笔公共账单').click()
                snap('settle')
                result.get_by_text('确认本人已结清').click()
                expect(result).to_contain_text('已结清')
                expect(result).to_contain_text('待结清')
                expect(result).to_contain_text('6.25')
                result.get_by_text('查看归档示例').click()
                expect(result).not_to_contain_text('待结清')
                expect(result).to_contain_text('已归档账单')
            click('完成练习')
        before=c.get('/api/state').json()
        for level,key in enumerate(('agreement','affairs','settings'),2):
            practice(key)
            expect(p.locator('[data-step="'+key+'"]')).to_contain_text('✓')
            expect(growth).to_contain_text(f'Lv.{level}')
            expect(growth).to_contain_text(f'累计 {(level-1)*30} 经验')
            expect(spread.locator('.manual-tick')).to_have_count(level-1)
            if level==2:
                snap("growth")
                c.put('/api/starter/agreement',json={}).raise_for_status()
                assert c.get('/api/state').json()['identity']['growth']['xp']==30
        expect(growth).to_contain_text('已满级')
        writes=[]
        p.on('request',lambda r:writes.append(r.url) if '/api/starter/' in r.url else None)
        p.set_viewport_size({'width':390,'height':780})
        practice('agreement',again=True)
        p.set_viewport_size(original)
        expect(spread).to_be_visible()
        assert not writes,writes
        after=c.get('/api/state').json()
        assert after['bills']==before['bills'] and after['demands']==before['demands']
        assert after['members'][0]['name']=='小禾'
        click('收起手册')
        expect(book).to_have_css('animation-name','guide-breathe')
        p.reload()
        expect(p.locator('.guide-launch')).to_be_visible()
        click('奶蛙修炼手册')
        expect(growth).to_contain_text('已满级')
        click('收起手册')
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
        expect(p.locator('.profile-heading .avatar img')).to_have_attribute('src','/static/milk/big-frog.jpg')
        expect(p.locator('.identity b')).to_have_text('小雨')
        expect(p.locator('#member-add-form,#participation-form')).to_have_count(0)
        expect(p.locator('.settings-menu button')).to_have_count(5)
        click('两端均提示')
        expect(p.locator('.radio-group [aria-pressed=true]')).to_have_text('两端均提示')
        p.wait_for_timeout(350)
        snap('preferences')
        click('高级设置')
        expect(p.locator('#clock-tools')).to_have_count(0)
        expect(p.locator('#identity-select')).to_have_count(0)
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
        p.evaluate("localStorage.setItem('soulband-member','m1')")
        p.reload()
        click('设置')
        click('个人与通知')
        p.get_by_text('修改登录密码',exact=True).click()
        p.locator('#old-password').fill(secret)
        p.locator('#new-password').fill(secret+'new')
        p.locator('#repeat-password').fill(secret+'new')
        click('保存密码')
        expect(p.locator('#toast')).to_contain_text('密码已保存')
        click('退出本机登录')
        expect(p.locator('#login-password')).to_be_visible()
        p.locator('#login-account').fill('daily-user')
        p.locator('#login-password').fill(secret)
        click('登录宿伴')
        expect(p.locator('#login-error')).not_to_be_empty()
        p.locator('#login-password').fill(secret+'new')
        click('登录宿伴')
        expect(p.locator('.identity b')).to_have_text('小雨')
        assert not errors,errors
        b.close()
        print('daily UI OK')
finally:
    server.terminate()
    server.wait(timeout=10)
