import datetime as dt
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import backup_prod_data


class ProductionBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.data = self.root / "data-prod"
        self.backups = self.root / "backups-prod"
        self.data.mkdir()
        self.backups.mkdir()
        db = sqlite3.connect(self.data / "guest_accounts.sqlite3")
        db.execute("CREATE TABLE sample (value TEXT)")
        db.execute("INSERT INTO sample VALUES ('snapshot-ok')")
        db.commit()
        db.close()
        (self.data / "sharing.json").write_text(json.dumps({"enabled": True}), encoding="utf-8")
        (self.data / "guest_accounts.sqlite3-wal").write_text("must-not-copy", encoding="utf-8")
        (self.data / "guest_accounts.sqlite3-shm").write_text("must-not-copy", encoding="utf-8")

        self.patches = [
            patch.object(backup_prod_data, "DATA", self.data),
            patch.object(backup_prod_data, "BACKUP_DIR", self.backups),
            patch.object(backup_prod_data, "KEEP_DAYS", 21),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def test_creates_sqlite_consistent_production_only_archive_and_prunes_old_files(self):
        old = self.backups / f"{backup_prod_data.PREFIX}old.zip"
        old.write_bytes(b"old")
        old_time = (dt.datetime.now() - dt.timedelta(days=22)).timestamp()
        import os
        os.utime(old, (old_time, old_time))

        backup_prod_data.main()

        archives = list(self.backups.glob(f"{backup_prod_data.PREFIX}*.zip"))
        self.assertEqual(len(archives), 1)
        self.assertFalse(old.exists())
        with zipfile.ZipFile(archives[0]) as archive:
            self.assertIsNone(archive.testzip())
            names = set(archive.namelist())
            self.assertEqual(names, {"guest_accounts.sqlite3", "sharing.json"})
            extracted = Path(self.temp.name) / "restored.sqlite3"
            extracted.write_bytes(archive.read("guest_accounts.sqlite3"))
        restored = sqlite3.connect(extracted)
        try:
            self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(restored.execute("SELECT value FROM sample").fetchone()[0], "snapshot-ok")
        finally:
            restored.close()

    def test_missing_production_database_fails_closed(self):
        (self.data / "guest_accounts.sqlite3").unlink()
        with self.assertRaisesRegex(RuntimeError, "Required production database is missing"):
            backup_prod_data.main()
        self.assertEqual(list(self.backups.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
