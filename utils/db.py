"""Thin PyMySQL wrapper. Every query is parameterised (%s placeholders)."""
from contextlib import contextmanager

import pymysql
import pymysql.cursors
from flask import current_app, g


def connect(cfg=None):
    """Open a raw connection (also used by seed.py outside a request)."""
    if cfg is None:
        cfg = current_app.config
    return pymysql.connect(
        host=cfg["DB_HOST"],
        port=cfg["DB_PORT"],
        user=cfg["DB_USER"],
        password=cfg["DB_PASSWORD"],
        database=cfg["DB_NAME"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def get_db():
    if "db" not in g:
        g.db = connect()
    else:
        g.db.ping(reconnect=True)
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query_all(sql, params=()):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()
    conn.commit()  # end the read snapshot so later reads see fresh data
    return rows


def query_one(sql, params=()):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    conn.commit()
    return row


def execute(sql, params=()):
    """INSERT / UPDATE / DELETE. Returns (last_insert_id, rowcount)."""
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            result = (cur.lastrowid, cur.rowcount)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise


@contextmanager
def transaction():
    """Group several statements into one atomic unit."""
    conn = get_db()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
