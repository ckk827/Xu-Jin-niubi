import sys
import unittest
import uuid
import tempfile
from pathlib import Path
from queue import SimpleQueue
import asyncio
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import storage as db
import frog_tools as ft


class RoomBasketballTest(unittest.TestCase):
    def test_only_frog_can_play(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
        with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2]), *sys.path]):
            from frog_room import FrogRoom, SIGNATURES

        qt = QApplication.instance() or QApplication([])
        pet = Mock()
        room = FrogRoom(pet)
        self.addCleanup(room.close)
        room.build_background = Mock()
        room.refresh_light = Mock()
        room.setAttribute(Qt.WA_DontShowOnScreen)
        room.show()
        button = room.dance_button
        center = button.rect().center()
        button.highlight_item(True)
        button.invite()
        self.assertIs(room.speaker, button)
        self.assertEqual(room.speaker.invitation, "陪我打球？")
        room.set_character("milk_egg")
        self.assertIsNone(room.speaker)
        self.assertFalse(button.delay.isActive())
        painter = Mock()
        for key in ("milk_egg", "milk_dog", "milk_capy", "milk_mouse", "soy_milk"):
            room.set_character("milk_frog")
            self.assertTrue(button.hitButton(center))
            self.assertFalse(button.isHidden())
            room.draw_ball(painter, 0, 0, 0, 1)
            pet.art.basketball.assert_called_once()
            button.click()
            self.assertEqual(room.phase, "approach")
            pet.reset_mock()
            room.set_character(key)
            self.assertIsNone(room.phase)
            room.react("idle")
            self.assertTrue(button.isHidden())
            button.highlight_item(True)
            button.invite()
            self.assertIsNone(room.speaker)
            button.highlight_item(False)
            self.assertFalse(button.hitButton(center))
            self.assertNotIn("篮球", room.accessibleName())
            button.click()
            room.start_game()
            room.react("dance")
            self.assertIsNone(room.phase)
            self.assertEqual(room.action, SIGNATURES[key])
            room.draw_ball(painter, 0, 0, 0, 1)
            pet.art.basketball.assert_not_called()
            pet.record_play.assert_not_called()


