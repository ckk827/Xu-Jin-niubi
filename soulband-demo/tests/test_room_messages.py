"""Real SQLite transactions and paired member/device inboxes; no model fixture."""
import json
import os
from pathlib import Path
import sys
import unittest
import uuid
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import storage as db
import engine
import notification_policy


class MessageTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(__file__).parent / ".data" / ("messages-" + uuid.uuid4().hex)
        self.old_db = db.DB_PATH; db.DB_PATH = self.folder / "state.sqlite3"
        self.addCleanup(setattr, db, "DB_PATH", self.old_db)
        env = patch.dict(os.environ, {"SOULBAND_INITIAL_MODE": "demo", "SOULBAND_CACHE_CONFIG": str(self.folder / "cache.json")})
        env.start(); self.addCleanup(env.stop)
        self.host = TestClient(app.app, client=("127.0.0.1", 1))
        self.remote = TestClient(app.app, client=("192.0.2.8", 2))

    def account(self, member):
        code = self.host.post("/api/access/code", json={"member_id": member}).json()["code"]
        token = self.host.post("/api/access/redeem", json={"code": code}).json()["token"]
        return {"Authorization": "Bearer " + token}

    def send(self, anonymous=True, recipients=None, key=None):
        return self.host.post("/api/messages", json={"text": "我准备休息时能否先暂停唱歌", "recipients": recipients or ["m2", "m3", "m4"], "anonymous": anonymous, "request_key": key or uuid.uuid4().hex})

    def test_anonymous_broadcast_hidden_author_and_recipient_isolation(self):
        response = self.send(); self.assertEqual(response.status_code, 200, response.text)
        for who in ("m2", "m3", "m4"):
            state = self.remote.get("/api/state", headers=self.account(who)).json()
            message = state["reminders"][0]
            self.assertEqual(message["sender_label"], "匿名舍友")
            self.assertNotIn("小林", message["message"])
            self.assertNotIn("sender", message)
            self.assertEqual(message["devices"], ["pc", "phone"])
        self.assertEqual(self.host.get("/api/state").json()["reminders"], [])
        self.assertEqual(db.read()["traces"], [])

    def test_named_selection_and_no_covenant_required(self):
        self.assertIsNone(db.read()["active_id"])
        self.send(anonymous=False, recipients=["m3"])
        self.assertEqual(self.host.get("/api/state", headers={"X-Member-Id": "m2"}).json()["reminders"], [])
        message = self.host.get("/api/state", headers={"X-Member-Id": "m3"}).json()["reminders"][0]
        self.assertEqual(message["sender_label"], "小林")
        self.assertEqual(message["kind"], "peer_message")
        self.assertTrue(notification_policy.deliverable(db.read(), message))
        self.assertEqual(engine.model_payload(db.read())["reminder_history"], [])

    def test_idempotency_and_invalid_recipients_roll_back(self):
        key = uuid.uuid4().hex
        first = self.send(key=key).json(); again = self.send(key=key).json()
        self.assertEqual(first["id"], again["id"]); self.assertTrue(again["duplicate"])
        self.assertEqual(len(db.read()["reminders"]), 3)
        for recipients in (["m1"], ["m2", "m2"], ["m9"]):
            self.assertIn(self.send(recipients=recipients).status_code, (400, 404))
        self.assertEqual(len(db.read()["reminders"]), 3)
        self.assertEqual(self.send(anonymous=False, key=key).status_code, 409)

    def test_remote_member_cannot_impersonate_sender(self):
        headers = {**self.account("m2"), "X-Member-Id": "m1"}
        response = self.remote.post("/api/messages", headers=headers, json={"text":"一起商量访客安排", "recipients":["m3"], "anonymous":False, "request_key":uuid.uuid4().hex, "sender_id":"m1"})
        self.assertEqual(response.status_code, 200, response.text)
        item = self.host.get("/api/state", headers={"X-Member-Id":"m3"}).json()["reminders"][0]
        self.assertEqual(item["sender_label"], "阿泽")

    def test_authorization_receipts_and_phone_read_sync(self):
        code = self.host.post("/api/mobile/pair-code", headers={"X-Member-Id": "m2"}).json()["code"]
        token = self.host.post("/api/mobile/pair", json={"code": code, "installation_id": str(uuid.uuid4())}).json()["token"]
        phone = {"Authorization": "Bearer " + token}
        identity = self.send(recipients=["m2"]).json()["id"]
        item = self.remote.get("/api/mobile/inbox", headers=phone).json()["items"][0]
        self.assertEqual(item["kind"], "peer_message")
        self.assertEqual(self.remote.post(f"/api/reminders/{item['id']}/delivered", headers=phone, json={"device": "phone"}).status_code, 200)
        self.remote.post(f"/api/mobile/inbox/{item['id']}/read", headers=phone)
        receipts = self.host.get(f"/api/messages/{identity}/receipts").json()["recipients"][0]
        self.assertTrue(receipts["read"]); self.assertEqual(receipts["received_devices"], ["phone"])
        self.assertEqual(self.remote.get(f"/api/messages/{identity}/receipts", headers=phone).status_code, 404)
        self.assertTrue(self.remote.get("/api/state", headers=phone).json()["reminders"][0]["read"])
        self.assertEqual(self.remote.post("/api/messages", json={"text": "hi", "recipients": ["m2"], "request_key": "test-no-auth"}).status_code, 401)

    def test_text_only_blocks_can_be_arbitrary_and_require_new_approval(self):
        p = self.host.post("/api/proposals/generate").json()
        for who in ("m1", "m2", "m3", "m4"): self.host.post(f"/api/proposals/{p['id']}/approve", headers={"X-Member-Id": who})
        clauses = [p["clauses"][0], {"id": "visitors", "kind": "general", "title": "访客安排", "text": "带朋友来寝室前，先和大家商量。", "sources": [], "automation": "manual"}]
        revised = self.host.post(f"/api/proposals/{p['id']}/revise", json={"title": p["title"], "clauses": clauses, "conflicts": []}).json()
        self.assertEqual(revised["approvals"], [])
        self.assertEqual(revised["clauses"][1]["title"], "访客安排")
        self.assertEqual(db.read()["active_id"], p["id"])

    def test_non_quiet_demands_do_not_force_a_quiet_covenant(self):
        state = db.read()
        state["demands"] = [{"id": "visitor", "member_id": "m1", "text": "访客安排在14:00到18:00，提前征得大家同意"}, {"id": "borrow", "member_id": "m2", "text": "借用东西要征得物主同意"}]
        proposal = engine.demo_proposal(state)
        self.assertEqual(proposal.conflicts, [])
        self.assertTrue(all(c.kind == "general" for c in proposal.clauses))
        self.assertTrue(any("访客" in c.text for c in proposal.clauses))


if __name__ == "__main__": unittest.main()
