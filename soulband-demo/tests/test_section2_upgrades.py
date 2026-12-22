import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

import app as server
import companion
import frog_chat
import storage as db


class Section2UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db = db.DB_PATH
        db.DB_PATH = Path(self.tmp.name) / "room.sqlite3"
        self.client = TestClient(server.app)

    def tearDown(self):
        self.client.close()
        db.DB_PATH = self.old_db
        self.tmp.cleanup()

    def test_encounter_lines_cover_special_and_general_pairs(self):
        a, b = companion.encounter_lines("milk_frog", "soy_milk", 0)
        self.assertIn("大姐头", a)
        self.assertIn("哼", b)
        c, d = companion.encounter_lines("milk_dog", "milk_egg", 0)
        self.assertTrue(c and d and c != d)
        e, f = companion.encounter_lines("milk_frog", "milk_capy", 1)
        self.assertTrue(e and f)

    def test_six_pet_openings_and_voices_are_distinct(self):
        keys = ("milk_frog", "milk_egg", "milk_dog", "milk_capy", "milk_mouse", "soy_milk")
        openings = [frog_chat.opening_for(k) for k in keys]
        self.assertEqual(len(set(openings)), 6)
        self.assertEqual(frog_chat.opening_for("milk_frog"), frog_chat.OPENING)
        for k in keys:
            self.assertIn(k, frog_chat.CHARACTER_VOICES)
            self.assertTrue(frog_chat.CHARACTER_VOICES[k].strip())

    def test_backup_export_and_import_roundtrip(self):
        # Seed initial room state
        initial = self.client.get("/api/state")
        self.assertEqual(initial.status_code, 200)
        orig_bills = len(initial.json()["bills"])

        exported = self.client.get("/api/admin/backup/export")
        self.assertEqual(exported.status_code, 200)
        self.assertTrue(exported.content.startswith(b"SQLite format 3\x00"))
        self.assertIn("soulband-backup-", exported.headers.get("content-disposition", ""))

        # Mutate state by adding a bill
        added = self.client.post(
            "/api/bills",
            json={"title": "临时测试账单", "amount": "40", "participants": ["m1", "m2"]},
        )
        self.assertEqual(added.status_code, 200)
        after_add = self.client.get("/api/state").json()
        self.assertEqual(len(after_add["bills"]), orig_bills + 1)

        # Reject invalid payload
        bad = self.client.post(
            "/api/admin/backup/import",
            content=b"not a sqlite file at all" * 10,
            headers={"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(bad.status_code, 400)

        # Restore original snapshot
        restored = self.client.post(
            "/api/admin/backup/import",
            content=exported.content,
            headers={"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(restored.status_code, 200)
        self.assertEqual(restored.json()["bills"], orig_bills)
        after_restore = self.client.get("/api/state").json()
        self.assertEqual(len(after_restore["bills"]), orig_bills)


if __name__ == "__main__":
    unittest.main()
