"""Exercise personal rewards and titles with isolated SQLite databases."""
from pathlib import Path
from contextlib import contextmanager, closing
from uuid import uuid4
from datetime import datetime, timedelta, timezone
import base64
import hashlib
import os
import sqlite3
from tempfile import gettempdir
import unittest
from unittest.mock import patch

import frog_growth as growth

TRIAL = (growth.Task("a", "A", "daily", "example", 2, 5),
         growth.Task("b", "B", "weekly", "example", 3, 10))
MONDAY = datetime(2026, 12, 21)


@contextmanager
def isolated_account():
    import storage as db
    from tempfile import TemporaryDirectory
    uri = f"file:{uuid4().hex}?mode=memory&cache=shared"
    with TemporaryDirectory() as tmp:
        fake_db = Path(tmp) / "isolated.sqlite3"
        fake_db.touch()
        with closing(sqlite3.connect(uri, uri=True)), patch.object(db, "DB_PATH", fake_db), patch.object(db, "sqlite3") as driver:
            driver.connect.side_effect = lambda path, **kw: sqlite3.connect(uri, uri=True, **kw)
            yield


class DevCheatTest(unittest.TestCase):
    def setUp(self):
        from fastapi import FastAPI, Request
        from fastapi.testclient import TestClient
        import storage as db
        self.enterContext(isolated_account())
        self.enterContext(patch.dict(os.environ, SOULBAND_EDITION="developer"))
        db.mutate(lambda state: state.update(profile_ready=True, starter_steps=["agreement"]))
        app = FastAPI()
        app.include_router(growth.router)

        @app.middleware("http")
        async def identity(request: Request, call_next):
            request.state.local_demo = "remote" not in request.headers
            request.state.member_id = request.headers.get("member", "m1")
            return await call_next(request)

        self.client = TestClient(app)

    def cheat(self, action, key=None, *, status=200, headers=None, **kwargs):
        response = self.client.post("/api/growth/dev/cheat", headers=headers or {},
                                    json=dict(action=action, key=key, **kwargs))
        self.assertEqual(response.status_code, status, response.text)
        data = response.json()
        if status == 200:
            self.assertTrue(data["ok"])
            self.roster = {c["key"]: c for c in data["growth"]["characters"] if c["unlocked"]}
            self.titles = {a["key"] for a in data["achievement_items"] if a["unlocked"]}
        return data

    def test_edition_and_owner(self):
        os.environ.pop("SOULBAND_EDITION")
        self.assertEqual(self.cheat("reset_all", status=403)["detail"], "仅限开发者版使用")
        os.environ["SOULBAND_EDITION"] = "user"
        self.cheat("reset_all", status=403)
        os.environ["SOULBAND_EDITION"] = "developer"
        for headers in ({"remote": "1"}, {"member": "m2"}):
            self.assertEqual(self.cheat("reset_all", headers=headers, status=403)["detail"], "仅限本机账户")

    def test_validation(self):
        import storage as db
        for amount in (0, 501):
            self.cheat("add_xp", "milk_dog", amount=amount, status=400)
        self.cheat("max", "unknown", status=400)
        self.cheat("unlock", status=400)
        db.mutate(lambda state: (state.pop("starter_steps", None), state.update(profile_ready=False)))
        self.cheat("unlock", "milk_dog")
        self.assertIn("milk_dog", self.roster)
        self.assertTrue(db.read().get("profile_ready"))
        self.assertEqual(db.read().get("starter_steps"), [])

    def test_individual_xp(self):
        self.cheat("unlock", "milk_dog")
        self.assertEqual(set(self.roster), {"milk_frog", "milk_dog"})
        self.cheat("add_xp", "milk_dog")
        self.cheat("add_xp", "milk_dog", amount=13)
        self.assertEqual(self.roster["milk_dog"]["xp"], 33)
        for key in ("milk_dog", "milk_frog"):
            self.cheat("max", key)
            self.assertEqual((self.roster[key]["level"], self.roster[key]["xp"]), (4, 90))
        self.cheat("add_xp", "milk_frog")
        self.cheat("max", "milk_frog")
        self.assertEqual(self.roster["milk_frog"]["xp"], 110)
        self.cheat("lock", "milk_frog")
        self.assertEqual(self.roster["milk_frog"]["xp"], 30)

    def test_presets(self):
        result = self.cheat("unlock_all_visible_max")["growth"]
        self.assertIn("master_of_milk", self.titles)
        self.assertFalse(result["multi_pet_unlocked"])
        self.assertTrue(result["boss_challenge"]["available"])
        self.assertNotIn("soy_milk", self.roster)
        self.cheat("add_xp", "soy_milk", amount=5)
        self.cheat("unlock_all_visible_max")
        self.assertEqual(self.roster["soy_milk"]["xp"], 5)
        self.cheat("lock", "soy_milk")
        full = self.cheat("unlock_all_max")["growth"]
        self.assertTrue(full["multi_pet_unlocked"])
        self.assertEqual(self.roster["soy_milk"]["level"], 4)
        self.assertIn("strongest_vs_strongest", self.titles)

    def test_lock_and_reset(self):
        import storage as db
        self.cheat("unlock_all_max")
        for path, key in (("character/select", "milk_dog"), ("title", "master_of_milk")):
            response = self.client.post("/api/growth/" + path, json={"key": key})
            self.assertEqual(response.status_code, 200, response.text)
        data = self.cheat("lock", "milk_dog")
        self.assertNotIn("milk_dog", self.roster)
        self.assertEqual(data["growth"]["active_character"], "milk_frog")
        with db.read_snapshot() as (_, conn):
            self.assertIsNone(growth.equipped_key(conn))
            self.assertFalse(conn.execute("SELECT 1 FROM frog_desktop WHERE key='milk_dog'").fetchone())
        result = self.cheat("reset_all")["growth"]
        self.assertEqual(set(self.roster), {"milk_frog"})
        self.assertEqual((result["level"], result["xp"]), (1, 0))
        self.assertEqual(db.read()["starter_steps"], [])

    def test_restart_first_run(self):
        import storage as db
        db.mutate(lambda s: s.update(mode="ollama", model="qwen3:8b", model_configured=True))
        self.cheat("unlock_all_max")
        import local_login
        db.mutate(lambda state: state["clock"].update(mode="real"))
        clock = db.read()["clock"]
        with db.connection() as conn:
            local_login.store(conn, (b"salt", b"verifier"), "alice")
        result = self.cheat("restart_first_run")["growth"]
        self.assertEqual(set(self.roster), {"milk_frog"})
        self.assertEqual((result["level"], result["xp"]), (1, 0))
        saved = db.read()
        self.assertEqual(saved["clock"], clock)
        with db.connection() as conn:
            self.assertIsNone(local_login.credential(conn))
        self.assertIs(saved["profile_ready"], False)
        self.assertIs(saved["room_setup_pending"], True)
        self.assertIs(saved["guided_start"], True)
        self.assertEqual(saved["starter_steps"], [])
        self.assertEqual((saved["mode"], saved["model"]), ("ollama", "qwen3:8b"))


class GrowthTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)

    def test_interactions_private_daily_no_room_revision(self):
        from fastapi import FastAPI, Request
        from fastapi.testclient import TestClient
        import storage as db
        app = FastAPI()
        app.include_router(growth.router)

        @app.middleware("http")
        async def fixture_identity(request: Request, call_next):
            request.state.local_demo = "remote" not in request.headers
            request.state.member_id = request.headers.get("member","m1")
            return await call_next(request)

        with isolated_account():
            db.mutate(lambda state:state.update(room_id="r",room_setup_pending=False,starter_steps=[]))
            initial=db.read()
            client=TestClient(app)
            def post(kind, headers=None, event=None, room="r"):
                return client.post("/api/growth/event", headers=headers or {},
                    json={"event_id":event or uuid4().hex,"kind":kind,"room":room})
            self.assertEqual(post("play",{"remote":"1"}).status_code,403)
            self.assertEqual(post("play",{"member":"m2"}).status_code,403)
            self.assertEqual(post("chat",room="old").status_code,409)
            self.assertEqual(post("duty").status_code,422)
            event=uuid4().hex
            self.assertTrue(post("play",event=event).json()["changed"])
            self.assertFalse(post("play",event=event).json()["changed"])
            for kind, remaining in (("chat", 5), ("play", 9)):
                for _ in range(remaining):
                    self.assertTrue(post(kind).json()["changed"])
                self.assertFalse(post(kind).json()["changed"])
            with db.read_snapshot() as (state,conn):
                self.assertEqual(state["revision"], initial["revision"])
                result = growth.progress([], conn, state=state)
                self.assertEqual(result["xp"], 5 + 10 + 25 + 30)
                daily = result["daily"]
                self.assertEqual({item["key"]:item["count"] for item in daily if item["count"]},{"chat":1,"play":3})

    def test_period_boundaries(self):
        minute = timedelta(minutes=1)
        four = MONDAY + timedelta(hours=4)
        self.assertEqual(growth.periods(MONDAY-minute)["daily"], "2026-12-20")
        self.assertEqual(growth.periods(MONDAY), {"daily":"2026-12-21", "weekly":"2026-12-14"})
        self.assertEqual(growth.periods(four-minute)["weekly"], "2026-12-14")
        self.assertEqual(growth.periods(four)["weekly"], "2026-12-21")
        utc = datetime(2026, 12, 20, 20, tzinfo=timezone.utc)
        self.assertEqual(growth.periods(utc), growth.periods(four))
        self.assertEqual(growth.periods(datetime(2027, 1, 1))["weekly"], "2026-12-28")

    def test_daily_tasks_are_personal_and_paid_once(self):
        task = dict(id="a", due="2026-12-21", owner="m2", done=True)
        state = {"starter_steps": [], "tasks": [task], "room_id": "r"}
        def daily(when=MONDAY):
            result = growth.progress([], self.conn, when, state=state)
            return {t["key"]:t for t in result["daily"]}
        self.assertEqual(set(daily()), {"chat","play"})
        self.assertFalse(growth.duty_done(state,self.conn,task,"m2",MONDAY))
        task["owner"]="m1"
        self.assertFalse(daily()["duty"]["done"])
        self.assertTrue(growth.duty_done(state,self.conn,task,"m1",MONDAY))
        self.assertFalse(growth.duty_done(state,self.conn,task,"m1",MONDAY))
        def xp():
            return growth.progress([], self.conn, MONDAY)["xp"]
        self.assertEqual(xp(), 15)
        task["done"] = False
        self.assertFalse(growth.duty_done(state, self.conn, task, "m1", MONDAY))
        self.assertEqual(xp(), 15)
        task["done"] = True
        self.assertFalse(growth.duty_done(state, self.conn, task, "m1", MONDAY))
        self.assertEqual(growth.progress([], self.conn, MONDAY)["weekly"][2]["count"], 1)
        growth.duty_done(state, self.conn, dict(task, id="another"), "m1", MONDAY)
        self.assertEqual(xp(), 15 + 40)
        growth.record(self.conn,"chat","c",MONDAY)
        growth.record(self.conn,"chat","retry",MONDAY)
        self.assertEqual(xp(), 20 + 40)
        for key in ("a","a","b"):
            growth.record(self.conn,"play",key,MONDAY)
        self.assertEqual(daily()["play"]["count"],2)
        self.assertEqual(xp(), 20 + 40)
        growth.record(self.conn,"play","c",MONDAY)
        growth.record(self.conn,"play","extra",MONDAY)
        self.assertEqual(xp(), 30 + 40)
        self.assertTrue(all(item["done"] for item in daily().values()))
        tomorrow=daily(MONDAY+timedelta(days=1))
        self.assertEqual(set(tomorrow), {"chat","play"})
        self.assertFalse(any(item["count"] for item in tomorrow.values()))

    @patch.object(growth, "TASKS", ())
    def test_existing_records_and_empty_catalog(self):
        self.assertFalse(growth.record(self.conn, "example", "1"))
        self.conn.execute("PRAGMA query_only=ON")
        result = growth.progress(["settings", "settings"], self.conn)
        self.assertEqual(result["xp"], 30)
        self.assertEqual((result["daily"], result["weekly"]), ([], []))
        self.assertFalse(self.conn.execute("SELECT 1 FROM sqlite_master").fetchone())

    @patch.object(growth, "TASKS", TRIAL)
    def test_rewards(self):
        def snapshot(now):
            return growth.progress(growth.STARTER_XP, self.conn, now)
        today = MONDAY + timedelta(hours=8)
        tomorrow = today + timedelta(days=1)
        self.assertTrue(growth.record(self.conn, "example", "1", today))
        self.assertFalse(growth.record(self.conn, "example", "1", today))
        self.assertEqual(snapshot(today)["xp"], 110)
        self.assertTrue(growth.record(self.conn, "example", "2", today))
        self.assertEqual(snapshot(today)["xp"], 115)
        self.assertTrue(snapshot(today)["daily"][0]["done"])
        self.assertFalse(growth.record(self.conn, "example", "2", tomorrow))
        self.assertEqual(snapshot(tomorrow)["daily"][0]["count"], 0)
        self.assertEqual(snapshot(tomorrow)["weekly"][0]["count"], 2)
        growth.record(self.conn, "example", "3", tomorrow)
        growth.record(self.conn, "example", "4", tomorrow)
        growth.record(self.conn, "example", "5", tomorrow)
        result = snapshot(today + timedelta(weeks=2))
        self.assertEqual(result["weekly"][0]["count"], 0)
        self.assertEqual(result["xp"], 130)
        self.assertEqual(result["level"], result["max_level"])
        self.assertIsNone(result["next_level"])
        with patch.object(growth, "TASKS", ()):
            self.assertEqual(snapshot(tomorrow)["xp"], 130)

    @patch.object(growth, "TASKS", TRIAL)
    def test_rollback(self):
        growth.record(self.conn, "example", "1", MONDAY)
        self.conn.rollback()
        self.assertEqual(growth.progress([], self.conn, MONDAY)["daily"][0]["count"], 0)
        self.assertTrue(growth.record(self.conn, "example", "1", MONDAY))

    def test_week_off_and_east_eight_midnight(self):
        before = datetime(2026, 12, 20, 15, 59, tzinfo=timezone.utc)
        after = before + timedelta(minutes=1)
        growth.record(self.conn, "chat", "before", before)
        growth.record(self.conn, "chat", "after", after)
        growth.record(self.conn, "play", "partial", after)
        later = growth.progress(["agreement"], self.conn, after + timedelta(weeks=1))
        self.assertEqual(later["xp"], 40)
        self.assertEqual(later["level"], 2)
        self.assertEqual(set(later["available"]), {"affairs", "settings", "connection"})
        self.assertEqual([(t["key"], t["count"]) for t in later["daily"]], [("chat", 0), ("play", 0)])
        self.assertEqual([t["count"] for t in later["weekly"]], [0, 0, 0])
        self.assertEqual(growth.progress([], self.conn, after)["daily"][1]["count"], 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM frog_rewards").fetchone()[0], 5)

    def test_weekly_reset_preserves_daily_and_rewards(self):
        four = MONDAY + timedelta(hours=4)
        before = four - timedelta(seconds=1)
        for kind, target in (("chat", 5), ("play", 10), ("duty", 2)):
            for index in range(target + 1):
                growth.record(self.conn, kind, str(index), before)
            self.assertFalse(growth.record(self.conn, kind, "0", four))
        previous = growth.progress([], self.conn, before)
        self.assertEqual({t["key"]: t["count"] for t in previous["weekly"]},
                         {"weekly_chat": 5, "weekly_play": 10, "weekly_duty": 2})
        self.assertEqual(previous["xp"], 125)
        current = growth.progress([], self.conn, four)
        self.assertEqual(current["daily"], previous["daily"])
        self.assertEqual(current["xp"], previous["xp"])
        self.assertEqual([t["count"] for t in current["weekly"]], [0, 0, 0])
        growth.record(self.conn, "chat", "new", four)
        self.assertEqual(growth.progress([], self.conn, four)["weekly"][0]["count"], 1)


class TitleTest(unittest.TestCase):
    def setUp(self):
        import os
        import storage as db
        from fastapi.testclient import TestClient
        self.enterContext(isolated_account())
        self.enterContext(patch.dict(os.environ, SOULBAND_EDITION="legacy", SOULBAND_STRICT_AUTH="0",
                                     SOULBAND_CACHE_CONFIG=str(Path.cwd() / "unused-test-cache.json")))
        # Prevent application logging from opening a file during import.
        with patch.object(Path, "mkdir", side_effect=OSError):
            import app
        self.db = db
        db.transact(db.ensure_local_account, initial_state=lambda: db.seed(sample_room=False))
        self.client = TestClient(app.app)
        self.addCleanup(self.client.close)

    def state(self):
        return self.client.get("/api/state").raise_for_status().json()

    def equip(self, key):
        return self.client.post("/api/growth/title", json={"key": key})

    def isolate_avatars(self):
        folder = Path(gettempdir()) / f"soulband-avatar-{uuid4().hex}"
        folder.mkdir()
        self.addCleanup(folder.rmdir)
        self.enterContext(patch.object(self.db, "DB_PATH", folder / "test.sqlite3"))
        avatars = folder / "avatars"
        avatars.mkdir()
        self.addCleanup(avatars.rmdir)

    def upload(self, data, mime="png"):
        encoded = base64.b64encode(data).decode("ascii")
        return self.client.post("/api/profile/avatar", json={"data_url": f"data:image/{mime};base64,{encoded}"})

    def save_avatar(self, avatar):
        return self.client.put("/api/profile", json={"name": "小蛙", "avatar": avatar})

    def test_avatar_round_trip(self):
        self.isolate_avatars()
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        filename = f"m1_{hashlib.sha256(png).hexdigest()[:16]}.png"
        avatar = "custom:" + filename
        url = "/api/avatars/" + filename
        self.addCleanup((self.db.DB_PATH.parent / "avatars" / filename).unlink, missing_ok=True)
        for _ in range(2):
            result = self.upload(png).raise_for_status().json()
            self.assertEqual(result, {"ok": True, "avatar": avatar, "url": url})
        self.assertEqual(self.state()["members"][0]["avatar"], avatar)
        self.assertEqual((self.db.DB_PATH.parent / "avatars" / filename).read_bytes(), png)
        response = self.client.get(url).raise_for_status()
        self.assertEqual(response.content, png)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["cache-control"], "private, max-age=3600")
        self.save_avatar("big").raise_for_status()
        self.save_avatar(avatar).raise_for_status()
        self.assertEqual(self.state()["members"][0]["avatar"], avatar)

    def test_avatar_formats_and_limits(self):
        self.isolate_avatars()
        for mime, signature, ext in (("jpeg", b"\xff\xd8\xff", "jpg"), ("webp", b"RIFF1234WEBP", "webp")):
            data = signature.ljust(512 * 1024, b"\0")
            filename = f"m1_{hashlib.sha256(data).hexdigest()[:16]}.{ext}"
            self.addCleanup((self.db.DB_PATH.parent / "avatars" / filename).unlink, missing_ok=True)
            self.assertEqual(self.upload(data + b"x", mime).status_code, 400)
            result = self.upload(data, mime).raise_for_status().json()
            self.assertTrue(result["url"].endswith("." + ext))
            self.assertEqual(self.client.get(result["url"]).headers["content-type"], "image/" + mime)

    def test_avatar_rejects_invalid_data(self):
        self.isolate_avatars()
        for mime, data in (("png", b"<script>"), ("png", b"\xff\xd8\xff"),
                           ("webp", b"RIFF1234FAKE"), ("jpeg", b"invalid"), ("gif", b"GIF89a")):
            self.assertEqual(self.upload(data, mime).status_code, 400)
        for value in ("data:image/png;base64,iVBORw0KGgo=!", "iVBORw0KGgo="):
            self.assertEqual(self.client.post("/api/profile/avatar", json={"data_url": value}).status_code, 400)
        self.assertFalse(any((self.db.DB_PATH.parent / "avatars").iterdir()))

    def test_avatar_paths_and_presets(self):
        self.isolate_avatars()
        self.assertEqual(self.state()["identity"]["growth"]["unlocked_avatars"], ["initial", "big", "little"])
        for key in growth.PET_AVATARS:
            denied = self.save_avatar(key)
            self.assertEqual(denied.status_code, 400)
            self.assertIn(f"需先解锁伙伴{growth.CHARACTERS[key][0]}才能使用该头像", denied.text)
        self.db.mutate(lambda s: s["members"][0].update(avatar="milk_dog"))
        self.save_avatar("milk_dog").raise_for_status()
        for key in ("initial", "big", "little"):
            self.save_avatar(key).raise_for_status()
            self.assertEqual(self.state()["members"][0]["avatar"], key)
        for name in ("../abcdefgh.png", r"..\abcdefgh.png", "<script>.png", "abcdefgh.png", "short.jpg"):
            self.assertEqual(self.save_avatar("custom:" + name).status_code, 400)
        for name in ("%2e%2e%2fabcdefgh.png", "..%5Cabcdefgh.png", "abcdefgh.png"):
            self.assertIn(self.client.get("/api/avatars/" + name).status_code, (400, 404))
        self.assertEqual(self.save_avatar("unknown").status_code, 400)
        self.assertEqual(self.state()["members"][0]["avatar"], "little")

    def test_room_name(self):
        initial = self.state()
        self.assertEqual(initial["room_name"], "我们的寝室")
        url = "/api/room/name"
        for invalid in ("  ", "蛙" * 25):
            self.assertEqual(self.client.put(url, json={"name": invalid}).status_code, 400)
        denied = self.client.put(url, headers={"X-Member-Id": "m2"}, json={"name": "寝室"})
        self.assertEqual(denied.status_code, 403)
        name = "蛙" * 24
        result = self.client.put(url, json={"name": " " + name + " "})
        self.assertEqual(result.json(), {"ok": True, "room_name": name})
        updated = self.state()
        self.assertEqual(updated["revision"], initial["revision"] + 1)
        self.assertEqual(updated["room_name"], name)
        self.assertEqual(self.client.get("/api/state", params={"since": updated["revision"]}).json()["room_name"], name)

    def test_unconfigured_account(self):
        self.db.mutate(lambda s: s.update(profile_ready=False))
        identity = self.state()["identity"]
        self.assertEqual(identity["achievements"], [])
        self.assertFalse(any(item["unlocked"] for item in identity["achievement_items"]))
        self.assertEqual(self.equip("milk_frog").status_code, 400)

    def test_switch_title(self):
        self.client.put("/api/room/setup", json={"member_count": 3}).raise_for_status()
        self.equip("milk_frog").raise_for_status()
        self.equip("warm_home").raise_for_status()
        items = self.state()["identity"]["achievement_items"]
        self.assertEqual([item["key"] for item in items if item["equipped"]], ["warm_home"])
        with self.db.connection() as conn:
            self.assertEqual(conn.execute("SELECT key FROM frog_titles").fetchall(), [("warm_home",)])

    def test_starter_without_hosting(self):
        self.assertEqual(self.state()["identity"]["achievements"], ["milk_frog"])
        for step, xp in (("agreement", 30), ("affairs", 60), ("settings", 90), ("settings", 90)):
            data = self.client.put("/api/growth/starter/" + step).raise_for_status().json()
            self.assertEqual(data["growth"]["xp"], xp)
        identity = self.state()["identity"]
        self.assertEqual(identity["achievements"], ["milk_frog"])
        self.assertEqual(self.equip("master_of_milk").status_code, 400)

    def post_growth(self, route, key=None, status=200):
        response = self.client.post("/api/growth/" + route, json={} if key is None else {"key": key})
        self.assertEqual(response.status_code, status, response.text)
        if status == 200:
            self.assertTrue(response.json()["ok"])
            return response.json()["growth"]

    def max_pet(self, key):
        with self.db.connection() as conn:
            conn.execute("UPDATE frog_characters SET xp=? WHERE key=?", (growth.LEVEL_XP[-1], key))

    def test_unlock_chain(self):
        for index, key in enumerate(growth.VISIBLE_CHARACTERS[1:]):
            prev = growth.VISIBLE_CHARACTERS[index]
            denied = self.client.post("/api/growth/character/unlock", json={"key": key})
            self.assertEqual(denied.status_code, 400)
            self.assertIn(f"需要先将{growth.CHARACTERS[prev][0]}练至满级", denied.text)
            if index:
                self.max_pet(prev)
            else:
                self.db.mutate(lambda s: s.update(starter_steps=list(growth.STARTER_XP)))
                self.post_growth("character/unlock", "milk_dog", 400)
            chars = self.state()["identity"]["growth"]["characters"]
            self.assertEqual([c["key"] for c in chars if c["can_unlock"]], [key])
            self.assertEqual([c["prereq_key"] for c in chars], [None, *growth.VISIBLE_CHARACTERS[:-1], None])
            self.assertEqual([c["prereq_name"] for c in chars], [None, "奶蛙", "奶蛋", "奶狗", "奶豚", None])
            self.assertEqual(self.save_avatar(key).status_code, 400)
            view = self.post_growth("character/unlock", key)
            self.assertFalse(any(c["can_unlock"] for c in view["characters"]))
            self.assertEqual(view["unlocked_avatars"], ["initial", "big", "little", *growth.VISIBLE_CHARACTERS[1:index+2]])
            self.save_avatar(key).raise_for_status()

    def unlock_family(self):
        self.db.mutate(lambda s: s.update(starter_steps=list(growth.STARTER_XP)))
        for key in ("milk_egg", "milk_dog", "milk_capy", "milk_mouse"):
            self.post_growth("boss/complete", status=400)
            self.post_growth("character/unlock", key)
            self.assertEqual(self.equip(key).json()["equipped_title"]["key"], key)
            if key != "milk_mouse":
                self.max_pet(key)

    def test_legacy_and_active_reward(self):
        self.db.mutate(lambda s: s.update(starter_steps=["agreement", "settings"]))
        with self.db.connection() as conn:
            conn.execute("""CREATE TABLE frog_rewards(task,period,start,count,target,xp,
                         PRIMARY KEY(task,period,start))""")
            conn.execute("INSERT INTO frog_rewards VALUES('old','daily','2025-01-01',1,1,35)")
        initial = self.state()["identity"]["growth"]
        self.assertEqual((initial["active_character"], initial["xp"]), ("milk_frog", 95))
        self.assertEqual([c["name"] for c in initial["characters"]], ["奶蛙","奶蛋","奶狗","奶豚","奶鼠","豆奶"])
        self.assertEqual(set(initial["characters"][0]), set(
            "key name hidden unlocked level max_level xp next_level persona_tag active prereq_key prereq_name can_unlock".split()))
        self.post_growth("character/unlock", "milk_egg")
        with self.db.connection() as conn:
            for event in ("a","b"):
                growth.record(conn, "play", event, MONDAY)
        self.post_growth("character/select", "milk_egg")
        with self.db.connection() as conn:
            for event in ("c","d"):
                growth.record(conn, "play", event, MONDAY)
        self.post_growth("character/unlock", "milk_dog", 400)
        result = self.state()["identity"]["growth"]
        self.assertEqual((result["active_character"], result["xp"], result["level"]), ("milk_egg",10,1))
        self.assertEqual([c["xp"] for c in result["characters"]], [95,10,0,0,0,0])
        self.assertEqual(self.post_growth("character/select", "milk_frog")["xp"], 95)

    def test_boss_before_master(self):
        self.post_growth("character/unlock", "milk_egg", 400)
        self.post_growth("character/select", "milk_dog", 400)
        self.unlock_family()
        self.post_growth("character/unlock", "soy_milk", 400)
        self.post_growth("character/select", "soy_milk", 400)
        self.assertEqual(self.equip("soy_milk").status_code, 400)
        self.assertEqual(self.equip("strongest_vs_strongest").status_code, 400)
        self.post_growth("boss/complete", status=400)
        self.max_pet("milk_mouse")
        self.assertEqual(self.state()["identity"]["growth"]["boss_challenge"],
                         dict(available=True, cleared=False, opponents=["DeepSeek 娘", "Claude 娘", "GPT 娘"]))
        self.assertEqual(self.save_avatar("soy_milk").status_code, 400)
        view = self.post_growth("boss/complete")
        self.assertTrue(view["boss_challenge"]["cleared"])
        self.assertFalse(view["boss_challenge"]["available"])
        self.post_growth("boss/complete", status=400)
        self.assertIn("soy_milk", view["unlocked_avatars"])
        self.save_avatar("soy_milk").raise_for_status()
        self.post_growth("character/select", "soy_milk")
        self.assertEqual(self.equip("soy_milk").json()["equipped_title"]["title"], "豆奶")
        self.assertEqual(self.equip("strongest_vs_strongest").json()["equipped_title"]["title"], "最强VS最强")
        self.assertIn("master_of_milk", self.state()["identity"]["achievements"])

    def test_mouse_growth_and_boss_threshold(self):
        self.assertEqual(growth.VISIBLE_CHARACTERS,
                         ("milk_frog", "milk_egg", "milk_dog", "milk_capy", "milk_mouse"))
        self.post_growth("character/select", "milk_mouse", 400)
        self.assertNotIn("milk_mouse", self.state()["identity"]["achievements"])
        self.unlock_family()
        selected = self.post_growth("character/select", "milk_mouse")
        self.assertEqual((selected["active_character"], selected["level"]), ("milk_mouse", 1))
        with self.db.connection() as conn:
            growth.record(conn, "duty", "mouse-duty", MONDAY)
            growth.record(conn, "chat", "mouse-chat", MONDAY)
        identity = self.state()["identity"]
        self.assertIn("milk_mouse", identity["achievements"])
        self.assertNotIn("master_of_milk", identity["achievements"])
        result = identity["growth"]
        self.assertEqual((result["xp"], result["level"]), (20, 2))
        self.assertFalse(result["boss_challenge"]["available"])
        self.assertFalse(result["boss_challenge"]["cleared"])

    def test_desktop_locked(self):
        self.unlock_family()
        view = self.post_growth("character/select", "milk_dog")
        self.assertIs(view["multi_pet_unlocked"], False)
        self.assertEqual(view["desktop_characters"], ["milk_dog"])
        self.assertIn("和奶狗聊一次", [t["title"] for t in view["daily"]])
        self.assertIn("本周陪奶狗玩 10 次", [t["title"] for t in view["weekly"]])
        response = self.client.post("/api/growth/desktop/toggle", json={"key": "milk_capy"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("豆奶", response.text)

    def test_master_without_boss(self):
        self.unlock_family()
        for index, key in enumerate(("milk_egg","milk_dog","milk_capy","milk_mouse")):
            self.assertNotIn("master_of_milk", self.state()["identity"]["achievements"])
            self.post_growth("character/select", key)
            with self.db.connection() as conn:
                for day in range(6):
                    growth.record(conn, "duty", f"{key}-{day}", MONDAY+timedelta(days=index*6+day))
        identity = self.state()["identity"]
        self.assertFalse(identity["growth"]["boss_challenge"]["cleared"])
        self.assertIs(identity["growth"]["multi_pet_unlocked"], False)
        route = "desktop/toggle"
        self.post_growth(route, "milk_dog", 400)
        self.post_growth("boss/complete")
        self.assertIs(self.state()["identity"]["growth"]["multi_pet_unlocked"], True)
        for key in ("unknown", "milk_mouse"):
            self.post_growth(route, key, 400)
        self.post_growth(route, "milk_dog")
        self.post_growth(route, "milk_capy")
        self.assertEqual(self.state()["identity"]["growth"]["desktop_characters"],
                         ["milk_mouse", "milk_dog", "milk_capy"])
        view = self.post_growth(route, "milk_mouse")
        self.assertEqual(view["active_character"], "milk_dog")
        self.assertEqual(view["desktop_characters"], ["milk_dog", "milk_capy"])
        view = self.post_growth(route, "soy_milk")
        self.assertEqual(view["desktop_characters"], ["milk_dog", "milk_capy", "soy_milk"])
        self.post_growth("character/select", "soy_milk")
        self.assertIn("本周和豆奶聊天 5 次", [t["title"] for t in self.state()["identity"]["growth"]["weekly"]])
        self.post_growth("character/select", "milk_dog")
        view = self.post_growth("character/select", "milk_egg")
        self.assertEqual(view["desktop_characters"], ["milk_dog", "milk_capy", "soy_milk", "milk_egg"])
        self.assertIn("master_of_milk", identity["achievements"])
        self.assertEqual(self.equip("master_of_milk").json()["equipped_title"]["title"], "the master of 奶")

    def test_room_pairing_and_remote_access(self):
        from fastapi.testclient import TestClient
        import app
        self.client.put("/api/room/setup", json={"member_count": 3}).raise_for_status()
        self.db.mutate(lambda s: s.update(client_sessions={
            "self": {"member_id": "m1"}, "demo": {"member_id": "m2", "demo_seat": True},
            "expired": {"member_id": "m2", "expires": 1}}))
        self.assertEqual(self.state()["identity"]["achievements"], ["warm_home", "milk_frog"])
        self.assertEqual(self.equip("warm_home").status_code, 200)
        code = self.client.post("/api/access/code", json={"member_id": "m2"}).json()["code"]
        peer = TestClient(app.app, client=("192.168.1.2", 51234))
        self.addCleanup(peer.close)
        token = peer.post("/api/access/redeem", json={"code": code, "platform": "pc"}).json()["token"]
        peer.headers.update({"Authorization": "Bearer " + token, "X-Member-Id": "m1"})
        self.assertIn("not_alone", self.state()["identity"]["achievements"])
        self.assertEqual(peer.post("/api/growth/title", json={"key": None}).status_code, 403)
        self.assertEqual(peer.put("/api/growth/starter/settings").status_code, 403)
        for route in ("character/unlock", "character/select", "boss/complete", "desktop/toggle"):
            for client in (peer, self.client):
                response = client.post("/api/growth/"+route, headers={"X-Member-Id":"m2"},
                                       json={} if route=="boss/complete" else {"key":"milk_egg"})
                self.assertEqual(response.status_code, 403)
        self.assertEqual(peer.put("/api/room/name", json={"name": "寝室"}).status_code, 403)
        remote = peer.get("/api/state").json()
        self.assertNotIn("growth", remote["identity"])
        self.assertNotIn("achievement_items", remote["identity"])
        self.assertEqual(remote["members"][0]["title"], "温暖的家")
        self.db.mutate(lambda s: s.update(client_sessions={}, mobile_sessions={"phone": {"member_id": "m3"}}))
        self.assertEqual(self.equip("not_alone").status_code, 200)

    def test_title_contract_and_persistence(self):
        initial = self.state()
        self.assertIsNone(initial["identity"]["equipped_title"])
        self.assertEqual(initial["members"][0]["title"], "")
        self.assertEqual(self.client.post("/api/growth/title", headers={"X-Member-Id": "m2"},
                                          json={"key": "milk_frog"}).status_code, 403)
        result = self.equip("milk_frog").raise_for_status().json()
        self.assertTrue(result["ok"])
        self.assertEqual(result["equipped_title"], {"key": "milk_frog", "title": "奶蛙"})
        self.assertEqual([item["key"] for item in result["achievement_items"]], [
            "warm_home", "not_alone", "milk_frog", "milk_egg", "milk_dog",
            "milk_capy", "milk_mouse", "soy_milk", "strongest_vs_strongest", "master_of_milk"])
        for item in result["achievement_items"]:
            self.assertEqual(set(item), {"key", "title", "desc", "unlocked", "equipped", "hidden"})
            self.assertEqual(item["hidden"], item["key"] in ("soy_milk", "strongest_vs_strongest"))
            self.assertEqual(item["equipped"], item["key"] == "milk_frog")
        for key in ("warm_home", "not_alone", "master_of_milk", "unknown"):
            response = self.equip(key)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["detail"], "尚未解锁该成就，无法装备为称号")
        saved = self.client.get("/api/state", params={"since": initial["revision"]}).json()
        self.assertEqual(saved["members"][0]["title"], "奶蛙")
        self.assertEqual(saved["identity"]["achievement_items"], result["achievement_items"])
        for key in ("", None):
            self.equip("milk_frog").raise_for_status()
            self.assertIsNone(self.equip(key).json()["equipped_title"])
            self.assertEqual(self.state()["members"][0]["title"], "")
