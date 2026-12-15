import os
import sys
from pathlib import Path
import time
import unittest
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import storage as db


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = Path(__file__).parent / ".data" / uuid.uuid4().hex
        old = db.DB_PATH
        self.addCleanup(setattr, db, "DB_PATH", old)
        db.DB_PATH = folder / "memory.sqlite3"
        db.read()
        self.path = "/api/frog-memory"
        self.host = TestClient(app.app)
        self.peer = TestClient(app.app, client=("192.0.2.5", 1))
        code = self.host.post("/api/access/code", json={"member_id": "m2"}).json()["code"]
        token = self.host.post("/api/access/redeem", json={"code": code}).json()["token"]
        self.auth = {"Authorization": "Bearer "+token, "X-Member-Id": "m1"}

    def test_permissions(self):
        p = self.path
        personal = dict(kind="personal", text="我的花叫豆花")
        key = self.host.post(p, json=personal).json()["items"][0]["id"]
        self.assertEqual(self.peer.get(p).status_code, 401)
        self.assertEqual(self.peer.get(p,headers=self.auth).json()["items"], [])
        self.assertNotIn("豆花", self.host.get("/api/state").text)
        self.assertNotIn("豆花", str(db.read()))
        shared = self.host.post(p,json=dict(kind="room",text="周末聚餐")).json()["items"][0]
        self.assertEqual(self.peer.get(p, headers=self.auth).json()["items"],[shared])
        for k in (key,shared["id"]):
            url = p+"/"+k
            self.assertEqual(self.peer.delete(url,headers=self.auth).status_code,404)
            self.assertEqual(self.peer.put(url,json=personal,headers=self.auth).status_code,404)
        self.assertEqual(self.host.put(p+"/"+key,json=dict(kind="personal",text="改名")).json()["items"][0]["text"],"改名")
        self.assertEqual(self.host.delete(p+"/"+key).json()["items"],[shared])

    def test_new_room(self):
        import connection_api
        body = dict(kind="room",text="旧寝室资料")
        self.host.post(self.path,json=body).raise_for_status()
        connection_api.replace_room(connection_api.NewRoomInput(member_count=2,current_room_id=None))
        self.assertEqual(self.host.get(self.path).json()["items"],[])
        stale = self.host.post(self.path,headers={"X-Frog-Room":"initial"},json=body)
        self.assertEqual(stale.status_code,409)

    def test_expiry(self):
        now = int(time.time())
        body = dict(kind="short",text="答辩",recipients=["m2"],expires=now+120)
        self.assertEqual(self.host.post(self.path,json=body).status_code,200)
        self.assertEqual(len(self.peer.get(self.path,headers=self.auth).json()["items"]),1)
        self.assertEqual(self.host.get(self.path,headers={"X-Member-Id":"m3"}).json()["items"],[])
        with patch("frog_memory.time.time",return_value=now+120):
            self.assertEqual(self.host.get(self.path).json()["items"],[])
            self.assertEqual(self.host.post(self.path,json=body).status_code,400)
