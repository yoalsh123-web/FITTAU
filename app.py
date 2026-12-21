"""
FITTAU - Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
All routes are in this file, grouped by user type (see ROADMAP.md).
"""
import os

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template

load_dotenv()  # read DB settings and SECRET_KEY from the .env file

import db  # noqa: E402  (after load_dotenv, so db.py sees the settings)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-secret")  # needed for session
app.teardown_appcontext(db.close_db)


# ======================= general =======================

@app.route("/")
def index():
    stats = db.query_one(
        "SELECT (SELECT COUNT(*) FROM trainee)  AS trainees, "
        "       (SELECT COUNT(*) FROM training) AS trainings"
    )
    return render_template("index.html", stats=stats)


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
