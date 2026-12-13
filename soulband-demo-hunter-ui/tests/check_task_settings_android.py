"""Native APK task settings on API 35 over project-CA HTTPS; isolated host DB."""
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
import uuid

import check_android_ui as mobile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT.parent/'output/tasks-2026-12-09/android'


def main():
    OUT.mkdir(parents=True,exist_ok=True);mobile.OUT=OUT
    assert mobile.adb('shell','getprop','sys.boot_completed').strip()=='1'
    staged=Path('D:/SoulbandBuild/qa/Soulband-v0.5.1-debug.apk')
    shutil.copy2(ROOT.parent/'output/apk/Soulband-v0.5.1-debug.apk',staged)
    assert 'Success' in mobile.adb('install','-r',str(staged))
    mobile.adb('logcat','-b','crash','-c')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env={**os.environ,'SOULBAND_INITIAL_MODE':'demo','SOULBAND_DB':str(ROOT/'tests/.data'/('task-android-'+uuid.uuid4().hex+'.sqlite3'))}
    log=(OUT/'server.log').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port',str(port),
                             '--ssl-keyfile','data/tls/server.key','--ssl-certfile','data/tls/server.crt'],
                            cwd=ROOT,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    context=ssl.create_default_context(cafile=str(ROOT/'data/tls/soulband-ca.crt'))
    checks=[]
    def request(path,data=None,method=None):
        req=urllib.request.Request(f'https://127.0.0.1:{port}/api'+path,
            data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'},method=method)
        with urllib.request.urlopen(req,context=context,timeout=15) as response:return json.load(response)
    def shot(name):
        result=subprocess.run([str(mobile.ADB),'-s',mobile.DEVICE,'exec-out','screencap','-p'],capture_output=True,check=True,timeout=30)
        (OUT/(name+'.png')).write_bytes(result.stdout);checks.append(name)
    def by_description(description):
        for _ in range(9):
            found=next((n for n in mobile.nodes() if n.attrib.get('content-desc')==description),None)
            if found is not None:return found
            mobile.adb('shell','input','swipe','500','1950','500','700','250')
        raise AssertionError('Native control not visible: '+description)
    def field(description,value):
        mobile.tap_node(by_description(description))
        mobile.adb('shell','input','keycombination','113','29')
        mobile.adb('shell','input','text',value.replace(' ','%s'))
        mobile.adb('shell','input','keyevent','111')
    def wait_for(check):
        for _ in range(30):
            if check():return
            time.sleep(.5)
        raise AssertionError('Expected persisted native mutation did not occur')
    def clock(day,stamp):return request('/clock',{'date':day,'time':stamp,'mode':'simulation'},'PUT')
    try:
        for _ in range(120):
            try:request('/health');break
            except OSError:time.sleep(.1)
        clock('2026-12-09','07:59')
        code=request('/mobile/pair-code',{})['code']
        mobile.adb('shell','am','force-stop','cn.soulband.app')
        mobile.adb('shell','am','start','-f','0x10008000','-n','cn.soulband.app/.MainActivity')
        time.sleep(2)
        mobile.enter(0,f'https://10.0.2.2:{port}');mobile.enter(1,code)
        mobile.click('使用配对码绑定这台手机')
        mobile.find('已绑定：小林',True)
        mobile.click('进入公约、协商与公共事务',True)
        mobile.page('公共事务');shot('01-native-task-controls')
        mobile.click('任务设置');mobile.click('新建任务设置')
        field('任务名称','Native doors');field('完成标准','Lock doors and windows');field('排班天数','3')
        mobile.click('一诺 · 第',True)
        mobile.click('子航 · 第',True)
        mobile.tap_node(by_description('上移阿泽'))
        shot('02-native-ordered-members')
        mobile.click('保存')
        wait_for(lambda:any(s['title']=='Native doors' for s in request('/state')['task_settings']))
        setting=next(s for s in request('/state')['task_settings'] if s['title']=='Native doors')
        tasks=[t for t in request('/state')['tasks'] if t.get('setting_id')==setting['id']]
        assert [t['owner'] for t in tasks]==['m2','m1','m2'],tasks
        assert [t['due'] for t in tasks]==['2026-12-09','2026-12-10','2026-12-11']
        shot('03-native-batch-generated')
        mobile.click('删除任务 '+tasks[0]['id'],True)
        mobile.click('确认删除')
        wait_for(lambda:not any(t['id']==tasks[0]['id'] for t in request('/state')['tasks']))
        shot('04-native-single-task-deleted')
        mobile.click('编辑任务 '+tasks[1]['id'],True)
        field('任务名称','Native edited once');mobile.click('保存')
        wait_for(lambda:any(t['title']=='Native edited once' for t in request('/state')['tasks']))
        shot('05-native-single-task-edited')
        mobile.click('任务设置',True);mobile.click('新建任务设置')
        field('任务名称','Native daily doors')
        mobile.tap_node(by_description('排班方式'));mobile.click('每日自动循环')
        shot('06-native-daily-setting')
        mobile.click('保存')
        wait_for(lambda:any(s['title']=='Native daily doors' for s in request('/state')['task_settings']))
        daily=next(s for s in request('/state')['task_settings'] if s['title']=='Native daily doors')
        assert not any(t.get('setting_id')==daily['id'] for t in request('/state')['tasks'])
        clock('2026-12-09','08:00')
        wait_for(lambda:len([t for t in request('/state')['tasks'] if t.get('setting_id')==daily['id']])==1)
        mobile.click('刷新共享记录',True)
        mobile.find('每日 08:00 自动添加当天任务',True)
        shot('07-native-live-daily-task')
        mobile.click('任务设置',True);mobile.click('Native daily doors');mobile.click('编辑任务设置')
        mobile.click('启用每日循环',True);mobile.click('保存')
        wait_for(lambda:not next(s for s in request('/state')['task_settings'] if s['id']==daily['id'])['enabled'])
        clock('2026-12-10','08:00');time.sleep(2.5)
        assert len([t for t in request('/state')['tasks'] if t.get('setting_id')==daily['id']])==1
        shot('08-native-paused-daily')
        mobile.click('任务设置',True);mobile.click('Native daily doors');mobile.click('删除设置，保留已生成任务')
        mobile.click('确认删除')
        wait_for(lambda:not any(s['id']==daily['id'] for s in request('/state')['task_settings']))
        assert len([t for t in request('/state')['tasks'] if t.get('setting_id')==daily['id']])==1
        shot('09-native-remove-setting-keeps-work')
        crashes=mobile.adb('logcat','-b','crash','-d')
        assert 'cn.soulband.app' not in crashes,crashes
        result={'count':len(checks),'checks':checks,'transport':'HTTPS with project CA',
                'android_api':35,'device':mobile.DEVICE,'hardware_phone':False,'crashes':False}
        (OUT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally:
        mobile.adb('shell','am','force-stop','cn.soulband.app')
        server.terminate();server.wait(timeout=10);log.close()


if __name__=='__main__':main()
