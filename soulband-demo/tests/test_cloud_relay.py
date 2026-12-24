"""Tests for Cloud-to-PC local Ollama reverse long-polling relay."""
from __future__ import annotations

import asyncio
import json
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
import cloud_relay  # noqa: E402
import engine  # noqa: E402
import storage as db  # noqa: E402


class CloudRelayTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_db = db.DB_PATH
        db.DB_PATH = Path(self._tmp.name) / "state.sqlite3"
        cloud_relay.reset_state()
        self.client = TestClient(app.app)
        self.client.__enter__()

    def tearDown(self):
        cloud_relay.reset_state()
        self.client.__exit__(None, None, None)
        db.DB_PATH = self._old_db
        self._tmp.cleanup()

    def test_non_owner_cannot_register_or_submit_relay(self):
        self.client.post("/api/mobile/register", json={
            "username": "owner_r", "password": "secret123", "installation_id": "owner-r-001"
        })
        member = self.client.post("/api/mobile/register", json={
            "username": "member_r", "password": "secret123", "installation_id": "member-r-002"
        }).json()
        with TestClient(app.app, client=("192.0.2.10", 1234)) as remote:
            headers = {"Authorization": "Bearer " + member["token"]}
            self.assertEqual(remote.post("/api/relay/poll", json={"model": "qwen2.5:7b", "timeout": 1}, headers=headers).status_code, 403)
            self.assertEqual(remote.post("/api/relay/result", json={"job_id": "abcdef123456", "ok": True, "content": "{}"}, headers=headers).status_code, 403)
            self.assertEqual(remote.post("/api/relay/offline", headers=headers).status_code, 403)

    def test_dispatch_roundtrip_and_state_visibility(self):
        owner = self.client.post("/api/mobile/register", json={
            "username": "owner_rt", "password": "secret123", "installation_id": "owner-rt-001"
        }).json()
        headers = {"Authorization": "Bearer " + owner["token"]}

        async def scenario():
            # Register worker online via a short poll that will catch our dispatched job
            poll_task = asyncio.create_task(
                cloud_relay.relay_poll(
                    cloud_relay.PollInput(model="qwen2.5:7b", worker_name="DormPC", timeout=5),
                    x_member_id="m1",
                )
            )
            await asyncio.sleep(0.05)
            self.assertTrue(cloud_relay.is_worker_online())
            st = cloud_relay.status()
            self.assertTrue(st["online"])
            self.assertEqual(st["model"], "qwen2.5:7b")

            # Dispatch through engine.ollama while cloud mode == "unconfigured"
            state = db.read()
            self.assertEqual(state["mode"], "unconfigured")
            infer_task = asyncio.create_task(
                engine.ollama(state, "回答测试", {"q": "hi"}, engine.PrivateReply)
            )
            polled = await poll_task
            job = polled["job"]
            self.assertIsNotNone(job)
            self.assertIn("messages", job)
            self.assertIn("json_schema", job)

            # PC submits Ollama JSON result back
            res = await cloud_relay.relay_result(
                cloud_relay.ResultInput(
                    job_id=job["job_id"],
                    ok=True,
                    content=json.dumps({"reply": "来自电脑本地 Ollama 的回复！"}, ensure_ascii=False),
                ),
                x_member_id="m1",
            )
            self.assertTrue(res["ok"])
            reply_obj = await infer_task
            self.assertEqual(reply_obj.reply, "来自电脑本地 Ollama 的回复！")

            # Offline marks worker unavailable
            await cloud_relay.relay_offline(x_member_id="m1")
            self.assertFalse(cloud_relay.is_worker_online())

        asyncio.run(scenario())

        # Also verify /api/state exposes relay object to remote Android client
        with TestClient(app.app, client=("192.0.2.11", 1234)) as remote:
            st = remote.get("/api/state", headers=headers).json()
            self.assertIn("relay", st)
            self.assertFalse(st["relay"]["online"])


if __name__ == "__main__":
    unittest.main()
