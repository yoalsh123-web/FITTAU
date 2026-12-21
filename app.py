"""
FITTAU - Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
All routes are in this file, grouped by user type (see ROADMAP.md).
"""
import os

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session

load_dotenv()  # read DB settings and SECRET_KEY from the .env file

# TODO: import db  (after load_dotenv, once we write db.py together)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-secret")  # needed for session
# TODO: close the DB connection at the end of every request (teardown_appcontext)


# ======================= general =======================

@app.route("/")
def index():
    return render_template("index.html")


# ======================= login / register (steps 1-2) =======================
# TODO: your routes go here


# ======================= trainee (steps 3-7) =======================


# ======================= manager (steps 8-15) =======================


# ======================= errors =======================

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="הדף לא נמצא"), 404


@app.errorhandler(mysql.connector.Error)
def db_error(e):
    return render_template("error.html", message=f"שגיאת בסיס נתונים: {e.msg}"), 500


if __name__ == "__main__":
    app.run(debug=True)
