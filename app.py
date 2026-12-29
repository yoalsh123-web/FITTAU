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

# Fixed rules of the studio
TRAINING_MINUTES = 60        # every training takes one hour
REGULAR_CAPACITY = 20        # a special training has its own max_participants
WINDOW_DAYS = 14             # registration window
MAX_REGULAR_PER_WEEK = 3     # active registrations, Sunday to Saturday
FREE_SPECIAL_PER_MONTH = 2   # active free registrations, by the month of the training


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

def get_subscription(trainee_id):
    """
    Return the subscription of a trainee: status, signed_health, period and all the periods.
    Status is one of: Active, Not signed, Future, Expired, None.
    The last day of a period is start_date + duration_months - 1 day. It is calculated, not stored.
    """
    trainee = db.query_one("SELECT signed_health FROM trainee WHERE trainee_id = %s", (trainee_id,))
    periods = db.query_all("""
        SELECT p.plan_name, p.purchase_time, p.start_date, p.amount_paid,
               DATE_ADD(p.start_date, INTERVAL pl.duration_months MONTH) - INTERVAL 1 DAY AS end_date,
               CASE
                 WHEN p.start_date > CURDATE() THEN 'Future'
                 WHEN CURDATE() < DATE_ADD(p.start_date, INTERVAL pl.duration_months MONTH) THEN 'Current'
                 ELSE 'Ended'
               END AS period_status
        FROM purchase p
        JOIN plan pl ON pl.plan_name = p.plan_name
        WHERE p.trainee_id = %s
        ORDER BY p.start_date""", (trainee_id,))
    current = [p for p in periods if p["period_status"] == "Current"]
    future = [p for p in periods if p["period_status"] == "Future"]

    if current:
        # A paid period is valid only together with a signed health declaration
        status = "Active" if trainee["signed_health"] else "Not signed"
        period = current[0]
    elif future:
        status, period = "Future", future[0]
    elif periods:
        status, period = "Expired", periods[-1]
    else:
        status, period = "None", None
    return {"status": status, "period": period, "periods": periods, "signed_health": trainee["signed_health"]}


@app.route("/trainee/subscription")
def my_subscription():
    return render_template("trainee_subscription.html", sub=get_subscription(session["user_id"]))


@app.route("/trainee/health", methods=["POST"])
def sign_health():
    db.execute("UPDATE trainee SET signed_health = TRUE WHERE trainee_id = %s", (session["user_id"],))
    flash("The health declaration was signed.", "success")
    return redirect(url_for("my_subscription"))


@app.route("/trainee/buy", methods=["GET", "POST"])
def buy_subscription():
    """Show the plans with their dates and prices, and buy one of them."""
    trainee = db.query_one("SELECT approved FROM trainee WHERE trainee_id = %s", (session["user_id"],))
    if not trainee["approved"]:
        flash("Only an approved trainee can buy a subscription.", "danger")
        return redirect(url_for("my_subscription"))

    # A new period starts today, or on the day after the last period that was bought.
    last = db.query_one("""
        SELECT GREATEST(CURDATE(), IFNULL(MAX(DATE_ADD(p.start_date, INTERVAL pl.duration_months MONTH)), CURDATE()))
                   AS start_date,
               IFNULL(MAX(p.purchase_no), 0) + 1 AS purchase_no
        FROM purchase p
        JOIN plan pl ON pl.plan_name = p.plan_name
        WHERE p.trainee_id = %s""", (session["user_id"],))

    if request.method == "POST":
        plan = db.query_one("SELECT plan_name, price FROM plan WHERE plan_name = %s", (request.form.get("plan_name"),))
        if plan is None:
            flash("Please choose a plan.", "danger")
            return redirect(url_for("buy_subscription"))
        # amount_paid keeps the price of today, so a later price change does not affect it
        db.execute("""INSERT INTO purchase (trainee_id, purchase_no, purchase_time, start_date, amount_paid, plan_name)
                      VALUES (%s, %s, NOW(), %s, %s, %s)""",
                   (session["user_id"], last["purchase_no"], last["start_date"], plan["price"], plan["plan_name"]))
        flash(f"You bought the {plan['plan_name']} subscription.", "success")
        return redirect(url_for("my_subscription"))

    plans = db.query_all("""
        SELECT plan_name, price, duration_months, CAST(%s AS DATE) AS start_date,
               DATE_ADD(CAST(%s AS DATE), INTERVAL duration_months MONTH) - INTERVAL 1 DAY AS end_date
        FROM plan
        ORDER BY duration_months""", (last["start_date"], last["start_date"]))
    return render_template("trainee_buy.html", plans=plans)


