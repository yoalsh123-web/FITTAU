"""
FITTAU - Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
All routes are in this file, grouped by user type (see ROADMAP.md).
"""
import os

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import check_password_hash

load_dotenv()  # read DB settings and SECRET_KEY from the .env file

import db

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-secret")  # needed for session
app.teardown_appcontext(db.close_db)

# ======================= general =======================

@app.route("/")
def index():
    return render_template("index.html")


# ======================= login / register (steps 1-2) =======================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        manager = db.query_one("SELECT * FROM manager WHERE email = %s", (email,))
        if manager and check_password_hash(manager["password"], password):
            session["user_id"] = manager["manager_id"]
            session["role"] = "manager"
            session["name"] = manager["first_name"]
            return redirect(url_for("index"))
        trainee = db.query_one("SELECT * FROM trainee WHERE email = %s", (email,))
        if trainee and check_password_hash(trainee["password"], password):
            if not trainee["approved"]:
                return render_template("login.html",
                                       error="Your account is waiting for manager approval. Please try again later.")
            session["user_id"] = trainee["trainee_id"]
            session["role"] = "trainee"
            session["name"] = trainee["first_name"]
            return redirect(url_for("index"))
        return render_template("login.html", error="Wrong email or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        return "POST received"
    return render_template("register.html")
# ======================= trainee (steps 3-7) =======================


# ======================= manager (steps 8-15) =======================


# ======================= errors =======================

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="Page not found"), 404


@app.errorhandler(mysql.connector.Error)
def db_error(e):
    return render_template("error.html", message=f"Database error: {e.msg}"), 500


if __name__ == "__main__":
    app.run(debug=True)
