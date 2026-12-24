"""Demo offers persist across browser sessions on a single host, until the host resets."""

from __future__ import annotations

import os
import secrets
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

DB = Path(
    os.environ.get(
        "SMART_BATCH_DB", Path(tempfile.gettempdir()) / "smart-batch-v1.sqlite"
    )
)


@contextmanager
def database():
    con = sqlite3.connect(DB, timeout=6)
    con.row_factory = sqlite3.Row
    try:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS offers (
                id TEXT PRIMARY KEY, owner TEXT, revision TEXT UNIQUE, item TEXT,
                pack INTEGER, price INTEGER, available INTEGER CHECK(available >= 0),
                pickup TEXT, cutoff INTEGER, stopped INTEGER DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS orders (
                token TEXT PRIMARY KEY, offer TEXT, qty INTEGER, total INTEGER
            );
        """)
        with con:
            yield con
    finally:
        con.close()


def publish(owner, revision, item, pack, price, qty, pickup, cutoff):
    """Retrying an approved revision returns the same public offer."""
    if (
        not item.strip()
        or not pickup.strip()
        or min(pack, price, qty) <= 0
        or cutoff <= time.time()
    ):
        raise ValueError("Check stock, product, pickup, price and cutoff.")
    with database() as con:
        con.execute("BEGIN IMMEDIATE")
        existing = con.execute(
            "SELECT id FROM offers WHERE owner=? AND revision=?", (owner, revision)
        ).fetchone()
        if existing:
            return existing[0]
        if con.execute(
            "SELECT 1 FROM offers WHERE owner=? AND stopped=0 AND available>0 AND cutoff>?",
            (owner, time.time()),
        ).fetchone():
            raise ValueError("Stop the previous batch before publishing a fresh one.")
        oid = secrets.token_urlsafe(15)
        con.execute(
            "INSERT INTO offers VALUES (?,?,?,?,?,?,?,?,?,0)",
            (oid, owner, revision, item, pack, price, qty, pickup, cutoff),
        )
        return oid


def read(oid):
    with database() as con:
        row = con.execute(
            "SELECT id,item,pack,price,available,pickup,cutoff,stopped FROM offers WHERE id=?",
            (oid,),
        ).fetchone()
        return dict(row) if row else None


def state(offer):
    if offer["stopped"]:
        return "Sales stopped"
    if time.time() >= offer["cutoff"]:
        return "Expired"
    return "Available" if offer["available"] else "Sold out"


def stop(owner, oid):
    with database() as con:
        return con.execute(
            "UPDATE offers SET stopped=1 WHERE id=? AND owner=?", (oid, owner)
        ).rowcount


def order(oid, qty, token):
    """Reserve once. A stale buyer can never spend the last box twice."""
    if type(qty) is not int or qty < 1:
        raise ValueError("Select a positive number of boxes.")
    with database() as con:
        con.execute("BEGIN IMMEDIATE")
        old = con.execute(
            "SELECT offer,qty,total FROM orders WHERE token=?", (token,)
        ).fetchone()
        if old:
            if (old["offer"], old["qty"]) != (oid, qty):
                raise ValueError("Refresh the listing before ordering again.")
            return old["total"]
        changed = con.execute(
            """UPDATE offers SET available=available-? WHERE id=?
                      AND available>=? AND cutoff>? AND stopped=0""",
            (qty, oid, qty, time.time()),
        )
        if not changed.rowcount:
            raise ValueError(
                "Availability changed. Refresh the listing to check remaining stock."
            )
        total = (
            qty
            * con.execute("SELECT price FROM offers WHERE id=?", (oid,)).fetchone()[0]
        )
        con.execute("INSERT INTO orders VALUES (?,?,?,?)", (token, oid, qty, total))
        return total