class FrogBusiness(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(tempfile.gettempdir()) / "frog-business" / uuid.uuid4().hex / "test.sqlite3"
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

    def api(self, method, path):
        response = self.host.request(method, path)
        response.raise_for_status()
        return response.json()

    def preview(self, message, history=None):
        before = db.read()
        plan = asyncio.run(ft.plan({}, history or [], message))
        room = (ft.proposal_room(self.api) if plan.tool == "covenant"
                else self.api("GET", self.path + plan.tool))
        reply, form = ft.resolve(plan, message, room)
        after = db.read()
        for key in ("demands", "proposals", "active_id"):
            self.assertEqual(before[key], after[key])
        return reply, form

    def test_chat_public_to_reapproval(self):
        private = "我怕室友知道是我抱怨的"
        history = [dict(user=private, tool="chat")]
        original = db.read()["demands"]
        reply, form = self.preview("帮我提个寝室诉求", history)
        self.assertIsNone(form)
        self.assertNotIn(private, reply)
        body = "晚上请戴耳机"
        reply, form = self.preview("公开提个建议：" + body, history)
        self.assertIn("全体室友可见", reply)
        self.assertIn(body, reply)
        self.assertNotIn(private, reply)
        self.assertEqual(form["text"], body)
        self.confirm(form)
        demands = db.read()["demands"]
        self.assertEqual(demands[:-1], original)
        self.assertEqual(demands[-1]["text"], body)
        self.assertEqual(demands[-1]["member_id"], "m1")
        self.assertNotIn(private, str(demands))

        _, form = self.preview("生成公约草案")
        self.assertEqual(form["tool"], "generate")
        proposal = ft.confirm_proposal(self.api, form)
        self.assertEqual(proposal["approvals"], [])
        _, stale = self.preview("确认当前待审公约草案")
        for version in (1, 2):
            previous = db.read()["active_id"]
            for i in range(1, 5):
                self.host.headers["X-Member-Id"] = f"m{i}"
                reply, form = self.preview("同意当前待审公约草案")
                self.assertIn(proposal["clauses"][0]["text"], reply)
                self.assertEqual(form["proposal_id"], proposal["id"])
                if version == 2:
                    self.assertIn("旧确认已作废", reply)
                    self.assertIn("各成员重新确认", reply)
                saved = ft.confirm_proposal(self.api, form)
                self.assertEqual(saved["approvals"], [f"m{k}" for k in range(1, i+1)])
                self.assertEqual(db.read()["active_id"], proposal["id"] if i == 4 else previous)
                self.assertIsNone(self.preview("确认当前待审公约草案")[1])
            self.assertEqual(saved["status"], "active")
            if version == 1:
                self.host.headers["X-Member-Id"] = "m1"
                proposal["clauses"][0]["text"] = "夜间请使用耳机，不外放。"
                revised = self.host.post(f"/api/proposals/{proposal['id']}/revise",
                                         json=dict(title="修订版", clauses=proposal["clauses"]))
                revised.raise_for_status()
                proposal = revised.json()
                self.assertEqual(proposal["approvals"], [])
                self.assertIn("0/4", self.query("covenant", "草案确认进度")[0])
                with self.assertRaises(ValueError):
                    ft.confirm_proposal(self.api, stale)
                self.assertEqual(db.read()["proposals"][-1]["approvals"], [])

    def desktop_fetch(self, method, suffix, body=None):
        response = self.host.request(method, "/api/frog-memory" + suffix, json=body)
        response.raise_for_status()
        return response.json()

    def test_desktop_public_confirmation(self):
        import frog_chat

        fetch = self.desktop_fetch
        queue = SimpleQueue()
        original = db.read()["demands"]
        message = "公开提个建议：晚上关门请轻一点"
        for cancel in (True, False):
            frog_chat.request(queue, {}, [dict(user="私聊内容", tool="chat")], message, fetch)
            result = queue.get_nowait()
            self.assertIn("全体室友可见", result[0])
            form = result[5]
            self.assertEqual(db.read()["demands"], original)
            if cancel:
                frog_chat.request(queue, {}, [], "取消", fetch, form)
                self.assertIn("已取消", queue.get_nowait()[0])
                self.assertEqual(db.read()["demands"], original)
            else:
                frog_chat.commit(queue, fetch, form)
                self.assertIn("已提交公开诉求", queue.get_nowait()[0])
                self.assertEqual(db.read()["demands"][-1]["text"], "晚上关门请轻一点")

    def test_desktop_proposal_confirmation(self):
        import frog_chat
        queue = SimpleQueue()

        def submit(message, tool):
            before = db.read()["proposals"]
            frog_chat.request(queue, {}, [], message, self.desktop_fetch)
            result = queue.get_nowait()
            form = result[5]
            self.assertEqual(form["tool"], tool)
            self.assertEqual(db.read()["proposals"], before)
            if tool == "approve":
                self.assertIn(before[-1]["clauses"][0]["text"], result[0])
                self.assertEqual(form["proposal_id"], before[-1]["id"])
            queue.put(result)
            chat = Mock(queue=queue, history=[], fetch=self.desktop_fetch)
            chat.pending.text.return_value = message
            chat.clear_form.side_effect = lambda: frog_chat.Chat.clear_form(chat)
            frog_chat.Chat.receive(chat)
            label = "确认生成公约草案" if tool == "generate" else "确认同意草案"
            chat.confirm.setText.assert_called_once_with(label)
            chat.confirm.show.assert_called_once()
            with patch.object(frog_chat, "Thread") as worker:
                frog_chat.Chat.submit_form(chat)
                worker.return_value.start.assert_called_once()
                job = worker.call_args.kwargs
                job["target"](*job["args"])
            self.assertIsNone(chat.form)
            reply, reaction = chat.queue.get_nowait()
            self.assertEqual(reaction, "nod", reply)
            return reply

        self.assertIn("草案 v1", submit("生成公约草案", "generate"))
        self.assertIn("1/4", submit("确认当前待审公约草案", "approve"))
        self.assertIn("草案 v2", submit("重新生成公约草案", "generate"))
        self.assertEqual(db.read()["proposals"][-1]["approvals"], [])
        for i in range(1, 5):
            self.host.headers["X-Member-Id"] = f"m{i}"
            reply = submit("同意当前待审公约草案", "approve")
            self.assertIn(f"{i}/4", reply)
            self.assertEqual("已生效" in reply, i == 4)
            state = db.read()
            self.assertEqual(state["proposals"][-1]["approvals"], [f"m{k}" for k in range(1, i+1)])
        self.assertEqual(state["active_id"], state["proposals"][-1]["id"])

    def test_proposal_conflicts(self):
        import frog_chat
        _, generate = self.preview("生成公约草案")
        self.confirm(self.preview("公开提个建议：请轻声关门")[1])
        self.confirm(generate, 409)
        self.assertFalse(db.read()["proposals"])
        self.confirm(self.preview("生成公约草案")[1])
        _, form = self.preview("同意当前待审公约草案")
        self.confirm(dict(form, proposal_id="wrong"), 409)
        self.confirm(dict(form, member_id="m2"), 422)
        self.host.headers["X-Member-Id"] = "m2"
        self.confirm(form, 409)
        self.host.headers["X-Member-Id"] = "m1"
        self.confirm(self.preview("重新生成公约草案")[1])
        self.confirm(form, 409)
        queue = SimpleQueue()
        frog_chat.commit(queue, self.desktop_fetch, form)
        self.assertIn("预览已失效", queue.get_nowait()[0])
        self.assertTrue(all(not p["approvals"] for p in db.read()["proposals"]))

    def test_approval_rechecks_public_demands_after_record_request(self):
        proposal = self.api("POST", "/api/proposals/generate")
        for i in range(1, 4):
            self.host.headers["X-Member-Id"] = f"m{i}"
            self.api("POST", f"/api/proposals/{proposal['id']}/approve")
        self.host.headers["X-Member-Id"] = "m4"
        _, form = self.preview("同意当前待审公约草案")
        record = app.engine.record_request

        async def changed(snapshot, reviewed):
            result = await record(snapshot, reviewed)
            db.mutate(lambda state: state["demands"][0].update(text="诉求已更新"))
            return result

        with patch("engine.record_request", side_effect=changed) as call:
            self.confirm(form, 409)
            call.assert_awaited_once()
        self.assertEqual(db.read()["proposals"][-1]["approvals"], ["m1", "m2", "m3"])

    def test_validation_detail_is_redacted(self):
        secret = "private-value-93827"
        for path, body in [
            (self.path+"confirm", dict(tool=secret, fields=dict(token=secret, password=secret))),
            ("/api/demands", dict(text=dict(pair_code=secret))),
            ("/api/settings/test", dict(mode="external", model="https://"+secret, api_key=secret)),
        ]:
            response = self.host.post(path, json=body)
            self.assertEqual(response.status_code, 422)
            self.assertIsInstance(response.json()["detail"], str)
            for value in (secret, "input", "password", "token", "pair_code"):
                self.assertNotIn(value, response.text)

    def test_public_request_boundaries(self):
        fake = ft.Plan(tool="demand", day="不限", mine=False, pending=False, person="", subject="")
        with patch("engine.ollama", return_value=fake):
            for text in ("不要提交诉求：我想安静", "私聊原话，别公开我的诉求", "我不同意公约草案"):
                self.assertIsNone(asyncio.run(ft.plan({}, [], text)))
                self.assertIsNone(self.query("demand", text)[1])
        _, form = self.preview("帮我提个寝室诉求：夜间轻声")
        self.assertEqual(form["text"], "夜间轻声")
        db.mutate(lambda s: s.update(demands=[]))
        self.assertIsNone(self.preview("生成公约草案")[1])
        self.assertIsNone(self.preview("确认当前待审公约草案")[1])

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

    def test_manual_bill_split(self):
        res = self.host.post("/api/bills", json={
            "title": "聚餐AA不等额",
            "split_mode": "manual",
            "custom_shares": [
                {"member_id": "m1", "amount": "52.50"},
                {"member_id": "m2", "amount": "30"},
                {"member_id": "m3", "amount": "0"},
            ],
        })
        self.assertEqual(res.status_code, 200, res.text)
        bill = res.json()
        self.assertEqual(bill["split_mode"], "manual")
        self.assertEqual(bill["total_cents"], 8250)
        self.assertEqual(bill["shares"], [
            {"member_id": "m1", "cents": 5250},
            {"member_id": "m2", "cents": 3000},
        ])
        for bad in (
            {"title": "全零", "split_mode": "manual", "custom_shares": [{"member_id": "m1", "amount": "0"}]},
            {"title": "重复", "split_mode": "manual", "custom_shares": [{"member_id": "m1", "amount": "10"}, {"member_id": "m1", "amount": "5"}]},
            {"title": "未知成员", "split_mode": "manual", "custom_shares": [{"member_id": "m99", "amount": "10"}]},
        ):
            self.assertEqual(self.host.post("/api/bills", json=bad).status_code, 400)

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
        proposal = self.api("POST", "/api/proposals/generate")
        room = peer.get(self.path+"covenant").json()
        r = peer.post(self.path+"confirm", json=dict(tool="approve", stamp=room["stamp"],
                                                    fields={"proposal_id": proposal["id"]}))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(db.read()["proposals"][-1]["approvals"], ["m2"])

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

    def test_spoken_amounts_and_amend(self):
        cases = [
            ("买垃圾袋花了二十四元", "24"),
            ("买垃圾袋三十五块五", "35.50"),
            ("买垃圾袋十二块八毛五", "12.85"),
            ("买垃圾袋一块五", "1.50"),
            ("买垃圾袋三块半", "3.50"),
            ("买垃圾袋五块零八分", "5.08"),
            ("买垃圾袋24块5", "24.50"),
            ("买垃圾袋24块5毛8分", "24.58"),
            ("买垃圾袋24块半", "24.50"),
            ("买垃圾袋24块零5分", "24.05"),
            ("买垃圾袋¥24.5", "24.50"),
            ("买垃圾袋￥18", "18"),
            ("买垃圾袋24r", "24"),
            ("买垃圾袋24RMB", "24"),
            ("买垃圾袋24米", "24"),
            ("买垃圾袋两百五块钱", "250"),
            ("买垃圾袋一千二百元", "1200"),
            ("买垃圾袋5毛", "0.50"),
            ("买垃圾袋九毛九", "0.99"),
            ("买垃圾袋半块钱", "0.50"),
        ]
        for msg, expected in cases:
            self.assertEqual(ft.extract_amounts(msg), [expected], msg)
            self.assertIsNotNone(ft.CUES.search(msg), msg)
            _, form = self.query("bill", msg, subject="垃圾袋")
            self.assertIsNotNone(form, msg)
            self.assertEqual(form["amount"], expected, msg)

        # Spoken amount directly followed by participant split
        reply, form = self.query("bill", "垃圾袋三十五块五我和阿泽平摊", subject="垃圾袋")
        self.assertIsNotNone(form, reply)
        self.assertEqual(form["amount"], "35.50")
        self.assertEqual(form["participants"], ["m1", "m2"])
        self.assertIn("小林  ¥17.75", reply)

        # Amending preview with spoken amounts
        reply, form = self.amend(form, "改成二十八块五")
        self.assertIsNotNone(form, reply)
        self.assertEqual(form["amount"], "28.50")
        reply, form = self.amend(form, "改成¥19.8")
        self.assertIsNotNone(form, reply)
        self.assertEqual(form["amount"], "19.80")

        # Safety boundaries: negatives, fuzzy ranges, multiple amounts, non-money words must be rejected
        for bad in (
            "垃圾袋-20元",
            "垃圾袋-25元",
            "垃圾袋负二十元",
            "垃圾袋负二十五元",
            "垃圾袋二十多块",
            "垃圾袋大概20块",
            "垃圾袋20~30元",
            "垃圾袋二三十块",
            "垃圾袋20元，纸巾15元",
            "垃圾袋24rooms",
        ):
            self.assertIsNone(self.query("bill", bad, subject="垃圾袋")[1], bad)

    def test_editable_memory_suggestion(self):
        from PySide6.QtWidgets import QApplication
        import frog_chat

        QApplication.instance() or QApplication([])
        saved = []

        def fake_fetch(method, suffix, body=None):
            saved.append((method, suffix, body))
            return {"ok": True}

        chat = Mock(spec=frog_chat.Chat)
        chat._mem_hint = ""
        chat._mem_seen = set()
        chat.fetch = fake_fetch
        chat.pet = Mock()
        chat.mem_label = Mock()
        chat.mem_save = Mock()
        chat.mem_bar = Mock()
        chat.status = Mock()
        from PySide6.QtWidgets import QLineEdit
        chat.mem_input = QLineEdit()

        frog_chat.Chat.show_suggested_memory(chat, "下周三考试")
        self.assertEqual(chat.mem_input.text(), "下周三考试")
        chat.mem_bar.show.assert_called_once()

        # Empty edited text must be rejected without calling POST
        chat.mem_input.setText("   ")
        frog_chat.Chat.save_suggested_memory(chat)
        self.assertEqual(saved, [])

        # Editing the suggestion before clicking save submits the user's revised wording
        chat.mem_input.setText("下周三上午9点高数期中考试")
        with patch.object(frog_chat, "Thread") as worker:
            frog_chat.Chat.save_suggested_memory(chat)
            worker.return_value.start.assert_called_once()
            worker.call_args.kwargs["target"]()
        self.assertEqual(saved, [("POST", "", {"kind": "personal", "text": "下周三上午9点高数期中考试"})])
        chat.mem_bar.hide.assert_called_once()
