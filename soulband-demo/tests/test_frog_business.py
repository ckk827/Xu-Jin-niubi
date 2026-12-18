import sys
import unittest
import uuid
from pathlib import Path
import asyncio
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import storage as db
import frog_tools as ft


class FrogBusiness(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(__file__).parent / ".data" / uuid.uuid4().hex / "test.sqlite3"
        db.mutate(lambda s:s.update(mode="demo"))
        self.host = TestClient(app.app, headers={"X-Frog-Room":"initial"})
        self.path = "/api/frog-memory/business/"

    def query(self, tool, msg, **kwargs):
        args = dict(day="不限", mine=False, pending=False, subject="", person="")
        args.update(kwargs)
        result = self.host.get(self.path+tool)
        self.assertEqual(result.status_code, 200, result.text)
        return ft.resolve(ft.Plan(tool=tool, **args), msg, result.json())

    def confirm(self, form, status=200):
        payload = form.copy()
        body = dict(tool=payload.pop("tool"), stamp=payload.pop("stamp"), fields=payload)
        r = self.host.post(self.path+"confirm", json=body)
        self.assertEqual(r.status_code, status, r.text)

    def test_records(self):
        self.assertIn("小林", self.query("tasks","今天轮到谁扫地？")[0])
        self.assertNotIn("小林", self.query("tasks","明天呢")[0])
        self.assertNotIn("一诺", self.query("tasks","我还有什么没做",mine=True)[0])
        proposal = self.host.post("/api/proposals/generate").json()
        self.assertIn("还没有生效", self.query("covenant","几点不能外放")[0])
        for i in range(1,5):
            self.host.post("/api/proposals/"+proposal["id"]+"/approve", headers={"X-Member-Id":f"m{i}"}).raise_for_status()
        self.assertIn("23:30", self.query("covenant","几点不能外放")[0])

    def test_drafts(self):
        _, form = self.query("bill","我刚买了20块钱的垃圾袋",subject="垃圾袋")
        self.assertFalse(db.read()["bills"])
        self.confirm(form)
        self.confirm(form,409)
        self.assertIn("¥5.00", self.query("bills","我欠多少钱")[0])
        self.assertIsNone(self.query("bill","买了垃圾袋",subject="垃圾袋")[1])
        _, form = self.query("demand","帮我提交诉求：请戴耳机")
        self.confirm(form)
        self.assertEqual(db.read()["demands"][-1]["text"],"请戴耳机")
        _, form = self.query("swap","帮我和一诺换班")
        self.confirm(form)
        self.assertEqual(db.read()["swaps"][-1]["status"],"pending")
        self.assertEqual(db.read()["tasks"][0]["owner"],"m1")

    def test_stale(self):
        _, form = self.query("complete","扫地完成")
        db.mutate(lambda s:s["tasks"][0].update(title="打扫厨房"))
        self.confirm(form,409)
        self.assertFalse(db.read()["tasks"][0]["done"])
        _, form = self.query("complete","打扫厨房完成")
        self.confirm(form)
        self.assertTrue(db.read()["tasks"][0]["done"])
        self.assertEqual(self.host.get(self.path+"tasks",headers={"X-Frog-Room":"wrong"}).status_code,409)

    def test_peer(self):
        peer = TestClient(app.app,client=("192.0.2.5", 1))
        self.assertEqual(peer.get(self.path+"tasks").status_code,401)
        code = self.host.post("/api/access/code",json={"member_id":"m2"}).json()["code"]
        token = self.host.post("/api/access/redeem",json={"code":code}).json()["token"]
        peer.headers.update({"Authorization":"Bearer "+token,"X-Member-Id":"m1","X-Frog-Room":"initial"})
        data = peer.get(self.path+"complete").json()
        self.assertEqual(data["owner"],"m2")
        r = peer.post(self.path+"confirm",json=dict(tool="complete",stamp=data["stamp"],fields={"task_id":"t1"}))
        self.assertEqual(r.status_code,403)

    def test_follow_up_and_ambiguity(self):
        history = [dict(user="今天谁扫地", tool="tasks", subject="扫地")]
        plan = ft.Plan(tool="chat", day="不限", mine=False, pending=False, person="", subject="")
        with patch("engine.ollama", return_value=plan):
            actual = asyncio.run(ft.plan({},history,"那明天呢？"))
        self.assertEqual(actual.tool, "tasks")
        self.assertEqual(actual.subject, "扫地")
        room = self.host.get(self.path+"tasks").json()
        self.assertNotIn("一诺", ft.resolve(actual,"那明天呢？",room)[0])
        db.mutate(lambda s:s["tasks"].append(dict(s["tasks"][0],id="another")))
        self.assertIsNone(self.query("complete","扫地完成")[1])
        self.assertIsNone(self.query("swap","帮我和一诺换班")[1])
