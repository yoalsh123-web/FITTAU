"""
Database helpers - the only file that talks to MySQL.

One connection is opened per request (kept on flask.g) and closed at its end.
All values are passed as parameters (%s), never glued into the SQL text.
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import mysql.connector
from flask import g


def israel_offset():
    """Return the current time difference between Israel and UTC, "+02:00" in winter and "+03:00" in summer."""
    return datetime.now(ZoneInfo("Asia/Jerusalem")).isoformat()[-6:]


def get_db():
    """Return the connection of the current request, and open it on first use."""
    if "db" not in g:
        g.db = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            port=int(os.getenv("DB_PORT") or 3306),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME"),
            time_zone=israel_offset(),  # NOW() and CURDATE() return Israel time on any server
        )
    return g.db


def close_db(exception=None):
    """Close the connection. Changes that were not committed are discarded."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query_one(sql, params=()):
    """Run a SELECT and return the first row as a dict, or None."""
    cur = get_db().cursor(dictionary=True, buffered=True)
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.close()
    return row


def query_all(sql, params=()):
    """Run a SELECT and return all the rows as a list of dicts."""
    cur = get_db().cursor(dictionary=True)
    cur.execute(sql, params)
    all_rows = cur.fetchall()
    cur.close()
    return all_rows


def execute(sql, params=()):
    """Run one INSERT / UPDATE / DELETE, save it, and return the number of rows changed."""
    return execute_all([(sql, params)])


def execute_all(statements):
    """
    Run several (sql, params) changes as one unit: all of them are saved, or none.
    Returns the total number of rows changed.
    """
    conn = get_db()
    cur = conn.cursor()
    changed = 0
    try:
        for sql, params in statements:
            cur.execute(sql, params)
            changed += cur.rowcount
        conn.commit()
    except mysql.connector.Error:
        conn.rollback()
        raise
    finally:
        cur.close()
    return changed
