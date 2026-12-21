"""
db.py - the only file in FITTAU that talks to MySQL.

The rest of the app calls three functions: query_all, query_one, execute.
Pages never open connections or cursors themselves (Facade pattern):
if the connection details change, only this file changes.
"""
import os

import mysql.connector
from flask import g


def get_db():
    """Return the connection of the current request. Open it on first use."""
    if "db" not in g:
        g.db = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "fittau"),
        )
    return g.db


def close_db(exception=None):
    """Close the connection at the end of the request (teardown_appcontext)."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query_all(sql, params=()):
    """SELECT -> list of rows. Each row is a dict: row["first_name"]."""
    cur = get_db().cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        cur.close()


def query_one(sql, params=()):
    """SELECT -> the first row as a dict, or None if there is no row."""
    cur = get_db().cursor(dictionary=True, buffered=True)
    try:
        cur.execute(sql, params)
        return cur.fetchone()
    finally:
        cur.close()


def execute(sql, params=()):
    """INSERT / UPDATE / DELETE, then commit.
    Returns lastrowid after INSERT with AUTO_INCREMENT, otherwise rowcount."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid or cur.rowcount
    except mysql.connector.Error:
        conn.rollback()
        raise
    finally:
        cur.close()
