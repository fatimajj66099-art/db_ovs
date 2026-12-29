import hashlib, secrets, sqlite3
from contextlib import contextmanager
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
DB = ROOT / "voting.db"
sha = lambda s: hashlib.sha256(s.encode()).hexdigest()

@contextmanager
def connect():
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)
    c.create_function("sha256", 1, sha)
    c.execute("PRAGMA foreign_keys = ON")
    try:
        yield c
    finally:
        c.close()

def query(sql, params=()):
    with connect() as c:
        cur = c.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])

def execute(sql, params=()):
    with connect() as c:
        c.execute(sql, params)

def audit(event, detail):
    execute("INSERT INTO audit_log(event,detail) VALUES(?,?)", (event, detail))

def friendly(e):
    m = str(e)
    for key, text in {"UNIQUE": "Duplicate rejected (for ballots: you already voted).",
                      "CHECK": "A value or date range breaks a rule.",
                      "FOREIGN KEY": "A referenced record does not exist or does not match."}.items():
        if key in m:
            return f"{text} [{m}]"
    return m

def init(reset=False):
    if reset:
        DB.unlink(missing_ok=True)
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='voters'").fetchone():
            c.execute("ROLLBACK")
            return
        # Run statement by statement so the whole build is one transaction.
        for name in ("schema.sql", "programmability.sql", "seed.sql"):
            buf = ""
            for line in (ROOT / name).read_text().splitlines(True):
                buf += line
                if sqlite3.complete_statement(buf):
                    c.execute(buf)
                    buf = ""
        c.execute("COMMIT")

def login(voter_no, password):
    with connect() as c:
        row = c.execute("SELECT id,salt,password_hash,is_verified,is_eligible FROM voters WHERE voter_no=?",
                        (voter_no,)).fetchone()
    if row and secrets.compare_digest(sha(row[1] + password), row[2]):
        if row[3] and row[4]:
            return row[0]
        audit("LOGIN_BLOCKED", voter_no)
        raise ValueError("Account is unverified or ineligible.")
    audit("LOGIN_FAILED", voter_no)
    raise ValueError("Wrong voter number or password.")

def cast_ballot(voter_id, election_id, choices):
    """choices = {position_id: [candidate_id, ...]}. All rows commit or none do."""
    token = secrets.token_hex(16)
    with connect() as c:
        try:
            c.execute("BEGIN IMMEDIATE")  # take the write lock first: no race
            needed = {r[0] for r in c.execute("SELECT id FROM positions WHERE election_id=?", (election_id,))}
            if set(choices) != needed or not all(choices.values()):
                raise ValueError("Make a choice for every position.")
            for pid, cands in choices.items():
                rid = c.execute("INSERT INTO ballot_receipts(election_id,position_id,voter_id,receipt_hash) "
                                "VALUES(?,?,?,?)", (election_id, pid, voter_id, sha(token))).lastrowid
                c.executemany("INSERT INTO votes(receipt_id,election_id,position_id,candidate_id) VALUES(?,?,?,?)",
                              [(rid, election_id, pid, x) for x in cands])
            c.execute("COMMIT")
        except Exception as e:
            if c.in_transaction:
                c.execute("ROLLBACK")
            audit("VOTE_REJECTED", f"voter={voter_id} election={election_id}: {e}")
            raise
    return token
