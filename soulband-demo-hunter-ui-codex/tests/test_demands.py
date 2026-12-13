import sys,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app,storage as db

class DemandTests(unittest.TestCase):
    def setUp(self):
        old=db.DB_PATH;db.DB_PATH=Path(__file__).parent/'.data'/('demands-'+uuid.uuid4().hex+'.sqlite3')
        self.addCleanup(setattr,db,'DB_PATH',old)
        self.client=TestClient(app.app,client=('127.0.0.1',9000))
        db.mutate(lambda s:s.update(mode='demo',model='qwen2.5:7b',model_configured=True))
    def test_modify_delete_preserves_covenant_versions(self):
        p=self.client.post('/api/proposals/generate').json()
        for n in range(1,5):self.assertEqual(self.client.post(f"/api/proposals/{p['id']}/approve",headers={'X-Member-Id':f'm{n}'}).status_code,200)
        before=db.read()
        self.assertEqual(self.client.put('/api/demands/r1',json={'text':'新的公开诉求'}).status_code,200)
        self.assertEqual(self.client.post('/api/demands/delete',json={'ids':['r1','r2']}).status_code,200)
        after=db.read()
        self.assertEqual(after['proposals'],before['proposals']);self.assertEqual(after['active_id'],before['active_id'])
        self.assertNotIn('r1',[d['id'] for d in after['demands']])
    def test_permissions_and_atomicity(self):
        remote=TestClient(app.app,client=('192.0.2.1',9001))
        code=self.client.post('/api/access/code',json={'member_id':'m1'}).json()['code']
        token=remote.post('/api/access/redeem',json={'code':code}).json()['token']
        headers={'Authorization':'Bearer '+token,'X-Member-Id':'m2'}
        before=db.read()['demands']
        self.assertEqual(remote.put('/api/demands/r2',json={'text':'越权修改'},headers=headers).status_code,403)
        self.assertEqual(remote.post('/api/demands/delete',json={'ids':['r1','r2']},headers=headers).status_code,403)
        self.assertEqual(self.client.post('/api/demands/delete',json={'ids':['r1','missing']}).status_code,404)
        self.assertEqual(self.client.put('/api/demands/r1',json={'text':'  '}).status_code,400)
        self.assertEqual(db.read()['demands'],before)
        self.assertEqual(remote.put('/api/demands/r1',json={'text':'本人可以修改'},headers=headers).status_code,200)
    def test_feedback_hidden_until_real_reminder_context(self):
        self.assertEqual(self.client.get('/api/state').json()['feedback_options'],[])
        p=self.client.post('/api/proposals/generate').json()
        for n in range(1,5):self.client.post(f"/api/proposals/{p['id']}/approve",headers={'X-Member-Id':f'm{n}'})
        self.client.post('/api/analyze')
        self.assertIn('m2',[m['id'] for m in self.client.get('/api/state').json()['feedback_options']])
        self.client.put('/api/clock',json={'date':'2026-10-28','time':'15:00','mode':'simulation'})
        self.assertEqual(self.client.get('/api/state').json()['feedback_options'],[])

if __name__=='__main__':unittest.main()
