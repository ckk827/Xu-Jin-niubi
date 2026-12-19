import json,sqlite3,unittest,uuid,sys,time
from unittest.mock import patch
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
    def test_device_revocation_and_invite_scope(self):
        def issue(device, member="m2"):
            return self.local.post("/api/connection/pair-code", json={"member_id":member,"device":device}).raise_for_status().json()["code"]

        def redeem(code, platform):
            return self.remote.post("/api/access/redeem", json={"code":code,"platform":platform})

        pc = issue("pc")
        self.assertEqual(redeem(pc,"web").status_code,409)
        token = redeem(pc,"pc").raise_for_status().json()["token"]
        auth = {"Authorization":"Bearer "+token}
        self.assertEqual(self.local.post("/api/access/code",headers=auth,json={"member_id":"m3"}).status_code,403)
        self.remote.post("/api/pc/heartbeat",headers=auth,json={"sequence":1,"sampled_at":time.time(),
            "idle_seconds":1,"locked":False,"session_active":True}).raise_for_status()
        web = redeem(issue("web"),"web").raise_for_status().json()["token"]
        old, new, other = issue("pc"), issue("pc"), issue("pc","m3")
        self.assertEqual(redeem(old,"pc").status_code,401)
        body = {"member_id":"m2","device":"pc"}
        self.local.post("/api/connection/cancel-invite",json=body).raise_for_status()
        self.assertEqual(redeem(new,"pc").status_code,401)
        self.remote.get("/api/state",headers=auth).raise_for_status()
        pending = issue("pc")
        self.local.post("/api/connection/revoke",json=body).raise_for_status()
        self.assertEqual(redeem(pending,"pc").status_code,401)
        self.assertEqual(self.remote.get("/api/state",headers=auth).status_code,401)
        self.remote.get("/api/state",headers={"Authorization":"Bearer "+web}).raise_for_status()
        self.assertEqual(redeem(other,"pc").json()["member_id"],"m3")
        pc_data = next(d for d in db.read()["members"][1]["devices"] if d["id"]=="pc")
        self.assertNotIn("peer_key",pc_data)
        self.assertEqual(pc_data["signal"],"unknown")
        phone = issue("phone")
        self.local.post("/api/connection/revoke",json={**body,"device":"phone"}).raise_for_status()
        self.assertEqual(self.remote.post("/api/mobile/pair",json={"code":phone,"installation_id":"test-phone-install"}).status_code,401)

    def test_remote_and_seat_cannot_manage_host(self):
        token=self.local.post('/api/demo/seat',json={'member_id':'m2'}).json()['token']
        for client,headers in [(self.remote,{}),(self.local,{'Authorization':'Bearer '+token})]:
            for path in ('start','stop','pair-code','revoke','cancel-invite','join-invitation'):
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

    def test_new_room_preserves_existing_records_in_archive_and_revokes_old_sessions(self):
        db.mutate(lambda s: s.update(mode='demo', model='qwen2.5:7b', model_configured=True))
        draft = self.local.post('/api/proposals/generate').json()
        for number in range(1, 5):
            approved = self.local.post(f'/api/proposals/{draft["id"]}/approve', headers={'X-Member-Id': f'm{number}'})
            self.assertEqual(approved.status_code, 200, approved.text)
        db.save_private_need('m4', '旧寝室的私密记录')
        code = self.local.post('/api/connection/pair-code', json={'member_id': 'm4', 'device': 'pc'}).json()['code']
        token = self.remote.post('/api/access/redeem', json={'code': code, 'platform': 'pc'}).json()['token']
        body = {'member_count': 2, 'current_room_id': None}
        self.assertEqual(self.remote.post('/api/connection/new-room', json=body).status_code, 401)
        response = self.local.post('/api/connection/new-room', json=body)
        self.assertEqual(response.status_code, 200, response.text)
        archive = Path(response.json()['previous_archive'])
        self.assertEqual(archive.parent.name, 'room-archives')
        with sqlite3.connect(archive.as_uri() + '?mode=ro', uri=True) as snapshot:
            old = json.loads(snapshot.execute('SELECT value FROM app_state WHERE id=1').fetchone()[0])
            self.assertEqual(old['active_id'], draft['id'])
            self.assertEqual(len(old['members']), 4)
            self.assertEqual(snapshot.execute('SELECT member_id, text FROM private_needs').fetchone(), ('m4', '旧寝室的私密记录'))
        new = self.local.get('/api/state').json()
        self.assertEqual([m['id'] for m in new['members']], ['m1', 'm2'])
        self.assertIsNone(new['active_id'])
        self.assertFalse(new['demands'] or new['tasks'] or db.private_needs('m4'))
        self.assertEqual(new['model'], 'qwen2.5:7b')
        self.assertEqual(self.remote.get('/api/state', headers={'Authorization': 'Bearer ' + token}).status_code, 401)
        self.assertEqual(self.local.post('/api/connection/new-room', json=body).status_code, 409)

    def test_archive_failure_keeps_original_room(self):
        previous = db.read()
        with patch.object(db, 'archive_room', side_effect=PermissionError):
            response = self.local.post('/api/connection/new-room', json={'member_count': 2, 'current_room_id': None})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(db.read(), previous)

if __name__=='__main__':unittest.main()
