import datetime as dt
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import backup_data


class DevelopmentBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.backups = self.root / "backups"
        self.data.mkdir()
        self.backups.mkdir()
        db = sqlite3.connect(self.data / "guest_accounts.sqlite3")
        db.execute("CREATE TABLE sample (value TEXT)")
        db.execute("INSERT INTO sample VALUES ('snapshot-ok')")
        db.commit()
        db.close()
        (self.data / "sharing.json").write_text(json.dumps({"enabled": True}), encoding="utf-8")
        (self.data / "guest_users").mkdir()
        (self.data / "guest_users" / "sample.json").write_text("{}", encoding="utf-8")
        self.patches = [
            patch.object(backup_data, "DATA", self.data),
            patch.object(backup_data, "DB_PATH", self.data / "guest_accounts.sqlite3"),
            patch.object(backup_data, "BACKUP_DIR", self.backups),
            patch.object(backup_data, "INCLUDE_FILES", [self.data / "sharing.json"]),
            patch.object(backup_data, "INCLUDE_DIRS", [self.data / "guest_users"]),
            patch.object(backup_data, "KEEP_DAYS", 21),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_creates_verified_sqlite_consistent_development_archive(self):
        backup_data.main()
        archives = list(self.backups.glob("storytellingengine-*.zip"))
        self.assertEqual(len(archives), 1)
        with zipfile.ZipFile(archives[0]) as archive:
            self.assertIsNone(archive.testzip())
            names = set(archive.namelist())
            self.assertEqual(names, {"guest_accounts.sqlite3", "sharing.json", "guest_users/sample.json"})
            restored_path = Path(self.temp.name) / "restored.sqlite3"
            restored_path.write_bytes(archive.read("guest_accounts.sqlite3"))
        restored = sqlite3.connect(restored_path)
        try:
            self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(restored.execute("SELECT value FROM sample").fetchone()[0], "snapshot-ok")
        finally:
            restored.close()

    def test_missing_development_database_fails_closed(self):
        backup_data.DB_PATH.unlink()
        with self.assertRaisesRegex(RuntimeError, "Required development database is missing"):
            backup_data.main()
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_prunes_archives_older_than_retention_window(self):
        old = self.backups / "storytellingengine-old.zip"
        old.write_bytes(b"old")
        old_time = (dt.datetime.now() - dt.timedelta(days=22)).timestamp()
        import os
        os.utime(old, (old_time, old_time))
        backup_data.main()
        self.assertFalse(old.exists())


if __name__ == "__main__":
    unittest.main()