# ----- schedule and registrations -----

# Every training with its times, coach, capacity and number of free places.
# Only active registrations are counted, and LEFT JOIN keeps trainings that nobody registered to.
TRAINING_SELECT = f"""
    SELECT t.training_id, t.training_date, t.type_name, st.difficulty, st.price,
           TIME_FORMAT(t.start_time, '%H:%i') AS start_time,
           TIME_FORMAT(t.start_time + INTERVAL {TRAINING_MINUTES} MINUTE, '%H:%i') AS end_time,
           CONCAT(c.first_name, ' ', c.last_name) AS coach_name,
           GREATEST(IFNULL(st.max_participants, {REGULAR_CAPACITY}) - COUNT(r.trainee_id), 0) AS free_places,
           TIMESTAMP(t.training_date, t.start_time) <= NOW() AS started,
           TIMESTAMP(t.training_date, t.start_time) <= NOW() + INTERVAL {WINDOW_DAYS} DAY AS in_window
    FROM training t
    JOIN coach c ON c.coach_id = t.coach_id
    LEFT JOIN special_type st ON st.type_name = t.type_name
    LEFT JOIN registration r ON r.training_id = t.training_id AND r.is_cancelled = FALSE
"""


@app.route("/trainee/schedule")
def schedule():
    """The trainings of the next 14 days. Only for a trainee with an active subscription."""
    if get_subscription(session["user_id"])["status"] != "Active":
        flash("The schedule is open only with an active subscription.", "warning")
        return redirect(url_for("my_subscription"))
    trainings = db.query_all(TRAINING_SELECT + """
        GROUP BY t.training_id
        HAVING started = FALSE AND in_window = TRUE
        ORDER BY t.training_date, t.start_time""")
    # training_id -> is_cancelled, to show what this trainee already did
    mine = {r["training_id"]: r["is_cancelled"] for r in
            db.query_all("SELECT training_id, is_cancelled FROM registration WHERE trainee_id = %s",
                         (session["user_id"],))}
    return render_template("trainee_schedule.html", trainings=trainings, mine=mine)


def find_registration_problem(trainee_id, training):
    """Check the registration rules. Return a message if registration is not allowed, or None."""
    if training is None:
        return "This training does not exist."
    if training["started"]:
        return "This training has already started."
    if not training["in_window"]:
        return f"Registration opens {WINDOW_DAYS} days before the training."

    existing = db.query_one("SELECT is_cancelled FROM registration WHERE trainee_id = %s AND training_id = %s",
                            (trainee_id, training["training_id"]))
    if existing and existing["is_cancelled"]:
        return "You cancelled this training, so you cannot register to it again."
    if existing:
        return "You are already registered to this training."
    if training["free_places"] == 0:
        return "This training is full."

    if training["type_name"] is None:
        # YEARWEEK(date, 0) gives the same number to all the days from Sunday to Saturday
        week = db.query_one("""
            SELECT COUNT(*) AS regular_count
            FROM registration r
            JOIN training t ON t.training_id = r.training_id
            WHERE r.trainee_id = %s AND r.is_cancelled = FALSE AND t.type_name IS NULL
              AND YEARWEEK(t.training_date, 0) = YEARWEEK(%s, 0)""", (trainee_id, training["training_date"]))
        if week["regular_count"] >= MAX_REGULAR_PER_WEEK:
            return f"You already have {MAX_REGULAR_PER_WEEK} regular trainings in this week (Sunday to Saturday)."
    return None


