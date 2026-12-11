import unittest,uuid,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app,storage as db

class ConnectionTests(unittest.TestCase):
    def setUp(self):
        old=db.DB_PATH;db.DB_PATH=Path(__file__).parent/'.data'/('connection-'+uuid.uuid4().hex+'.sqlite3')
        self.addCleanup(setattr,db,'DB_PATH',old)
        self.local=TestClient(app.app,client=('127.0.0.1',1000))
        self.remote=TestClient(app.app,client=('192.0.2.10',1001))
    def test_codes_bind_selected_member_and_are_one_use(self):
        for device in ('phone','pc','web'):
            response=self.local.post('/api/connection/pair-code',json={'member_id':'m3','device':device})
            self.assertEqual(response.status_code,200,response.text)
            code=response.json()['code']
            path='/api/mobile/pair' if device=='phone' else '/api/access/redeem'
            data={'code':code,'installation_id':'test-phone-install'} if device=='phone' else {'code':code,'platform':device}
            paired=self.remote.post(path,json=data)
            self.assertEqual(paired.status_code,200,paired.text)
            self.assertEqual(paired.json()['member_id'],'m3')
            self.assertEqual(self.remote.post(path,json=data).status_code,401)
    def test_remote_and_seat_cannot_manage_host(self):
        token=self.local.post('/api/demo/seat',json={'member_id':'m2'}).json()['token']
        for client,headers in [(self.remote,{}),(self.local,{'Authorization':'Bearer '+token})]:
            for path in ('start','stop','pair-code','revoke','join-invitation'):
                response=client.post('/api/connection/'+path,headers=headers,json={'member_id':'m1','device':'pc'})
                self.assertIn(response.status_code,(401,403),response.text)
            self.assertIn(client.get('/api/connection/status',headers=headers).status_code,(401,403))
            self.assertIn(client.get('/api/connection/invitation',headers=headers,params={'address':'https://192.0.2.10:8766'}).status_code,(401,403))
    def test_expired_and_revoked_credentials_fail(self):
        value=self.local.post('/api/connection/pair-code',json={'member_id':'m2','device':'pc'}).json()
        db.mutate(lambda s:[v.update(expires=time.time()-1) for v in s['access_codes'].values()])
        self.assertEqual(self.remote.post('/api/access/redeem',json={'code':value['code'],'platform':'pc'}).status_code,401)
        value=self.local.post('/api/connection/pair-code',json={'member_id':'m2','device':'phone'}).json()
        token=self.remote.post('/api/mobile/pair',json={'code':value['code'],'installation_id':'test-phone-install'}).json()['token']
        self.assertEqual(self.local.post('/api/connection/revoke',json={'member_id':'m2','device':'phone'}).status_code,200)
        self.assertEqual(self.remote.get('/api/state',headers={'Authorization':'Bearer '+token}).status_code,401)

    def test_join_invitation_requires_active_host_before_issuing_code(self):
        result=self.local.post('/api/connection/join-invitation',json={'member_id':'m2'})
        self.assertEqual(result.status_code,409,result.text)
        self.assertFalse(db.read().get('access_codes'))

if __name__=='__main__':unittest.main()
