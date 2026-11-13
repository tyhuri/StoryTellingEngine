import sqlite3, secrets, hashlib, hmac, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "guest_accounts.sqlite3"
USERS_DIR = ROOT / "data" / "guest_users"
USERS_DIR.mkdir(parents=True, exist_ok=True)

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
    return con

def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)

def register(username, password):
    username = username.strip()
    if not 3 <= len(username) <= 32 or not all(c.isalnum() or c in "._-" for c in username):
        raise ValueError("A felhasználónév 3–32 karakter lehet (betű, szám, ., _, -).")
    if len(password) < 10 or len(password) > 128:
        raise ValueError("A jelszó legalább 10, legfeljebb 128 karakter legyen.")
    salt = secrets.token_bytes(16)
    uid = uuid.uuid4().hex
    con = db()
    try:
        con.execute("INSERT INTO users(id,username,salt,password_hash,created) VALUES(?,?,?,?,?)", (uid, username, salt, _hash_password(password, salt), time.time()))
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
    if not row or not hmac.compare_digest(_hash_password(password, row["salt"]), row["password_hash"]):
        raise ValueError("Hibás felhasználónév vagy jelszó.")
    return row["id"]

def new_session(user_id):
    token = secrets.token_urlsafe(36)
    con = db()
    con.execute("INSERT INTO sessions VALUES(?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), user_id, time.time()+60*60*24*30))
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
    con.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM stories WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM characters WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM audio_files WHERE user_id=?", (user_id,))
    con.execute("DELETE FROM users WHERE id=?", (user_id,))
    con.commit()
    con.close()
    import shutil
    shutil.rmtree(USERS_DIR / user_id, ignore_errors=True)
    return True

[executed on device: DESKTOP-8R8F2QC (2f3a2701-f849-4861-bbe4-270bdf22fdda)]