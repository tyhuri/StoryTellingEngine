"""Create a point-in-time local backup of StoryTellingEngine user data."""
import datetime as dt
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
BACKUP_DIR = ROOT / "backups"
DB_PATH = DATA / "guest_accounts.sqlite3"
INCLUDE_FILES = [
    DATA / "admin_characters.json",
    DATA / "sharing.json",
]
INCLUDE_DIRS = [
    DATA / "guest_users",
    DATA / "output",
    DATA / "voices",
]
KEEP_DAYS = 21


def main():
    if not DATA.is_dir():
        raise RuntimeError(f"Missing development data directory: {DATA}")
    if not DB_PATH.is_file():
        raise RuntimeError(f"Required development database is missing: {DB_PATH}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = BACKUP_DIR / f"storytellingengine-{stamp}.zip"
    try:
        with tempfile.TemporaryDirectory(prefix="ste-backup-") as temp_name:
            temp = Path(temp_name)
            source = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
            destination = sqlite3.connect(temp / "guest_accounts.sqlite3")
            try:
                source.backup(destination)
                check = destination.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise RuntimeError(f"SQLite integrity check failed: {check}")
            finally:
                destination.close()
                source.close()

            for item in INCLUDE_FILES:
                if item.is_file():
                    shutil.copy2(item, temp / item.name)
            for directory in INCLUDE_DIRS:
                if directory.is_dir():
                    shutil.copytree(directory, temp / directory.name)

            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                for file in temp.rglob("*"):
                    if file.is_file():
                        archive.write(file, file.relative_to(temp))

            with zipfile.ZipFile(target) as archive:
                bad = archive.testzip()
                names = archive.namelist()
                if bad or "guest_accounts.sqlite3" not in names:
                    raise RuntimeError(f"ZIP verification failed: {bad or 'missing database'}")

        cutoff = dt.datetime.now().timestamp() - KEEP_DAYS * 86400
        for old in BACKUP_DIR.glob("storytellingengine-*.zip"):
            try:
                if old != target and old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass
    except Exception:
        target.unlink(missing_ok=True)
        raise

    print(f"Development backup created: {target}")
    print(f"Archive size: {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
