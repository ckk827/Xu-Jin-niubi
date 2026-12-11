"""Capture every navigation page on desktop and phone against an isolated host."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]

def main():
    phase=sys.argv[1] if len(sys.argv)>1 else 'after'
    reading=phase.startswith('reading-')
    out=ROOT.parent/('output/reading-layout-2026-12-11' if reading else 'output/layout-cleanup-2026-12-10')/phase
    out.mkdir(parents=True,exist_ok=True)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(ROOT/'tests/.data'/('layout-'+uuid.uuid4().hex+'.sqlite3'))}
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,
                            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    errors=[];checks=[]
    try:
        for _ in range(100):
            try:urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health',timeout=1).close();break
            except OSError:time.sleep(.1)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            for width,height,label in [(1440,1080,'desktop'),(390,844,'phone')]:
                page=browser.new_page(viewport={'width':width,'height':height})
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
                page.goto(f'http://127.0.0.1:{port}')
                if reading and label=='desktop':
                    page.get_by_role('button',name='诉求与公约',exact=True).click()
                    page.locator('#demand-text').fill('希望公共物品用完后及时补充，并在账单中写清用途和实际参与人员。考试周大家作息不同，有临时安排时提前商量；已经确认的安排需要修改时，请重新征求相关成员意见。')
                    page.get_by_role('button',name='提交诉求',exact=True).click()
                    expect(page.locator('.demand-card')).to_have_count(5)
                    page.get_by_role('button',name='综合需求，生成公约草案',exact=True).click()
                    expect(page.locator('.clause-block').first).to_be_visible(timeout=30000)
                    page.get_by_role('button',name='公共事务',exact=True).click()
                    page.locator('#bill-title').fill('本周公共清洁用品与垃圾袋统一采购费用')
                    page.locator('#bill-amount').fill('56.80')
                    page.get_by_role('button',name='记一笔公共账单',exact=True).click()
                    expect(page.locator('.bill').first).to_be_visible()
                pages=[('agreement','诉求与公约'),('affairs','公共事务')] if reading else [('overview','寝室概览'),('models','模型连接'),('agreement','诉求与公约'),('affairs','公共事务'),('workflows','协商与工具'),('private','私密沟通'),('settings','演示与设置')]
                for name,title in pages:
                    page.get_by_role('button',name=title,exact=True).click()
                    expect(page.locator('.content h1')).to_be_visible()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(label,name)
                    if phase=='after':
                        expect(page.locator('.side-caption,.side-note,.quote-card,.panel-num,.footer')).to_have_count(0)
                    if reading:expect(page.locator('#toast')).not_to_have_class('visible',timeout=7000)
                    page.screenshot(path=str(out/f'{label}-{name}.png'),full_page=True)
                    checks.append(f'{label}-{name}')
                page.close()
            browser.close()
        assert not errors,errors
        result={'phase':phase,'checks':checks,'count':len(checks),'errors':errors,'hardware_phone':False}
        (out/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:server.terminate();server.wait(timeout=10)

if __name__=='__main__':main()
