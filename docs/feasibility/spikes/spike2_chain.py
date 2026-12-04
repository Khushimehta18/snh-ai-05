"""Spike 2 (throwaway): SQLite append-only hash chain and tamper detection."""
import hashlib, json, sqlite3

def new_db():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE audit(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL)")
    # append-only enforced in the database, not only in code
    db.execute("CREATE TRIGGER no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'append-only'); END")
    db.execute("CREATE TRIGGER no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'append-only'); END")
    return db

def h(prev, payload):
    return hashlib.sha256((prev + payload).encode()).hexdigest()

def append(db, obj):
    row = db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
    prev = row[0] if row else "0" * 64
    p = json.dumps(obj, sort_keys=True)
    db.execute("INSERT INTO audit(payload,prev,hash) VALUES(?,?,?)", (p, prev, h(prev, p)))

def verify(db):
    prev = "0" * 64
    expected = 1
    for seq, payload, pv, hh in db.execute("SELECT seq,payload,prev,hash FROM audit ORDER BY seq"):
        if seq != expected or pv != prev or hh != h(pv, payload):
            return False, seq
        prev, expected = hh, expected + 1
    return True, None

def build():
    db = new_db()
    for i in range(5):
        append(db, {"stage": f"s{i}", "v": i})
    return db

db = build()
print("intact:", verify(db))
assert verify(db)[0]

def raw(db, sql):
    # bypass triggers the way an attacker with file access would
    db.execute("DROP TRIGGER no_update"); db.execute("DROP TRIGGER no_delete"); db.execute(sql)

for name, sql in [
    ("tampered payload", "UPDATE audit SET payload='{\"stage\":\"s2\",\"v\":99}' WHERE seq=3"),
    ("deleted middle row", "DELETE FROM audit WHERE seq=3"),
    ("reordered rows", "UPDATE audit SET seq=99 WHERE seq=2"),
]:
    d = build(); raw(d, sql)
    r = verify(d); print(name, "->", r); assert not r[0]

# truncation of the tail is NOT detectable by a plain chain
d = build(); raw(d, "DELETE FROM audit WHERE seq=5")
print("tail truncation ->", verify(d), "(known limit: needs an externally stored head hash)")

# triggers block normal edits
d = build()
try:
    d.execute("UPDATE audit SET payload='x' WHERE seq=1"); print("update allowed (unexpected)")
except sqlite3.DatabaseError as e:
    print("normal update blocked:", e)
print("SPIKE2 PASS")
