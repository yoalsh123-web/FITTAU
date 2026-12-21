"""
Login, logout and registration of new trainees.

Requirement (guidelines, part B): "ממשק התחברות ורישום משתמשים: רישום משתמש חדש,
התחברות של משתמש קיים, הצגת הודעה מתאימה למשתמש שרישומו עדיין ממתין לאישור מנהל".

Schema decision from part A: there is no shared "user" table. Trainees and
managers live in two separate tables, so login must search both.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from db import query_one

auth_bp = Blueprint("auth", __name__)


# ---------------------------------------------------------------------------
# STEP 1 - YOUR TASK: write the two SQL queries below (see ROADMAP.md, step 1).
# Use %s as a placeholder for the email. Do not put the email inside the string.
# ---------------------------------------------------------------------------
SQL_FIND_MANAGER = """
    -- TODO: find the manager row whose email equals the given email
"""

SQL_FIND_TRAINEE = """
    -- TODO: find the trainee row whose email equals the given email
"""


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("auth/login.html")

    email = request.form["email"].strip().lower()
    password = request.form["password"]

    # 1) Is this a manager?
    manager = query_one(SQL_FIND_MANAGER, (email,))
    if manager and check_password_hash(manager["password"], password):
        session.clear()
        session["user_id"] = manager["manager_id"]
        session["role"] = "manager"
        session["name"] = manager["first_name"]
        return redirect(url_for("index"))

    # 2) Otherwise, is this a trainee?
    trainee = query_one(SQL_FIND_TRAINEE, (email,))
    if trainee and check_password_hash(trainee["password"], password):
        if not trainee["approved"]:
            # Requirement: a clear message for a user still waiting for approval
            flash("ההרשמה שלך התקבלה וממתינה לאישור מנהל.", "warning")
            return redirect(url_for("auth.login"))
        session.clear()
        session["user_id"] = trainee["trainee_id"]
        session["role"] = "trainee"
        session["name"] = trainee["first_name"]
        return redirect(url_for("index"))

    # Same message for "no such email" and "wrong password", on purpose:
    # it does not reveal which emails exist in the system.
    flash("אימייל או סיסמה שגויים.", "danger")
    return redirect(url_for("auth.login"))


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))
