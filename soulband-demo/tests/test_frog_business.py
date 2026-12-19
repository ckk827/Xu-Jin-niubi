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


    def amend(self, form, text):
        def fetch(method, path):
            return self.host.get("/api/frog-memory"+path).json()
        return ft.amend(form, text, fetch)

    def test_split_amend_settle(self):
        _, form = self.query("bill", "记垃圾袋20元，我和阿泽平摊", subject="垃圾袋")
        self.assertEqual(form["participants"], ["m1", "m2"])
        reply, form = self.amend(form, "改成 21.01 元")
        self.assertIn("小林  ¥10.51", reply)
        self.assertFalse(db.read()["bills"])
        self.confirm(form)
        self.assertEqual([s["cents"] for s in db.read()["bills"][0]["shares"]], [1051,1050])
        self.assertIsNone(self.amend(form, "改成全员平摊")[1])
        _, settle = self.query("settle", "垃圾袋这笔账帮我标记已结清")
        self.confirm(settle)
        self.confirm(settle, 409)
        self.assertEqual(db.read()["bills"][0]["settled"], ["m1"])
        self.assertIn("已结清", self.query("bills","查账")[0])
        self.assertIsNone(self.query("settle","结清垃圾袋")[1])
        self.host.post("/api/bills/"+settle["bill_id"]+"/settle",headers={"X-Member-Id":"m2"}).raise_for_status()
        self.assertIn("settled_at", db.read()["bills"][0])

    def test_split_ambiguous(self):
        for suffix in ("我和陌生人平摊","我和我平摊","不算阿泽","一诺除外","每人20元","两人平摊"):
            self.assertIsNone(self.query("bill","垃圾袋20元，"+suffix,subject="垃圾袋")[1], suffix)

    def test_assignment(self):
        self.assertEqual(ft.task_date("下周三","2026-12-31","不限"), "2027-01-06")
        self.assertIsNone(ft.task_date("2026-02-30","2026-12-31","不限"))
        _, form = self.query("assign","安排阿泽明天拖地",subject="拖地")
        self.assertEqual(form["owner"], "m2")
        _, form = self.amend(form, "改到下周三")
        _, form = self.amend(form, "负责人改成我")
        self.confirm(form)
        self.confirm(form,409)
        self.assertIn("小林", self.query("tasks", "下周三谁拖地")[0])
        self.assertIsNone(self.query("assign","安排我下周三拖地",subject="拖地")[1])
        for text in ("安排阿泽每周三拖地","安排阿泽明天和后天拖地","安排我明天晚上8点拖地","安排小明明天拖地"):
            self.assertIsNone(self.query("assign",text,subject="拖地")[1],text)

    def test_review_and_public_revision(self):
        _, form = self.query("demand","提交诉求：请戴耳机")
        _, form = self.amend(form,"改成晚上请戴耳机")
        self.confirm(form)
        self.assertEqual(db.read()["demands"][-1]["text"],"晚上请戴耳机")
        proposal = self.host.post("/api/proposals/generate").json()
        self.host.post("/api/proposals/"+proposal["id"]+"/approve").raise_for_status()
        reply, form = self.query("covenant","公约还有谁没确认？")
        self.assertIn("1/4",reply)
        self.assertIn("阿泽",reply)
        self.assertNotIn("小林",reply)
        self.assertIsNone(form)

    def test_duplicate_bills_and_negation(self):
        for _ in range(2):
            _, form = self.query("bill", "记垃圾袋 20 元", subject="垃圾袋")
            self.confirm(form)
        self.assertIsNone(self.query("settle", "垃圾袋这笔我已结清")[1])
        self.assertIn("阿泽  ¥5.00", self.query("bills","垃圾袋账单明细")[0])
        for tool, text in [("assign","不要安排我明天拖地"),("settle","我还没结清垃圾袋"),
                           ("bill","我不想记账，垃圾袋20元"),("complete","任务没有完成")]:
            fake = ft.Plan(tool=tool, day="不限", mine=True, pending=False, person="", subject="")
            with patch("engine.ollama", return_value=fake):
                self.assertIsNone(asyncio.run(ft.plan({}, [], text)))

    def test_weekday_follow_up(self):
        history = [dict(user="下周三谁值日", tool="tasks", subject="")]
        fake = ft.Plan(tool="chat", day="今天", mine=False, pending=False, person="", subject="")
        with patch("engine.ollama", return_value=fake):
            result = asyncio.run(ft.plan({},history,"那我呢？"))
        room = self.host.get(self.path+"tasks").json()
        self.assertNotIn("小林", ft.resolve(result, "那我呢？", room)[0])
