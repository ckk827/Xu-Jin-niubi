"""Exercise trial recurring tasks only on an in-memory account."""
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from datetime import datetime, timedelta, timezone
import sqlite3
import unittest
from unittest.mock import patch

import frog_growth as growth

TRIAL = (growth.Task("a", "A", "daily", "example", 2, 5),
         growth.Task("b", "B", "weekly", "example", 3, 10))
MONDAY = datetime(2026, 12, 21)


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

        with TemporaryDirectory() as folder, patch.object(db, "DB_PATH", Path(folder)/"trial.sqlite3"):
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
            self.assertTrue(post("chat").json()["changed"])
            self.assertFalse(post("chat").json()["changed"])
            with db.read_snapshot() as (state,conn):
                self.assertEqual(state["revision"], initial["revision"])
                daily=growth.progress([],conn,state=state)["daily"]
                self.assertEqual({item["key"]:item["count"] for item in daily if item["count"]},{"chat":1,"play":1})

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

    def test_trial_daily_tasks_are_personal_and_free(self):
        task = dict(id="a", due="2026-12-21", owner="m2", done=True)
        state = {"starter_steps": [], "tasks": [task], "room_id": "r"}
        def daily(when=MONDAY):
            result = growth.progress([], self.conn, when, state=state)
            self.assertEqual(result["xp"], 0)
            return {t["key"]:t for t in result["daily"]}
        self.assertEqual(set(daily()), {"chat","play"})
        self.assertFalse(growth.duty_done(state,self.conn,task,"m2",MONDAY))
        task["owner"]="m1"
        self.assertFalse(daily()["duty"]["done"])
        self.assertTrue(growth.duty_done(state,self.conn,task,"m1",MONDAY))
        self.assertFalse(growth.duty_done(state,self.conn,task,"m1",MONDAY))
        growth.record(self.conn,"chat","c",MONDAY)
        for key in ("a","a","b"):
            growth.record(self.conn,"play",key,MONDAY)
        self.assertEqual(daily()["play"]["count"],2)
        growth.record(self.conn,"play","c",MONDAY)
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
        self.assertEqual(snapshot(today)["xp"], 90)
        self.assertTrue(growth.record(self.conn, "example", "2", today))
        self.assertEqual(snapshot(today)["xp"], 95)
        self.assertTrue(snapshot(today)["daily"][0]["done"])
        self.assertFalse(growth.record(self.conn, "example", "2", tomorrow))
        self.assertEqual(snapshot(tomorrow)["daily"][0]["count"], 0)
        self.assertEqual(snapshot(tomorrow)["weekly"][0]["count"], 2)
        growth.record(self.conn, "example", "3", tomorrow)
        growth.record(self.conn, "example", "4", tomorrow)
        growth.record(self.conn, "example", "5", tomorrow)
        result = snapshot(today + timedelta(weeks=2))
        self.assertEqual(result["weekly"][0]["count"], 0)
        self.assertEqual(result["xp"], 110)
        self.assertEqual(result["level"], result["max_level"])
        self.assertIsNone(result["next_level"])
        with patch.object(growth, "TASKS", ()):
            self.assertEqual(snapshot(tomorrow)["xp"], 110)

    @patch.object(growth, "TASKS", TRIAL)
    def test_rollback(self):
        growth.record(self.conn, "example", "1", MONDAY)
        self.conn.rollback()
        self.assertEqual(growth.progress([], self.conn, MONDAY)["daily"][0]["count"], 0)
        self.assertTrue(growth.record(self.conn, "example", "1", MONDAY))
