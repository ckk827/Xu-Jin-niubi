"""Tests for covenant alarm broadcasts and cloud multi-room codes."""
from __future__ import annotations

from datetime import datetime
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["SOULBAND_DISABLE_RELAY_WORKER"] = "1"
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
import app  # noqa: E402
import covenant_alarms  # noqa: E402
import notification_policy  # noqa: E402
import storage as db  # noqa: E402


class RoomsAndAlarmsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_db = db.DB_PATH
        db.DB_PATH = Path(self._tmp.name) / "state.sqlite3"
        self.client = TestClient(app.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        db.DB_PATH = self._old_db
        self._tmp.cleanup()

    def test_covenant_alarm_crud_and_broadcast(self):
        # Create a one-time alarm and a weekday alarm
        r1 = self.client.post("/api/covenant-alarms", json={
            "enabled": True, "time": "23:00", "repeat": "once", "date": "2026-12-28",
            "message": "十一点戴耳机"
        })
        self.assertEqual(r1.status_code, 200, r1.text)
        alarm = r1.json()
        self.assertEqual(alarm["repeat"], "once")

        # Monday 2026-12-28 23:00 triggers broadcast to all dorm members & auto-disables once alarm
        fired = covenant_alarms.tick(datetime(2026, 12, 28, 23, 0, tzinfo=db.LOCAL_TZ))
        self.assertEqual(fired, 1)
        state = db.read()
        broadcasts = [r for r in state["reminders"] if r.get("kind") == "covenant_alarm"]
        self.assertEqual(len(broadcasts), len(state["members"]))
        self.assertTrue(all(notification_policy.deliverable(state, r) for r in broadcasts))
        # Once alarm auto-disabled so it won't fire again
        updated = next(a for a in state["covenant_alarms"] if a["id"] == alarm["id"])
        self.assertFalse(updated["enabled"])
        self.assertEqual(covenant_alarms.tick(datetime(2026, 12, 28, 23, 0, tzinfo=db.LOCAL_TZ)), 0)

        # Toggle & delete
        t = self.client.patch(f"/api/covenant-alarms/{alarm['id']}/toggle", json={"enabled": True})
        self.assertEqual(t.status_code, 200)
        self.assertTrue(t.json()["enabled"])
        d = self.client.delete(f"/api/covenant-alarms/{alarm['id']}")
        self.assertEqual(d.status_code, 200)

    def test_cloud_room_code_owner_only_and_join_order(self):
        u1 = self.client.post("/api/mobile/register", json={
            "username": "alice", "password": "secret123", "nickname": "阿丽", "installation_id": "phone-a-001"
        }).json()
        u2 = self.client.post("/api/mobile/register", json={
            "username": "bob", "password": "secret123", "nickname": "阿波", "installation_id": "phone-b-002"
        }).json()
        h1 = {"Authorization": "Bearer " + u1["token"]}
        h2 = {"Authorization": "Bearer " + u2["token"]}

        with TestClient(app.app, client=("192.0.2.20", 1234)) as remote:
            # Alice creates room -> gets unique 6-char room_code
            created = remote.post("/api/rooms/create", json={"room_name": "302开心屋"}, headers=h1)
            self.assertEqual(created.status_code, 200, created.text)
            room = created.json()
            self.assertTrue(room["in_room"])
            self.assertTrue(room["is_owner"])
            code = room["room_code"]
            self.assertTrue(code and len(code) == 6)

            # Bob joins using ONLY room_code -> room_code is hidden (None) for non-owner!
            joined = remote.post("/api/rooms/join", json={"room_code": code.lower()}, headers=h2)
            self.assertEqual(joined.status_code, 200, joined.text)
            bob_view = joined.json()
            self.assertTrue(bob_view["in_room"])
            self.assertFalse(bob_view["is_owner"])
            self.assertIsNone(bob_view["room_code"])
            # Members ordered by join order: Alice first, Bob second
            self.assertEqual([m["username"] for m in bob_view["members"]], ["alice", "bob"])

            # Non-owner cannot reset room code
            self.assertEqual(remote.post("/api/rooms/reset-code", headers=h2).status_code, 403)

            # Alice creates a new room -> automatically leaves old room; Bob becomes owner of old room
            r2 = remote.post("/api/rooms/create", json={"room_name": "新寝室"}, headers=h1).json()
            self.assertNotEqual(r2["room_id"], room["room_id"])
            bob_now = remote.get("/api/rooms/mine", headers=h2).json()
            self.assertTrue(bob_now["is_owner"])
            self.assertEqual(bob_now["room_code"], code)

    def test_unique_pc_installation_id_and_multi_pc_no_kick(self):
        import cloud_sync
        id1 = cloud_sync._installation_id()
        id2 = cloud_sync._installation_id()
        self.assertEqual(id1, id2)
        self.assertTrue(id1.startswith("pc-"))
        self.assertNotEqual(id1, "pc-desktop-soulband-01")

        # Even if two legacy clients share "pc-desktop-soulband-01", logging in as user2 must not kick user1
        r1 = self.client.post("/api/mobile/register", json={
            "username": "pcuser1", "password": "secret123", "nickname": "房主", "installation_id": "pc-desktop-soulband-01"
        })
        self.assertEqual(r1.status_code, 200, r1.text)
        r2 = self.client.post("/api/mobile/register", json={
            "username": "pcuser2", "password": "secret123", "nickname": "室友", "installation_id": "pc-desktop-soulband-01"
        })
        self.assertEqual(r2.status_code, 200, r2.text)
        # Also verify >3 accounts can register without hitting 3-seat cap
        for i in range(3, 6):
            rx = self.client.post("/api/mobile/register", json={
                "username": f"pcuser{i}", "password": "secret123", "nickname": f"室友{i}", "installation_id": f"pc-uniq-{i:010d}"
            })
            self.assertEqual(rx.status_code, 200, rx.text)
        with TestClient(app.app, client=("192.0.2.21", 1234)) as remote:
            me1 = remote.get("/api/rooms/mine", headers={"Authorization": "Bearer " + r1.json()["token"]})
            me2 = remote.get("/api/rooms/mine", headers={"Authorization": "Bearer " + r2.json()["token"]})
            self.assertEqual(me1.status_code, 200, me1.text)
            self.assertEqual(me2.status_code, 200, me2.text)


if __name__ == "__main__":
    unittest.main()