def get_price_to_pay(trainee_id, training):
    """Return 0, or the price of a special training when the free ones of its month are used."""
    if training["type_name"] is None:
        return 0
    month = db.query_one("""
        SELECT COUNT(*) AS free_count
        FROM registration r
        JOIN training t ON t.training_id = r.training_id
        WHERE r.trainee_id = %s AND r.is_cancelled = FALSE AND r.amount_paid = 0
          AND t.type_name IS NOT NULL
          AND YEAR(t.training_date) = YEAR(%s) AND MONTH(t.training_date) = MONTH(%s)""",
        (trainee_id, training["training_date"], training["training_date"]))
    return 0 if month["free_count"] < FREE_SPECIAL_PER_MONTH else training["price"]


@app.route("/trainee/register/<int:training_id>", methods=["POST"])
def register_training(training_id):
    trainee_id = session["user_id"]
    # FOR UPDATE locks these rows until the end of the request, so two registrations
    # at the same moment are checked one after the other and cannot pass the limits.
    db.query_one("SELECT trainee_id FROM trainee WHERE trainee_id = %s FOR UPDATE", (trainee_id,))
    db.query_one("SELECT training_id FROM training WHERE training_id = %s FOR UPDATE", (training_id,))

    if get_subscription(trainee_id)["status"] != "Active":
        flash("You can register to trainings only with an active subscription.", "warning")
        return redirect(url_for("my_subscription"))

    training = db.query_one(TRAINING_SELECT + "WHERE t.training_id = %s GROUP BY t.training_id", (training_id,))
    problem = find_registration_problem(trainee_id, training)
    if problem:
        flash(problem, "danger")
        return redirect(url_for("schedule"))

    price = get_price_to_pay(trainee_id, training)
    # The payment is approved only if the trainee confirmed exactly this price
    if price > 0 and request.form.get("confirmed_price") != str(price):
        return render_template("trainee_confirm_payment.html", training=training, price=price)

    db.execute("INSERT INTO registration (trainee_id, training_id, amount_paid) VALUES (%s, %s, %s)",
               (trainee_id, training_id, price))
    flash("You are registered to the training.", "success")
    return redirect(url_for("my_trainings"))


@app.route("/trainee/my")
def my_trainings():
    """All the registrations of the trainee. Open also without an active subscription."""
    registrations = db.query_all(f"""
        SELECT t.training_id, t.training_date, t.type_name, st.difficulty, r.is_cancelled, r.amount_paid,
               TIME_FORMAT(t.start_time, '%H:%i') AS start_time,
               TIME_FORMAT(t.start_time + INTERVAL {TRAINING_MINUTES} MINUTE, '%H:%i') AS end_time,
               CONCAT(c.first_name, ' ', c.last_name) AS coach_name,
               TIMESTAMP(t.training_date, t.start_time) <= NOW() AS started
        FROM registration r
        JOIN training t ON t.training_id = r.training_id
        JOIN coach c ON c.coach_id = t.coach_id
        LEFT JOIN special_type st ON st.type_name = t.type_name
        WHERE r.trainee_id = %s
        ORDER BY t.training_date, t.start_time""", (session["user_id"],))
    upcoming = [r for r in registrations if not r["started"]]
    past = [r for r in registrations if r["started"]]
    return render_template("trainee_my.html", upcoming=upcoming, past=past[::-1])


@app.route("/trainee/cancel/<int:training_id>", methods=["POST"])
def cancel_registration(training_id):
    """Cancel a future registration. The row stays for the reports, and payments are not refunded."""
    changed = db.execute("""
        UPDATE registration r
        JOIN training t ON t.training_id = r.training_id
        SET r.is_cancelled = TRUE
        WHERE r.trainee_id = %s AND r.training_id = %s AND r.is_cancelled = FALSE
          AND TIMESTAMP(t.training_date, t.start_time) > NOW()""", (session["user_id"], training_id))
    if changed:
        flash("The registration was cancelled.", "success")
    else:
        flash("Only an active registration to a future training can be cancelled.", "danger")
    return redirect(url_for("my_trainings"))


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
