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

    def test_cloud_room_shared_state_sync_and_personal_save_isolation(self):
        import cloud_rooms
        import cloud_sync

        # Register Alice (owner) and Bob (roommate)
        a = self.client.post("/api/mobile/register", json={
            "username": "alice_sync", "password": "secret123", "nickname": "奶龙壹号", "installation_id": "pc-alice-00001"
        }).json()
        b = self.client.post("/api/mobile/register", json={
            "username": "bob_sync", "password": "secret123", "nickname": "阿波", "installation_id": "pc-bob-0000002"
        }).json()
        ha = {"Authorization": "Bearer " + a["token"]}
        hb = {"Authorization": "Bearer " + b["token"]}

        with TestClient(app.app, client=("192.0.2.30", 1234)) as remote:
            # 1. Alice creates room "奶屋" with initial shared task, proposal, and alarm
            init_shared = {
                "room_name": "奶屋",
                "tasks": [{"id": "t_clean", "title": "倒垃圾", "owner": a["member_id"], "due": "今天", "done": False}],
                "proposals": [{
                    "id": "p_quiet", "version": 1, "status": "待确认",
                    "approvals": [a["member_id"]],
                    "clauses": [{"id": "c1", "kind": "quiet", "title": "安静时间", "rule": "23:30-07:00"}],
                }],
                "covenant_alarms": [{"id": "al1", "enabled": True, "time": "23:30", "repeat": "daily", "message": "准备睡觉"}],
            }
            created = remote.post("/api/rooms/create", json={
                "room_name": "奶屋",
                "initial_shared": init_shared,
                "profile": {"name": "奶龙壹号", "avatar": "milk_frog", "title": "最强VS最强"},
            }, headers=ha)
            self.assertEqual(created.status_code, 200, created.text)
            room = created.json()
            code = room["room_code"]
            rev1 = room["rev"]

            # 2. Bob joins with room_code & his profile -> immediately receives Alice's tasks, proposal, alarm, and real members
            joined = remote.post("/api/rooms/join", json={
                "room_code": code,
                "profile": {"name": "伙伴阿波", "avatar": "milk_dog", "title": "温暖的家"},
            }, headers=hb)
            self.assertEqual(joined.status_code, 200, joined.text)
            bob_view = joined.json()
            self.assertEqual(bob_view["room_name"], "奶屋")
            self.assertEqual([m["name"] for m in bob_view["members"]], ["奶龙壹号", "伙伴阿波"])
            self.assertEqual([t["title"] for t in bob_view["shared"]["tasks"]], ["倒垃圾"])
            self.assertEqual(len(bob_view["shared"]["covenant_alarms"]), 1)
            self.assertGreater(bob_view["rev"], rev1)

            # 3. Bob adds a task and approves the covenant proposal -> approvals merge & auto-activate!
            bob_tasks = list(bob_view["shared"]["tasks"]) + [
                {"id": "t_paper", "title": "买抽纸", "owner": b["member_id"], "due": "明天", "done": False}
            ]
            u_task = remote.put("/api/rooms/state", json={
                "scope": "tasks", "base_rev": bob_view["rev"],
                "shared": {**bob_view["shared"], "tasks": bob_tasks},
            }, headers=hb)
            self.assertEqual(u_task.status_code, 200, u_task.text)

            bob_props = [{**bob_view["shared"]["proposals"][0], "approvals": [b["member_id"]]}]
            u_cov = remote.put("/api/rooms/state", json={
                "scope": "covenant", "base_rev": u_task.json()["rev"],
                "shared": {**u_task.json()["shared"], "proposals": bob_props},
            }, headers=hb)
            self.assertEqual(u_cov.status_code, 200, u_cov.text)
            prop_after = u_cov.json()["shared"]["proposals"][0]
            self.assertEqual(set(prop_after["approvals"]), {a["member_id"], b["member_id"]})
            self.assertEqual(prop_after["status"], "已生效")

            # 4. Alice polls with since_rev=rev1 -> gets changed=True with Bob's new task & activated covenant
            alice_poll = remote.get(f"/api/rooms/state?since_rev={rev1}", headers=ha).json()
            self.assertTrue(alice_poll["changed"])
            self.assertEqual({t["title"] for t in alice_poll["shared"]["tasks"]}, {"倒垃圾", "买抽纸"})
            self.assertEqual(alice_poll["shared"]["active_id"], "p_quiet")
            # Polling again with latest rev returns changed=False (lightweight)
            alice_same = remote.get(f"/api/rooms/state?since_rev={alice_poll['rev']}", headers=ha).json()
            self.assertFalse(alice_same["changed"])

            # 5. Personal cloud archives remain strictly isolated per account and never clobber shared dorm
            remote.post("/api/mobile/sync", json={
                "mode": "push",
                "profile": {"name": "奶龙壹号", "avatar": "milk_frog", "title": "最强VS最强"},
                "growth": {"characters": [{"key": "milk_frog", "xp": 120, "active": True}], "active_character": "milk_frog"},
            }, headers=ha)
            remote.post("/api/mobile/sync", json={
                "mode": "push",
                "profile": {"name": "伙伴阿波", "avatar": "milk_dog", "title": "温暖的家"},
                "growth": {"characters": [{"key": "milk_frog", "xp": 25, "active": True}], "active_character": "milk_frog"},
            }, headers=hb)
            bob_pull = remote.post("/api/mobile/sync", json={"mode": "pull"}, headers=hb).json()
            alice_pull = remote.post("/api/mobile/sync", json={"mode": "pull"}, headers=ha).json()
            self.assertEqual(bob_pull["snapshot"]["growth"]["characters"][0]["xp"], 25)
            self.assertEqual(alice_pull["snapshot"]["growth"]["characters"][0]["xp"], 120)
            # Both still see the exact same shared dorm tasks
            self.assertEqual({t["title"] for t in bob_pull["snapshot"]["tasks"]}, {"倒垃圾", "买抽纸"})

            # 6. Apply snapshot to Bob's local PC database -> Bob becomes his own real member_id (not m1 owner!)
            old_db = db.DB_PATH
            old_ed = os.environ.get("SOULBAND_EDITION")
            with tempfile.TemporaryDirectory() as bob_dir:
                db.DB_PATH = Path(bob_dir) / "bob_local.sqlite3"
                os.environ["SOULBAND_EDITION"] = "user"
                cloud_sync._invalidate_identity_cache()
                try:
                    cloud_sync._save_cloud_link("https://8.148.77.1:8766", "bob_sync", b["member_id"], "伙伴阿波", b["token"])
                    cloud_rooms.apply_cloud_room_snapshot(u_cov.json())
                    with TestClient(app.app) as bob_local:
                        st = bob_local.get("/api/state").json()
                        self.assertEqual(st["room_name"], "奶屋")
                        self.assertEqual(st["identity"]["member_id"], b["member_id"])
                        self.assertEqual([m["name"] for m in st["members"]], ["奶龙壹号", "伙伴阿波"])
                        self.assertEqual({t["title"] for t in st["tasks"]}, {"倒垃圾", "买抽纸"})
                        self.assertIn("not_alone", st["identity"].get("achievements", []))
                finally:
                    db.DB_PATH = old_db
                    if old_ed is None:
                        os.environ.pop("SOULBAND_EDITION", None)
                    else:
                        os.environ["SOULBAND_EDITION"] = old_ed
                    cloud_sync._invalidate_identity_cache()


if __name__ == "__main__":
    unittest.main()
