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
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / f"storytellingengine-{stamp}.zip"

    with tempfile.TemporaryDirectory(prefix="ste-backup-") as temp_name:
        temp = Path(temp_name)
        if DB_PATH.exists():
            source = sqlite3.connect(DB_PATH)
            destination = sqlite3.connect(temp / "guest_accounts.sqlite3")
            try:
                source.backup(destination)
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

    # Keep recent daily backups; leave failed/in-progress work untouched.
    cutoff = dt.datetime.now().timestamp() - KEEP_DAYS * 86400
    for old in BACKUP_DIR.glob("storytellingengine-*.zip"):
        try:
            if old != target and old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:
            pass

    print(f"Backup created: {target}")
    print(f"Size: {target.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
