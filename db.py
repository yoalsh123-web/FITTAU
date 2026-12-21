"""
Database access layer for FITTAU.

All SQL in the project goes through the three helpers below, so every page
uses the same connection settings and the same error handling.

Usage examples:
    rows = query_all("SELECT * FROM plan")
    row  = query_one("SELECT * FROM trainee WHERE trainee_id = %s", (tid,))
    execute("UPDATE trainee SET approved = TRUE WHERE trainee_id = %s", (tid,))

Always pass values as parameters (%s), never glue them into the SQL string.
This protects against SQL injection.
"""
import os

import pymysql
from flask import g


def get_db():
    """Return one connection per HTTP request (stored on flask.g)."""
    if "db" not in g:
        g.db = pymysql.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "fittau"),
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,  # rows come back as dicts
            autocommit=False,
        )
    return g.db


def close_db(exception=None):
    """Close the connection at the end of the request (registered in app.py)."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query_all(sql, params=None):
    """Run a SELECT and return a list of rows (each row is a dict)."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def query_one(sql, params=None):
    """Run a SELECT and return the first row, or None if there are no rows."""
    with get_db().cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(sql, params=None):
    """Run INSERT / UPDATE / DELETE, commit, and return the number of rows changed."""
    db = get_db()
    try:
        with db.cursor() as cur:
            affected = cur.execute(sql, params)
        db.commit()
        return affected
    except Exception:
        db.rollback()
        raise
