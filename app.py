"""
FITTAU - Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
All routes are in this file, grouped by user type (see ROADMAP.md).
"""
import os
from datetime import date

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()  # read DB settings and SECRET_KEY from the .env file

import db

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-secret")  # needed for session
app.teardown_appcontext(db.close_db)


# ======================= access control =======================

@app.before_request
def check_access():
    """
    Runs before every route. The start of the address decides who may enter:
    /manager/... is for managers only, /trainee/... is for trainees only.
    """
    role = session.get("role")
    for area in ("manager", "trainee"):
        if request.path.startswith(f"/{area}/") and role != area:
            if role is None:
                flash("Please log in first.", "warning")
                return redirect(url_for("login"))
            return render_template("error.html", message="You do not have access to this page."), 403


# ======================= general =======================

@app.route("/")
def index():
    return render_template("index.html")


# ======================= login / register =======================

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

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


# Text fields of the registration form: (name of field and column, label, max length of column)
REGISTER_FIELDS = [
    ("trainee_id", "ID number", 9),
    ("first_name", "First name", 30),
    ("last_name", "Last name", 30),
    ("phone", "Phone", 15),
    ("birth_date", "Birth date", 10),
    ("email", "Email", 100),
    ("city", "City", 40),
    ("street", "Street", 60),
    ("house_number", "House number", 10),
]


def find_register_errors(form, password):
    """Check the registration form and return a list of messages (empty = valid)."""
    errors = []
    for name, label, max_length in REGISTER_FIELDS:
        if not form[name]:
            errors.append(f"{label} is required.")
        elif len(form[name]) > max_length:
            errors.append(f"{label} can have up to {max_length} characters.")
    if not password:
        errors.append("Password is required.")
    if errors:
        return errors

    if not (form["trainee_id"].isascii() and form["trainee_id"].isdigit() and len(form["trainee_id"]) == 9):
        errors.append("ID number must have exactly 9 digits.")
    phone_digits = form["phone"].replace("-", "")
    if not (phone_digits.isascii() and phone_digits.isdigit()):
        errors.append("Phone can contain only digits and dashes.")
    if "@" not in form["email"]:
        errors.append("Email is not valid.")
    try:
        if date.fromisoformat(form["birth_date"]) >= date.today():
            errors.append("Birth date must be in the past.")
    except ValueError:
        errors.append("Birth date is not valid.")

    # A user is a trainee or a manager, never both, so look in the two tables
    if db.query_one("""SELECT trainee_id AS id FROM trainee WHERE trainee_id = %s
                       UNION
                       SELECT manager_id FROM manager WHERE manager_id = %s""",
                    (form["trainee_id"], form["trainee_id"])):
        errors.append("This ID number is already registered.")
    if db.query_one("""SELECT email FROM trainee WHERE email = %s
                       UNION
                       SELECT email FROM manager WHERE email = %s""",
                    (form["email"], form["email"])):
        errors.append("This email is already registered.")
    return errors


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        form = {name: request.form.get(name, "").strip() for name, label, max_length in REGISTER_FIELDS}
        form["signed_health"] = "signed_health" in request.form  # an unchecked box is not sent at all
        password = request.form.get("password", "")

        errors = find_register_errors(form, password)
        if errors:
            return render_template("register.html", form=form, errors=errors)

        # approved is not in the list: its default is FALSE until a manager approves
        db.execute("""INSERT INTO trainee (trainee_id, first_name, last_name, phone, birth_date, email,
                                           password, registration_date, signed_health, city, street, house_number)
                      VALUES (%s, %s, %s, %s, %s, %s, %s, CURDATE(), %s, %s, %s, %s)""",
                   (form["trainee_id"], form["first_name"], form["last_name"], form["phone"],
                    form["birth_date"], form["email"], generate_password_hash(password),
                    form["signed_health"], form["city"], form["street"], form["house_number"]))
        flash("Registration completed. You can log in after a manager approves your account.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form={}, errors=[])


# ======================= trainee =======================


# ======================= manager =======================

@app.route("/manager/approve", methods=["GET", "POST"])
def approve_users():
    """List the trainees that wait for approval, and approve one of them."""
    if request.method == "POST":
        changed = db.execute("UPDATE trainee SET approved = TRUE WHERE trainee_id = %s AND approved = FALSE",
                             (request.form.get("trainee_id"),))
        if changed:
            flash("The user was approved.", "success")
        else:
            flash("This user is not waiting for approval.", "warning")
        return redirect(url_for("approve_users"))

    waiting = db.query_all("""SELECT trainee_id, first_name, last_name, phone, email,
                                     registration_date, signed_health
                              FROM trainee
                              WHERE approved = FALSE
                              ORDER BY registration_date, trainee_id""")
    return render_template("manager_approve.html", waiting=waiting)


# ======================= errors =======================

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="Page not found"), 404


@app.errorhandler(mysql.connector.Error)
def db_error(e):
    app.logger.error("Database error: %s", e)  # the details go to the log, not to the user
    return render_template("error.html", message="The action could not be completed. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=True)
