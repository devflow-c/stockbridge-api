"""Inventory journal. A receipt and its stock change commit together."""
import re
import sqlite3
from contextlib import closing

OPENING = {"FILTER": 12, "VALVE": 8, "SEAL": 20}


def setup(path):
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS stock(
                sku TEXT PRIMARY KEY, units INTEGER NOT NULL CHECK(units >= 0));
            CREATE TABLE IF NOT EXISTS journal(
                seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL,
                sku TEXT NOT NULL, delta INTEGER NOT NULL,
                balance INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        db.executemany("INSERT OR IGNORE INTO stock VALUES (?,?)", OPENING.items())


def apply(path, event):
    if not isinstance(event, dict) or set(event) != {"id", "sku", "delta"}:
        return 400, {"error": "Expected id, sku and delta"}
    key, sku, delta = (event[k] for k in ("id", "sku", "delta"))
    if not all(isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,64}", s)
               for s in (key, sku)):
        return 422, {"error": "Invalid id or sku"}
    if type(delta) is not int or not 1 <= abs(delta) <= 100000:
        return 422, {"error": "Expected a nonzero signed integer up to 100000 units"}
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT sku,delta,balance,seq FROM journal WHERE id=?", (key,)).fetchone()
        if row:
            if row[:2] != (sku, delta):
                return 409, {"error": "Event id reused with different data"}
            return 200, {"status": "replayed", "balance_after_event": row[2], "seq": row[3]}
        current = db.execute("SELECT units FROM stock WHERE sku=?", (sku,)).fetchone()
        if not current:
            return 422, {"error": "Unknown SKU"}
        balance = current[0] + delta
        if balance < 0:
            return 409, {"error": "Insufficient inventory"}
        db.execute("UPDATE stock SET units=? WHERE sku=?", (balance, sku))
        seq = db.execute("INSERT INTO journal(id,sku,delta,balance) VALUES(?,?,?,?)",
                         (key, sku, delta, balance)).lastrowid
        return 201, {"status": "applied", "balance_after_event": balance, "seq": seq}


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        return dict(db.execute("SELECT sku,units FROM stock ORDER BY sku"))


def events(path, after=0):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT * FROM journal WHERE seq>? ORDER BY seq LIMIT 100", (after,))]
