import sqlite3, secrets, hashlib, hmac, time, uuid, os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_ROOT = Path(os.environ.get("STE_DATA_DIR", str(ROOT / "data"))).resolve()
DATA_ROOT.mkdir(parents=True, exist_ok=True)
DB = DATA_ROOT / "guest_accounts.sqlite3"
USERS_DIR = DATA_ROOT / "guest_users"
USERS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR = DATA_ROOT / "output"

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, salt BLOB NOT NULL, password_hash BLOB NOT NULL, created REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS stories(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, created REAL NOT NULL, audio_filename TEXT);
    CREATE TABLE IF NOT EXISTS characters(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, name TEXT NOT NULL, description TEXT NOT NULL, personality TEXT NOT NULL, appearance TEXT NOT NULL, role TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS audio_files(user_id TEXT NOT NULL, filename TEXT NOT NULL, created REAL NOT NULL, PRIMARY KEY(user_id,filename));
    """)
    columns = {row["name"] for row in con.execute("PRAGMA table_info(users)").fetchall()}
    if "active" not in columns:
        con.execute("ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
    if "password_scheme" not in columns:
        con.execute("ALTER TABLE users ADD COLUMN password_scheme TEXT NOT NULL DEFAULT 'pbkdf2'")
    con.execute("CREATE TABLE IF NOT EXISTS admin_accounts(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL COLLATE NOCASE,password_hash BLOB NOT NULL,password_scheme TEXT NOT NULL,created REAL NOT NULL,active INTEGER NOT NULL DEFAULT 1)")
    con.execute("CREATE TABLE IF NOT EXISTS admin_sessions(token_hash TEXT PRIMARY KEY,admin_id TEXT NOT NULL,expires REAL NOT NULL)")
    migrations = {
        "email": "TEXT",
        "email_verified": "INTEGER NOT NULL DEFAULT 0",
        "email_verify_token_hash": "TEXT",
        "email_verify_expires": "REAL",
        "password_reset_token_hash": "TEXT",
        "password_reset_expires": "REAL",
    }
    for name, definition in migrations.items():
        if name not in columns:
            con.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique ON users(email COLLATE NOCASE) WHERE email IS NOT NULL AND email != ''")
    return con

def _argon2_hash(password):
    from argon2 import PasswordHasher
    return PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2, hash_len=32, salt_len=16).hash(password).encode("utf-8")

def _verify_password(password, stored, scheme, salt):
    if not isinstance(password, str) or not 1 <= len(password) <= 128:
        return False
    if scheme == "argon2id":
        from argon2 import PasswordHasher
        from argon2.exceptions import VerifyMismatchError, VerificationError
        try:
            return PasswordHasher().verify(stored.decode("utf-8"), password)
        except (VerifyMismatchError, VerificationError, ValueError):
            return False
    return hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000), stored)

def _hash_password(password, salt=None):
    return _argon2_hash(password)

def _validate_password(password):
    if not 12 <= len(password) <= 128:
        raise ValueError("A jelszó legalább 12, legfeljebb 128 karakter legyen.")


def register(username, password):
    username = username.strip()
    if not 3 <= len(username) <= 32 or not all(c.isalnum() or c in "._-" for c in username):
        raise ValueError("A felhasználónév 3–32 karakter lehet (betű, szám, ., _, -).")
    _validate_password(password)
    salt = secrets.token_bytes(16)
    uid = uuid.uuid4().hex
    con = db()
    try:
        con.execute("INSERT INTO users(id,username,salt,password_hash,created,password_scheme) VALUES(?,?,?,?,?,?)", (uid, username, salt, _hash_password(password), time.time(), "argon2id"))
        con.commit()
    except sqlite3.IntegrityError:
        raise ValueError("Ez a felhasználónév már foglalt.")
    finally:
        con.close()
    return uid

def login(username, password):
    con = db()
    row = con.execute("SELECT * FROM users WHERE username=? AND active=1", (username.strip(),)).fetchone()
    con.close()
    if not row or not _verify_password(password, row["password_hash"], row["password_scheme"], row["salt"]):
        raise ValueError("Hibás felhasználónév vagy jelszó.")
    if row["password_scheme"] != "argon2id":
        salt = secrets.token_bytes(16)
        con = db()
        con.execute("UPDATE users SET salt=?,password_hash=?,password_scheme='argon2id' WHERE id=?",
                    (salt, _hash_password(password), row["id"]))
        con.commit(); con.close()
    return row["id"]

def new_session(user_id):
    token = secrets.token_urlsafe(36)
    con = db()
    con.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), user_id, time.time()+60*60*24*7))
    con.commit(); con.close()
    return token

def user_for_token(token):
    if not token: return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    con = db()
    row = con.execute("SELECT user_id FROM sessions WHERE token_hash=? AND expires>?", (digest,time.time())).fetchone()
    con.close()
    return row["user_id"] if row else None

def revoke(token):
    if token:
        con=db(); con.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),)); con.commit(); con.close()

def add_story(user_id, title, body, audio_filename=None):
    sid=uuid.uuid4().hex; con=db()
    con.execute("INSERT INTO stories VALUES(?,?,?,?,?,?)",(sid,user_id,title[:180],body,time.time(),audio_filename))
    con.commit(); con.close(); return sid

def list_stories(user_id):
    con=db(); rows=con.execute("SELECT id,title,body,created,audio_filename FROM stories WHERE user_id=? ORDER BY created DESC",(user_id,)).fetchall(); con.close()
    return [dict(r) for r in rows]

def get_story(user_id, story_id):
    con=db(); row=con.execute("SELECT * FROM stories WHERE id=? AND user_id=?",(story_id,user_id)).fetchone(); con.close()
    return dict(row) if row else None

def delete_story(user_id, story_id):
    con=db(); cur=con.execute("DELETE FROM stories WHERE id=? AND user_id=?",(story_id,user_id)); con.commit(); con.close(); return cur.rowcount > 0

def voice_path(user_id):
    folder=USERS_DIR/user_id
    folder.mkdir(parents=True,exist_ok=True)
    return folder/"voice.wav"

def add_audio(user_id, filename):
    if not filename or Path(filename).name != filename: return
    con=db(); con.execute("INSERT OR IGNORE INTO audio_files VALUES(?,?,?)",(user_id,filename,time.time())); con.commit(); con.close()

def owns_audio(user_id, filename):
    con=db(); row=con.execute("SELECT 1 FROM audio_files WHERE user_id=? AND filename=?",(user_id,filename)).fetchone(); con.close()
    return bool(row)


def list_characters(user_id):
    con=db(); rows=con.execute("SELECT id,name,description,personality,appearance,role,created,updated FROM characters WHERE user_id=? ORDER BY created",(user_id,)).fetchall(); con.close()
    return [dict(r) for r in rows]

def save_character(user_id, data, character_id=None):
    name=str(data.get("name","")).strip()
    if not 1 <= len(name) <= 50: raise ValueError("A karakter neve 1–50 karakter legyen.")
    fields=[str(data.get(k,"")).strip() for k in ("description","personality","appearance","role")]
    if any(len(v)>700 for v in fields): raise ValueError("Egy karaktermező legfeljebb 700 karakter lehet.")
    con=db(); now=time.time()
    if character_id:
        cur=con.execute("UPDATE characters SET name=?,description=?,personality=?,appearance=?,role=?,updated=? WHERE id=? AND user_id=?",(name,*fields,now,character_id,user_id))
        if not cur.rowcount: con.close(); raise KeyError("A karakter nem található.")
        cid=character_id
    else:
        count=con.execute("SELECT COUNT(*) FROM characters WHERE user_id=?",(user_id,)).fetchone()[0]
        if count>=5: con.close(); raise ValueError("Legfeljebb 5 karakter menthető.")
        cid=uuid.uuid4().hex
        con.execute("INSERT INTO characters VALUES(?,?,?,?,?,?,?,?,?)",(cid,user_id,name,*fields,now,now))
    con.commit(); con.close(); return cid

def delete_character(user_id, character_id):
    con=db(); cur=con.execute("DELETE FROM characters WHERE id=? AND user_id=?",(character_id,user_id)); con.commit(); con.close(); return cur.rowcount>0


def admin_list_users():
    con = db()
    rows = con.execute("""
        SELECT u.id, u.username, u.created, u.active,
          (SELECT COUNT(*) FROM stories s WHERE s.user_id=u.id) AS story_count,
          (SELECT COUNT(*) FROM characters c WHERE c.user_id=u.id) AS character_count,
          (SELECT COUNT(*) FROM audio_files a WHERE a.user_id=u.id) AS audio_count,
          (SELECT COUNT(*) FROM sessions x WHERE x.user_id=u.id AND x.expires>?) AS session_count
        FROM users u ORDER BY u.created DESC
    """, (time.time(),)).fetchall()
    con.close()
    return [dict(r) for r in rows]

def set_user_active(user_id, active):
    con = db()
    cur = con.execute("UPDATE users SET active=? WHERE id=?", (1 if active else 0, user_id))
    if not active:
        con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    con.commit()
    con.close()
    return cur.rowcount > 0

def revoke_user_sessions(user_id):
    con = db()
    exists = con.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone()
    if exists:
        con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
        con.commit()
    con.close()
    return bool(exists)

def delete_user(user_id):
    con = db()
    exists = con.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone()
    if not exists:
        con.close()
        return False
    audio_filenames = {
        row["filename"]
        for row in con.execute("SELECT filename FROM audio_files WHERE user_id=?", (user_id,)).fetchall()
        if row["filename"] and Path(row["filename"]).name == row["filename"]
    }
    con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM stories WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM characters WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM audio_files WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM users WHERE id=?", (user_id,))
    # Shared cache files remain while any other account still owns a reference.
    for filename in audio_filenames:
        referenced = con.execute(
            "SELECT 1 FROM audio_files WHERE filename=? LIMIT 1", (filename,)
        ).fetchone()
        if not referenced:
            (OUTPUT_DIR / filename).unlink(missing_ok=True)
    con.commit()
    con.close()
    import shutil
    shutil.rmtree(USERS_DIR / user_id, ignore_errors=True)
    return True


# Optional verified email and one-time account recovery tokens.
def _normalise_email(email):
    import re
    value = str(email or "").strip().lower()
    if not value:
        return None
    if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise ValueError("Érvényes e-mail-címet adj meg.")
    return value


def _new_one_time_token():
    token = secrets.token_urlsafe(32)
    return token, hashlib.sha256(token.encode("utf-8")).hexdigest()


def set_email(user_id, email):
    value = _normalise_email(email)
    if not value:
        raise ValueError("Az e-mail-cím nem lehet üres.")
    token, digest = _new_one_time_token()
    con = db()
    try:
        cur = con.execute(
            """UPDATE users SET email=?, email_verified=0,
               email_verify_token_hash=?, email_verify_expires=? WHERE id=?""",
            (value, digest, time.time() + 24 * 60 * 60, user_id),
        )
        con.commit()
        if not cur.rowcount:
            raise KeyError("A felhasználó nem található.")
    except sqlite3.IntegrityError as exc:
        raise ValueError("Ezt az e-mail-címet már egy másik fiók használja.") from exc
    finally:
        con.close()
    return value, token


def get_account_email(user_id):
    con = db()
    row = con.execute("SELECT email,email_verified FROM users WHERE id=?", (user_id,)).fetchone()
    con.close()
    return dict(row) if row else None


def verify_email(token):
    if not token or len(token) > 256:
        return False
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    con = db()
    row = con.execute(
        "SELECT id FROM users WHERE email_verify_token_hash=? AND email_verify_expires>?",
        (digest, time.time()),
    ).fetchone()
    if not row:
        con.close()
        return False
    con.execute(
        """UPDATE users SET email_verified=1,email_verify_token_hash=NULL,
           email_verify_expires=NULL WHERE id=?""",
        (row["id"],),
    )
    con.commit()
    con.close()
    return True


def create_password_reset(email):
    value = _normalise_email(email)
    if not value:
        return None
    token, digest = _new_one_time_token()
    con = db()
    row = con.execute(
        "SELECT id,email FROM users WHERE email=? COLLATE NOCASE AND email_verified=1 AND active=1",
        (value,),
    ).fetchone()
    if not row:
        con.close()
        return None
    con.execute(
        "UPDATE users SET password_reset_token_hash=?,password_reset_expires=? WHERE id=?",
        (digest, time.time() + 30 * 60, row["id"]),
    )
    con.commit()
    con.close()
    return row["email"], token


def reset_password(token, password):
    _validate_password(password)
    if not token or len(token) > 256:
        return False
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    salt = secrets.token_bytes(16)
    password_hash = _hash_password(password)
    con = db()
    row = con.execute(
        "SELECT id FROM users WHERE password_reset_token_hash=? AND password_reset_expires>?",
        (digest, time.time()),
    ).fetchone()
    if not row:
        con.close()
        return False
    user_id = row["id"]
    con.execute(
        """UPDATE users SET salt=?,password_hash=?,password_scheme='argon2id',password_reset_token_hash=NULL,
           password_reset_expires=NULL WHERE id=?""",
        (salt, password_hash, user_id),
    )
    con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    con.commit()
    con.close()
    return True


def provision_admin(email, password):
    address = _normalise_email(email)
    if not address: raise ValueError("Érvényes adminisztrátori e-mail-cím szükséges.")
    _validate_password(password)
    digest = _hash_password(password)
    con = db()
    existing = con.execute("SELECT id FROM admin_accounts WHERE email=? COLLATE NOCASE", (address,)).fetchone()
    if existing:
        con.execute("UPDATE admin_accounts SET password_hash=?,password_scheme='argon2id',active=1 WHERE id=?", (digest, existing["id"]))
        con.execute("DELETE FROM admin_sessions WHERE admin_id=?", (existing["id"],))
        admin_id = existing["id"]
    else:
        admin_id = uuid.uuid4().hex
        con.execute("INSERT INTO admin_accounts(id,email,password_hash,password_scheme,created,active) VALUES(?,?,?,'argon2id',?,1)", (admin_id, address, digest, time.time()))
    con.commit(); con.close()
    return admin_id

def admin_login(email, password):
    con = db()
    row = con.execute("SELECT * FROM admin_accounts WHERE email=? COLLATE NOCASE AND active=1", (str(email or "").strip(),)).fetchone()
    con.close()
    if not row or not _verify_password(password, row["password_hash"], row["password_scheme"], b""):
        raise ValueError("Érvénytelen adminisztrátori e-mail-cím vagy jelszó.")
    token = secrets.token_urlsafe(48)
    con = db()
    con.execute("INSERT INTO admin_sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), row["id"], time.time()+60*60*8))
    con.commit(); con.close()
    return token

def admin_for_token(token):
    if not token: return None
    con = db()
    row = con.execute("""SELECT a.id,a.email FROM admin_sessions s JOIN admin_accounts a ON a.id=s.admin_id WHERE s.token_hash=? AND s.expires>? AND a.active=1""", (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
    con.close()
    return dict(row) if row else None

def revoke_admin_session(token):
    if token:
        con=db()
        con.execute("DELETE FROM admin_sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))
        con.commit(); con.close()
