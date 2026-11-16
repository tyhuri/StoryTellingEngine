"""Create and verify a point-in-time backup of production StoryTellingEngine data."""
import datetime as dt
from pathlib import Path
import shutil
import sqlite3
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data-prod"
BACKUP_DIR = ROOT / "backups-prod"
KEEP_DAYS = 21
PREFIX = "storytellingengine-production-"


def main():
    if not DATA.is_dir():
        raise RuntimeError(f"Missing production data directory: {DATA}")
    db = DATA / "guest_accounts.sqlite3"
    if not db.is_file():
        raise RuntimeError(f"Required production database is missing: {db}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"{PREFIX}{dt.datetime.now():%Y%m%d-%H%M%S-%f}.zip"
    try:
        with tempfile.TemporaryDirectory(prefix="ste-prod-backup-") as temp_name:
            temp = Path(temp_name)
            source = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
            destination = sqlite3.connect(temp / db.name)
            try:
                source.backup(destination)
                check = destination.execute("PRAGMA integrity_check").fetchone()
                if not check or check[0] != "ok":
                    raise RuntimeError(f"SQLite integrity check failed: {check}")
            finally:
                destination.close()
                source.close()

            for item in DATA.iterdir():
                if item.name in {db.name, db.name + "-wal", db.name + "-shm"}:
                    continue
                dest = temp / item.name
                if item.is_file():
                    shutil.copy2(item, dest)
                elif item.is_dir():
                    shutil.copytree(item, dest)

            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
                for file in temp.rglob("*"):
                    if file.is_file():
                        archive.write(file, file.relative_to(temp))

            with zipfile.ZipFile(target) as archive:
                bad = archive.testzip()
                names = archive.namelist()
                if bad or not names or db.name not in names:
                    raise RuntimeError(f"ZIP verification failed: {bad or 'empty archive or missing database'}")

        cutoff = dt.datetime.now().timestamp() - KEEP_DAYS * 86400
        for old in BACKUP_DIR.glob(f"{PREFIX}*.zip"):
            try:
                if old != target and old.stat().st_mtime < cutoff:
                    old.unlink()
            except OSError:
                pass
    except Exception:
        target.unlink(missing_ok=True)
        raise

    print(f"Production backup created: {target}")
    print(f"Archive size: {target.stat().st_size:,} bytes; files: {len(names)}")
    for name in names:
        print(f"  {name}")


if __name__ == "__main__":
    main()
