"""Persistent directory choice, host permissions and private communication boundaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import uuid
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app
import cache_settings
import storage as db

ROOT = Path(__file__).resolve().parents[1]


class CachePrivateTests(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / "tests/.data" / ("cache-private-" + uuid.uuid4().hex)
        self.folder.mkdir(parents=True)
        self.env = patch.dict(os.environ, {"SOULBAND_CACHE_CONFIG": str(self.folder / "preferences.json"), "SOULBAND_INITIAL_MODE": "demo"})
        self.env.start(); self.addCleanup(self.env.stop)
        self.previous_db = db.DB_PATH
        db.DB_PATH = self.folder / "business.sqlite3"
        self.addCleanup(setattr, db, "DB_PATH", self.previous_db)
        self.client = TestClient(app.app, client=("127.0.0.1", 9999))

    def test_directory_persists_in_fresh_process_and_preserves_old_files(self):
        selected = self.folder / "中文缓存 目录"
        old = self.folder / "old-model.bin"; old.write_bytes(b"keep original")
        response = self.client.put("/api/cache/settings", json={"directory": str(selected)})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["models_directory"], str(selected / "ollama/models"))
        result = subprocess.check_output([sys.executable, "-c", "import cache_settings;print(cache_settings.model_base_url());print(str(cache_settings.root()).encode('utf-8').hex())"], cwd=ROOT).decode()
        self.assertIn(str(selected).encode().hex(), result)
        self.assertIn(":11435", result)
        self.assertEqual(old.read_bytes(), b"keep original")

    def test_relative_path_and_busy_download_cannot_change_directory(self):
        self.assertEqual(self.client.put("/api/cache/settings", json={"directory": "relative/path"}).status_code, 400)
        with patch.dict(app.local_model_setup.STATUS, {"running": True}):
            response = self.client.put("/api/cache/settings", json={"directory": str(self.folder / "other")})
        self.assertEqual(response.status_code, 409)
        self.assertFalse(cache_settings.config_path().exists())

    def test_member_cannot_read_or_change_host_cache(self):
        code = self.client.post("/api/access/code", json={"member_id": "m2"}).json()["code"]
        token = self.client.post("/api/access/redeem", json={"code": code}).json()["token"]
        remote = TestClient(app.app, client=("192.0.2.10", 9000))
        headers = {"Authorization": "Bearer " + token}
        self.assertEqual(remote.get("/api/cache/settings", headers=headers).status_code, 403)
        self.assertEqual(remote.put("/api/cache/settings", headers=headers, json={"directory": str(self.folder)}).status_code, 403)
        self.assertNotIn("cache_settings", remote.get("/api/state", headers=headers).json())

    def test_private_context_is_not_saved_or_published(self):
        before = db.read()
        response = self.client.post("/api/private", json={"text": "晚上听见唱歌影响睡眠", "style": "gentle", "request": "我休息时先暂停唱歌", "recipient": "舍友", "context": "PRIVATE-GUARD-123"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("我", response.json()["reply"])
        self.assertIn("暂停唱歌", response.json()["reply"])
        self.assertNotIn("你的睡眠", response.json()["reply"])
        self.assertEqual(db.read(), before)
        self.assertNotIn("PRIVATE-GUARD-123", self.client.get("/api/state").text)


if __name__ == "__main__": unittest.main()
