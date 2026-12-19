"""Task management and 08:00 generation against real isolated SQLite files."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import storage as db
import task_settings


class TaskSettingsTests(unittest.TestCase):
    def setUp(self):
        previous = db.DB_PATH
        db.DB_PATH = Path(__file__).parent / '.data' / ('tasks-' + uuid.uuid4().hex + '.sqlite3')
        self.addCleanup(setattr, db, 'DB_PATH', previous)
        db.mutate(lambda s: s.update(clock={'date': '2026-12-09', 'time': '07:59'}, mode='unconfigured'))
        self.client = TestClient(app.app, client=('127.0.0.1', 9000))

    def request(self, path, method='POST', body=None, status=200, headers=None, client=None):
        response = (client or self.client).request(method, '/api'+path, json=body, headers=headers or {})
        self.assertEqual(response.status_code, status, response.text)
        return response.json()

    def plan(self, **changes):
        body = dict(title='检查门窗', standard='确认门窗关好', members=['m3', 'm1'],
                    start='2026-12-09', days=5, mode='batch', enabled=True)
        body.update(changes)
        return self.request('/task-settings', body=body)

    def clock(self, day, time):
        db.mutate(lambda s: s.update(clock={'date': day, 'time': time}))

    def tasks(self, setting):
        return [t for t in db.read()['tasks'] if t.get('setting_id') == setting['id']]

    def test_batch_uses_selected_task_order_and_dates_and_survives_read(self):
        result = self.plan()
        tasks = self.tasks(result['setting'])
        self.assertEqual([t['owner'] for t in tasks], ['m3', 'm1', 'm3', 'm1', 'm3'])
        self.assertEqual([t['due'] for t in tasks], ['2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13'])
        self.assertTrue(all(t['title']=='检查门窗' and t['standard']=='确认门窗关好' for t in tasks))
        state = self.request('/state', method='GET')
        self.assertEqual(state['task_settings'][0]['members'], ['m3', 'm1'])
        self.assertEqual(len(result['items']), 5)

    def test_batch_delete_selected_only_and_validation_is_atomic(self):
        tasks=self.plan(days=3)['items']
        self.request('/tasks/delete',body={'ids':[tasks[0]['id'],'missing']},status=404)
        self.assertTrue(all(any(t['id']==v['id'] for t in db.read()['tasks']) for v in tasks))
        self.request('/tasks/delete',body={'ids':[tasks[0]['id'],tasks[0]['id']]},status=400)
        self.request('/tasks/delete',body={'ids':[]},status=422)
        self.request('/tasks/delete',body={'ids':[tasks[0]['id'],tasks[2]['id']]})
        self.assertEqual([t['id'] for t in db.read()['tasks'] if t.get('setting_id')==tasks[0]['setting_id']],[tasks[1]['id']])

    def test_batch_delete_remote_cannot_spoof_any_member(self):
        tasks=self.plan(days=2)['items']
        remote=TestClient(app.app,client=('192.0.2.10',9001))
        code=self.request('/access/code',body={'member_id':'m3'})['code']
        token=self.request('/access/redeem',body={'code':code},client=remote)['token']
        self.request('/tasks/delete',body={'ids':[t['id'] for t in tasks]},client=remote,
                     headers={'Authorization':'Bearer '+token,'X-Member-Id':'m1'},status=403)
        self.assertEqual(len(self.tasks(db.read()['task_settings'][0])),2)

    def test_batch_edit_preserves_old_work_and_only_adds_missing_dates(self):
        result = self.plan()
        setting = result['setting']
        first = result['items'][0]
        self.request('/tasks/'+first['id']+'/toggle', status=403)
        self.request('/tasks/'+first['id']+'/toggle', headers={'X-Member-Id':first['owner']})
        changed = {k: setting[k] for k in ('title','standard','members','start','mode','days','enabled','revision')}
        changed.update(days=7, title='晚间检查门窗', members=['m2','m4'])
        revised = self.request('/task-settings/'+setting['id'], method='PUT', body=changed)
        self.assertEqual(len(revised['items']), 2)
        saved = next(t for t in self.tasks(setting) if t['id']==first['id'])
        self.assertTrue(saved['done'])
        self.assertEqual(saved['title'], '检查门窗')
        self.request('/task-settings/'+setting['id'], method='PUT', body=changed, status=409)
        changed['revision'] = revised['setting']['revision']
        self.assertEqual(self.request('/task-settings/'+setting['id'], method='PUT', body=changed)['items'], [])

    def test_daily_0800_only_today_and_restart_and_clock_rewind_do_not_duplicate(self):
        result = self.plan(mode='daily')
        setting = result['setting']
        self.assertEqual(result['items'], [])
        self.assertEqual(task_settings.tick(), [])
        self.clock('2026-12-09','08:00')
        self.assertEqual(len(task_settings.tick()), 1)
        self.assertEqual(self.tasks(setting)[0]['owner'], 'm3')
        revision = db.read()['revision']
        self.assertEqual(task_settings.tick(), [])
        self.assertEqual(db.read()['revision'], revision)
        env = {**os.environ, 'SOULBAND_DB': str(db.DB_PATH)}
        output = subprocess.check_output([sys.executable,'-c','import task_settings,json;print(json.dumps(task_settings.tick()))'],
                                        cwd=Path(__file__).resolve().parents[1], env=env)
        self.assertEqual(json.loads(output), [])
        self.clock('2026-12-12','14:00')
        self.assertEqual(len(task_settings.tick()), 1)
        self.assertEqual([t['due'] for t in self.tasks(setting)], ['2026-12-09','2026-12-12'])
        self.assertEqual(self.tasks(setting)[1]['owner'], 'm1')
        self.clock('2026-12-09','08:00')
        self.assertEqual(task_settings.tick(), [])

    def test_delete_daily_task_does_not_resurrect_and_pause_and_stop_keep_tasks(self):
        self.clock('2026-12-09','09:00')
        result = self.plan(mode='daily')
        setting = result['setting']
        first = result['items'][0]
        self.request('/tasks/'+first['id'], method='DELETE')
        self.assertEqual(task_settings.tick(), [])
        self.assertEqual(self.tasks(setting), [])
        body = {k: setting[k] for k in ('title','standard','members','start','mode','days','enabled','revision')}
        body['enabled'] = False
        paused = self.request('/task-settings/'+setting['id'], method='PUT', body=body)
        self.clock('2026-12-10','12:00')
        self.assertEqual(task_settings.tick(), [])
        body.update(enabled=True, revision=paused['setting']['revision'])
        resumed = self.request('/task-settings/'+setting['id'], method='PUT', body=body)
        self.assertEqual(len(resumed['items']), 1)
        self.request('/task-settings/'+setting['id'], method='DELETE')
        self.clock('2026-12-11','08:00')
        self.assertEqual(task_settings.tick(), [])
        self.assertEqual(len(self.tasks(setting)), 1)

    def test_single_task_edit_and_delete_cancel_pending_swaps(self):
        tasks = self.plan(days=3)['items']
        swap = self.request('/swaps',body={'task_id':tasks[1]['id'],'other_task_id':tasks[0]['id']})
        self.request('/tasks/'+tasks[0]['id'],method='DELETE')
        self.request('/swaps/'+swap['id']+'/vote',body={'approve':True},headers={'X-Member-Id':'m3'},status=409)
        self.assertEqual(db.read()['swaps'][-1]['status'], 'cancelled')
        task = tasks[1]
        edited = self.request('/tasks/'+task['id'], method='PUT',body={'title':'只改这一次','owner':'m4','due':'2026-12-14','standard':'检查完成'})
        self.assertEqual((edited['owner'],edited['title']), ('m4','只改这一次'))
        self.assertEqual(next(t for t in db.read()['tasks'] if t['id']==tasks[2]['id'])['title'], '检查门窗')

    def test_remote_credentials_cannot_spoof_delete_or_change_other_settings(self):
        result = self.plan(days=1)
        remote = TestClient(app.app, client=('192.0.2.10',9001))
        code = self.request('/access/code',body={'member_id':'m2'})['code']
        token = self.request('/access/redeem',body={'code':code},client=remote)['token']
        headers={'Authorization':'Bearer '+token,'X-Member-Id':'m1'}
        self.request('/tasks/'+result['items'][0]['id'],method='DELETE',headers=headers,client=remote,status=403)
        self.request('/task-settings/'+result['setting']['id'],method='DELETE',headers=headers,client=remote,status=403)
        code = self.request('/access/code',body={'member_id':'m3'})['code']
        token = self.request('/access/redeem',body={'code':code},client=remote)['token']
        self.request('/tasks/'+result['items'][0]['id'],method='DELETE',headers={'Authorization':'Bearer '+token},client=remote)

    def test_invalid_members_dates_blank_and_large_range_do_not_write(self):
        before=db.read()
        for change,status in [({'members':['m1','m1']},400),({'members':['missing']},400),
                              ({'title':'  '},400),({'start':'2026-02-30'},400),
                              ({'members':[]},422),({'days':366},422)]:
            body=dict(title='门窗',members=['m1'],start='2026-12-09',days=7)
            body.update(change)
            self.request('/task-settings',body=body,status=status)
        self.assertEqual(db.read(),before)

    def test_concurrent_ticks_and_busy_model_generate_one_task_only(self):
        result = self.plan(mode='daily')
        self.clock('2026-12-09','08:00')
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _:task_settings.tick(), range(4)))
        self.assertEqual(len(self.tasks(result['setting'])),1)
        self.clock('2026-12-10','08:00')
        async def run():
            async with app.INFERENCE_LOCK:
                await app.scheduler_step()
        asyncio.run(run())
        self.assertEqual(len(self.tasks(result['setting'])),2)


if __name__=='__main__':unittest.main()
