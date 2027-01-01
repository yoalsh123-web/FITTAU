"""
FITTAU - Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
All routes are in this file, grouped by user type (see ROADMAP.md).
"""
import os
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()  # read DB settings and SECRET_KEY from the .env file

import db

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")  # signs the session cookie, login does not work without it
app.teardown_appcontext(db.close_db)

# Fixed rules of the studio
TRAINING_MINUTES = 60        # every training takes one hour
REGULAR_CAPACITY = 20        # a special training has its own max_participants
WINDOW_DAYS = 14             # registration window
MAX_REGULAR_PER_WEEK = 3     # active registrations, Sunday to Saturday
FREE_SPECIAL_PER_MONTH = 2   # active free registrations, by the month of the training
MIN_PASSWORD = 8             # characters in a new password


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
    # Only a few of the types, as an example for visitors
    types = db.query_all("SELECT type_name, difficulty, max_participants FROM special_type ORDER BY type_name LIMIT 3")
    return render_template("index.html", types=types)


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


# The same for the form that adds a coach
COACH_FIELDS = [("coach_id", "ID number", 9)] + REGISTER_FIELDS[1:5]


def find_text_errors(form, fields):
    """Check that every field is filled and fits its column. Return a list of messages."""
    errors = []
    for name, label, max_length in fields:
        if not form[name]:
            errors.append(f"{label} is required.")
        elif len(form[name]) > max_length:
            errors.append(f"{label} can have up to {max_length} characters.")
    return errors


def find_person_errors(form, id_field):
    """Check the ID number, phone and birth date of a trainee or a coach."""
    errors = []
    if not (form[id_field].isascii() and form[id_field].isdigit() and len(form[id_field]) == 9):
        errors.append("ID number must have exactly 9 digits.")
    phone_digits = form["phone"].replace("-", "")
    if not (phone_digits.isascii() and phone_digits.isdigit()):
        errors.append("Phone can contain only digits and dashes.")
    try:
        if date.fromisoformat(form["birth_date"]) >= date.today():
            errors.append("Birth date must be in the past.")
    except ValueError:
        errors.append("Birth date is not valid.")
    return errors


def find_register_errors(form, password, password_again):
    """Check the registration form and return a list of messages (empty = valid)."""
    errors = find_text_errors(form, REGISTER_FIELDS)
    if not password:
        errors.append("Password is required.")
    elif len(password) < MIN_PASSWORD:
        errors.append(f"Password must have at least {MIN_PASSWORD} characters.")
    elif password != password_again:
        errors.append("The two passwords are not the same.")
    if errors:
        return errors

    errors = find_person_errors(form, "trainee_id")
    if "@" not in form["email"]:
        errors.append("Email is not valid.")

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

        errors = find_register_errors(form, password, request.form.get("password_again", ""))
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
    Status is one of: Active, Not signed, Future, Expired, No subscription.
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
        status, period = "No subscription", None
    return {"status": status, "period": period, "periods": periods, "signed_health": trainee["signed_health"]}


@app.route("/trainee/subscription")
def my_subscription():
    return render_template("trainee_subscription.html", sub=get_subscription(session["user_id"]),
                           usage=get_usage(session["user_id"]))


@app.route("/trainee/health", methods=["POST"])
def sign_health():
    db.execute("UPDATE trainee SET signed_health = TRUE WHERE trainee_id = %s", (session["user_id"],))
    flash("The health declaration was signed.", "success")
    return redirect(url_for("my_subscription"))


@app.route("/trainee/buy", methods=["GET", "POST"])
def buy_subscription():
    """Show the plans with their dates and prices, and buy one of them."""
    # FOR UPDATE: two purchases at the same moment (a double click) are checked one after the other
    trainee = db.query_one("SELECT approved FROM trainee WHERE trainee_id = %s FOR UPDATE", (session["user_id"],))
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
        # The form sends the start date the trainee saw. After a purchase the next start date is different,
        # so a second click on the same form does not buy another period.
        if request.form.get("start_date") != str(last["start_date"]):
            flash("Your subscription dates changed, so nothing more was bought. See your purchases below.", "warning")
            return redirect(url_for("my_subscription"))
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
           t.coach_id, CONCAT(c.first_name, ' ', c.last_name) AS coach_name,
           CONCAT(m.first_name, ' ', m.last_name) AS manager_name,
           COUNT(r.trainee_id) AS registered,
           GREATEST(IFNULL(st.max_participants, {REGULAR_CAPACITY}) - COUNT(r.trainee_id), 0) AS free_places,
           TIMESTAMP(t.training_date, t.start_time) <= NOW() AS started,
           TIMESTAMP(t.training_date, t.start_time) <= NOW() + INTERVAL {WINDOW_DAYS} DAY AS in_window
    FROM training t
    JOIN coach c ON c.coach_id = t.coach_id
    JOIN manager m ON m.manager_id = t.manager_id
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
    # The weeks (by their Sunday) in which this trainee has no regular trainings left
    sundays = {get_sunday(t["training_date"]) for t in trainings}
    full_weeks = [s for s in sundays if count_regular(session["user_id"], s) >= MAX_REGULAR_PER_WEEK]
    for training in trainings:
        training["to_pay"] = get_price_to_pay(session["user_id"], training)
        training["limit_reached"] = (training["type_name"] is None
                                     and get_sunday(training["training_date"]) in full_weeks)

    # The bar of days. The chosen day comes from the address: ?day=2027-01-11
    days = sorted({t["training_date"] for t in trainings})
    chosen = next((d for d in days if d.isoformat() == request.args.get("day")), None)
    if chosen:
        trainings = [t for t in trainings if t["training_date"] == chosen]

    # training_id -> is_cancelled, to show what this trainee already did
    mine = {r["training_id"]: r["is_cancelled"] for r in
            db.query_all("SELECT training_id, is_cancelled FROM registration WHERE trainee_id = %s",
                         (session["user_id"],))}
    return render_template("trainee_schedule.html", trainings=trainings, mine=mine, days=days, chosen=chosen,
                           usage=get_usage(session["user_id"]))


def get_today():
    """The date in the database, which works in Israel time (see db.py). The server itself may not."""
    return db.query_one("SELECT CURDATE() AS today")["today"]


def get_sunday(day):
    """The first day of the week of this date. weekday() gives 0 = Monday ... 6 = Sunday."""
    return day - timedelta(days=(day.weekday() + 1) % 7)


def count_regular(trainee_id, day):
    """Active registrations to regular trainings in the week of this day (Sunday to Saturday)."""
    # YEARWEEK(date, 0) gives the same number to all the days from Sunday to Saturday
    return db.query_one("""
        SELECT COUNT(*) AS regular_count
        FROM registration r
        JOIN training t ON t.training_id = r.training_id
        WHERE r.trainee_id = %s AND r.is_cancelled = FALSE AND t.type_name IS NULL
          AND YEARWEEK(t.training_date, 0) = YEARWEEK(%s, 0)""", (trainee_id, day))["regular_count"]


def count_free_special(trainee_id, day):
    """Active registrations without payment to special trainings in the calendar month of this day."""
    return db.query_one("""
        SELECT COUNT(*) AS free_count
        FROM registration r
        JOIN training t ON t.training_id = r.training_id
        WHERE r.trainee_id = %s AND r.is_cancelled = FALSE AND r.amount_paid = 0
          AND t.type_name IS NOT NULL
          AND YEAR(t.training_date) = YEAR(%s) AND MONTH(t.training_date) = MONTH(%s)""",
        (trainee_id, day, day))["free_count"]


def get_usage(trainee_id):
    """How many trainings were used and how many are left, for every week and month in the registration window."""
    today = get_today()
    window = [today + timedelta(days=n) for n in range(WINDOW_DAYS + 1)]
    sundays = sorted({get_sunday(day) for day in window})
    months = sorted({day.replace(day=1) for day in window})

    usage = []
    for sunday in sundays:
        saturday = sunday + timedelta(days=6)
        usage.append({"title": "Regular trainings", "period": f"{sunday:%d/%m} - {saturday:%d/%m}",
                      "used": count_regular(trainee_id, sunday), "limit": MAX_REGULAR_PER_WEEK})
    for month in months:
        usage.append({"title": "Free special trainings", "period": f"{month:%B %Y}",
                      "used": count_free_special(trainee_id, month), "limit": FREE_SPECIAL_PER_MONTH})
    return usage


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

    if training["type_name"] is None and count_regular(trainee_id, training["training_date"]) >= MAX_REGULAR_PER_WEEK:
        return f"You already have {MAX_REGULAR_PER_WEEK} regular trainings in this week (Sunday to Saturday)."
    return None


def get_price_to_pay(trainee_id, training):
    """Return 0, or the price of a special training when the free ones of its month are used."""
    if training["type_name"] is None:
        return 0
    free_count = count_free_special(trainee_id, training["training_date"])
    return 0 if free_count < FREE_SPECIAL_PER_MONTH else training["price"]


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


# ----- subscribers -----

@app.route("/manager/trainees")
def manager_trainees():
    """All the trainees with the status and dates of their subscription. ?status=Expired shows only this status."""
    trainees = db.query_all("SELECT * FROM trainee ORDER BY last_name, first_name, trainee_id")
    for trainee in trainees:
        trainee["sub"] = get_subscription(trainee["trainee_id"])  # the same rule the trainee sees
        trainee["status"] = trainee["sub"]["status"] if trainee["approved"] else "Waiting for approval"

    # The bar of statuses: every status that exists, with its number of trainees
    all_statuses = [t["status"] for t in trainees]
    counts = {status: all_statuses.count(status) for status in sorted(set(all_statuses))}
    chosen = request.args.get("status")
    if chosen in counts:
        trainees = [t for t in trainees if t["status"] == chosen]
    else:
        chosen = None
    return render_template("manager_trainees.html", trainees=trainees, counts=counts, chosen=chosen,
                           total=len(all_statuses))


@app.route("/manager/trainees/<trainee_id>")
def manager_trainee(trainee_id):
    """The personal details and all the purchases of one trainee."""
    trainee = db.query_one("SELECT * FROM trainee WHERE trainee_id = %s", (trainee_id,))
    if trainee is None:
        return render_template("error.html", message="This trainee does not exist."), 404
    return render_template("manager_trainee.html", trainee=trainee, sub=get_subscription(trainee_id))


# ----- coaches and certifications -----

@app.route("/manager/coaches")
def manager_coaches():
    """List the coaches. Active coaches first."""
    coaches = db.query_all("""
        SELECT c.coach_id, c.first_name, c.last_name, c.phone, c.birth_date, c.removal_date,
               GROUP_CONCAT(ce.type_name ORDER BY ce.type_name SEPARATOR ', ') AS certifications
        FROM coach c
        LEFT JOIN certification ce ON ce.coach_id = c.coach_id
        GROUP BY c.coach_id
        ORDER BY c.removal_date IS NOT NULL, c.first_name, c.last_name""")
    return render_template("manager_coaches.html", coaches=coaches)


@app.route("/manager/coaches/new", methods=["GET", "POST"])
def new_coach():
    form, errors = {}, []
    if request.method == "POST":
        form = {name: request.form.get(name, "").strip() for name, label, max_length in COACH_FIELDS}
        errors = find_text_errors(form, COACH_FIELDS) or find_person_errors(form, "coach_id")
        if not errors and db.query_one("SELECT coach_id FROM coach WHERE coach_id = %s", (form["coach_id"],)):
            errors.append("A coach with this ID number already exists.")
        if not errors:
            db.execute("""INSERT INTO coach (coach_id, first_name, last_name, phone, birth_date)
                          VALUES (%s, %s, %s, %s, %s)""",
                       (form["coach_id"], form["first_name"], form["last_name"], form["phone"], form["birth_date"]))
            flash("The coach was added. You can choose certifications now.", "success")
            return redirect(url_for("manager_coach", coach_id=form["coach_id"]))
    return render_template("manager_new_coach.html", form=form, errors=errors)


@app.route("/manager/coaches/<coach_id>", methods=["GET", "POST"])
def manager_coach(coach_id):
    """Show one coach and update the certifications."""
    coach = db.query_one("SELECT * FROM coach WHERE coach_id = %s FOR UPDATE", (coach_id,))
    if coach is None:
        return render_template("error.html", message="This coach does not exist."), 404
    all_types = [t["type_name"] for t in db.query_all("SELECT type_name FROM special_type ORDER BY type_name")]
    current = [c["type_name"] for c in
               db.query_all("SELECT type_name FROM certification WHERE coach_id = %s", (coach_id,))]

    if request.method == "POST":
        if coach["removal_date"]:
            flash("This coach was removed from the studio.", "danger")
            return redirect(url_for("manager_coach", coach_id=coach_id))
        chosen = [t for t in all_types if t in request.form.getlist("type_name")]
        added = [t for t in chosen if t not in current]
        removed = [t for t in current if t not in chosen]
        # A certification cannot be removed while the coach has a future training of this type
        for type_name in removed:
            future = db.query_one("""SELECT COUNT(*) AS trainings FROM training
                                     WHERE coach_id = %s AND type_name = %s
                                       AND TIMESTAMP(training_date, start_time) > NOW()""", (coach_id, type_name))
            if future["trainings"] > 0:
                flash(f"{type_name} cannot be removed: the coach is assigned to {future['trainings']} future "
                      f"trainings of this type. Replace the coach in them first.", "danger")
                return redirect(url_for("manager_coach", coach_id=coach_id))
        db.execute_all(
            [("INSERT INTO certification (coach_id, type_name) VALUES (%s, %s)", (coach_id, t)) for t in added] +
            [("DELETE FROM certification WHERE coach_id = %s AND type_name = %s", (coach_id, t)) for t in removed])
        flash("The certifications were saved.", "success")
        return redirect(url_for("manager_coach", coach_id=coach_id))
    return render_template("manager_coach.html", coach=coach, all_types=all_types, current=current)


@app.route("/manager/coaches/<coach_id>/remove", methods=["POST"])
def remove_coach(coach_id):
    """Mark the coach as removed. The row stays, and so do the trainings the coach is assigned to."""
    changed = db.execute("UPDATE coach SET removal_date = CURDATE() WHERE coach_id = %s AND removal_date IS NULL",
                         (coach_id,))
    if changed:
        flash("The coach was removed. Trainings that were already assigned did not change.", "success")
    else:
        flash("This coach is not active.", "warning")
    return redirect(url_for("manager_coaches"))


# ----- special training types and plan prices -----

def parse_price(text):
    """Return the price as a Decimal, or None if it is not a positive number with up to 2 decimals."""
    try:
        price = Decimal(text)
    except InvalidOperation:
        return None
    if not price.is_finite() or not 0 < price <= Decimal("999999.99") or price != round(price, 2):
        return None
    return price


def parse_int(text, low, high):
    """Return the text as an integer between low and high, or None."""
    if text.isascii() and text.isdigit() and low <= int(text) <= high:
        return int(text)
    return None


def read_type_form():
    """Read the form of a special training type. Return its values and a list of messages (empty = valid)."""
    form = {name: request.form.get(name, "").strip()
            for name in ("type_name", "price", "difficulty", "max_participants")}
    values = {"type_name": form["type_name"],
              "price": parse_price(form["price"]),
              "difficulty": parse_int(form["difficulty"], 1, 5),
              "max_participants": parse_int(form["max_participants"], 1, 20)}
    errors = []
    if not values["type_name"] or len(values["type_name"]) > 50:
        errors.append("Name is required, up to 50 characters.")
    if values["price"] is None:
        errors.append("Price must be a positive number.")
    if values["difficulty"] is None:
        errors.append("Difficulty must be a whole number from 1 to 5.")
    if values["max_participants"] is None:
        errors.append("Max participants must be a whole number from 1 to 20.")
    return form, values, errors


def type_exists(type_name):
    return db.query_one("SELECT type_name FROM special_type WHERE type_name = %s", (type_name,)) is not None


@app.route("/manager/types", methods=["GET", "POST"])
def manager_types():
    """List the special training types and update one of them."""
    if request.method == "POST":
        form, values, errors = read_type_form()
        if not errors and not type_exists(values["type_name"]):
            errors.append("This training type does not exist.")
        if errors:
            flash(" ".join(errors), "danger")
        else:
            # Payments keep their own amount_paid, so a new price does not change them
            db.execute("""UPDATE special_type SET price = %s, difficulty = %s, max_participants = %s
                          WHERE type_name = %s""",
                       (values["price"], values["difficulty"], values["max_participants"], values["type_name"]))
            flash("The training type was updated.", "success")
        return redirect(url_for("manager_types"))

    types = db.query_all("SELECT * FROM special_type ORDER BY type_name")
    return render_template("manager_types.html", types=types)


@app.route("/manager/types/new", methods=["GET", "POST"])
def new_type():
    form, errors = {}, []
    if request.method == "POST":
        form, values, errors = read_type_form()
        if not errors and type_exists(values["type_name"]):
            errors.append("A training type with this name already exists.")
        if not errors:
            db.execute("""INSERT INTO special_type (type_name, price, difficulty, max_participants)
                          VALUES (%s, %s, %s, %s)""",
                       (values["type_name"], values["price"], values["difficulty"], values["max_participants"]))
            flash("The training type was created. Certify a coach before you schedule it.", "success")
            return redirect(url_for("manager_types"))
    return render_template("manager_new_type.html", form=form, errors=errors)


@app.route("/manager/plans", methods=["GET", "POST"])
def manager_plans():
    """Show the subscription plans and update a price."""
    if request.method == "POST":
        plan_name = request.form.get("plan_name", "")
        price = parse_price(request.form.get("price", ""))
        if not db.query_one("SELECT plan_name FROM plan WHERE plan_name = %s", (plan_name,)):
            flash("This plan does not exist.", "danger")
        elif price is None:
            flash("Price must be a positive number.", "danger")
        else:
            db.execute("UPDATE plan SET price = %s WHERE plan_name = %s", (price, plan_name))
            flash("The price was updated.", "success")
        return redirect(url_for("manager_plans"))
    return render_template("manager_plans.html", plans=db.query_all("SELECT * FROM plan ORDER BY duration_months"))


# ----- schedule and assignments -----

@app.route("/manager/schedule")
def manager_schedule():
    """The future trainings of one week, also after the 14 days that trainees can see."""
    try:
        sunday = get_sunday(date.fromisoformat(request.args.get("week", "")))  # any day of the week to show
        previous_week, next_week = sunday - timedelta(days=7), sunday + timedelta(days=7)
    except (ValueError, OverflowError):  # no date, or not a valid one
        sunday = get_sunday(get_today())
        previous_week, next_week = sunday - timedelta(days=7), sunday + timedelta(days=7)
    saturday = sunday + timedelta(days=6)
    trainings = db.query_all(TRAINING_SELECT + """
        WHERE t.training_date BETWEEN %s AND %s
        GROUP BY t.training_id
        HAVING started = FALSE
        ORDER BY t.training_date, t.start_time""", (sunday, saturday))
    return render_template("manager_schedule.html", trainings=trainings, sunday=sunday, saturday=saturday,
                           previous_week=previous_week, next_week=next_week)


def get_active_coaches():
    return db.query_all("""SELECT coach_id, CONCAT(first_name, ' ', last_name) AS coach_name
                           FROM coach WHERE removal_date IS NULL ORDER BY coach_name""")


def get_certified_pairs():
    """Every special type with every active coach that is certified for it."""
    return db.query_all("""SELECT ce.type_name, c.coach_id, CONCAT(c.first_name, ' ', c.last_name) AS coach_name
                           FROM certification ce
                           JOIN coach c ON c.coach_id = ce.coach_id
                           WHERE c.removal_date IS NULL
                           ORDER BY ce.type_name, coach_name""")


def read_assignment():
    """The coach list sends "coach_id" for a regular training and "coach_id:type_name" for a special one."""
    coach_id, _, type_name = request.form.get("assignment", "").partition(":")
    return coach_id, type_name or None


def find_assignment_problem(coach_id, type_name):
    """Only an active coach can be assigned, and to a special training only a certified one."""
    # FOR UPDATE: the coach cannot be removed or lose a certification until this request ends
    coach = db.query_one("SELECT removal_date FROM coach WHERE coach_id = %s FOR UPDATE", (coach_id,))
    if coach is None or coach["removal_date"]:
        return "Please choose an active coach."
    if type_name and not db.query_one("SELECT coach_id FROM certification WHERE coach_id = %s AND type_name = %s",
                                      (coach_id, type_name)):
        return "This coach is not certified for this training type."
    return None


@app.route("/manager/trainings/new", methods=["GET", "POST"])
def new_training():
    """Choose a date, see the fixed slots of its weekday, and schedule a training in a free one."""
    date_text = request.values.get("training_date", "")
    if not date_text:
        return render_template("manager_new_training.html", training_date=None)
    try:
        training_date = date.fromisoformat(date_text)
    except ValueError:
        flash("Please choose a valid date.", "danger")
        return redirect(url_for("new_training"))

    if request.method == "POST":
        coach_id, type_name = read_assignment()
        problem = find_assignment_problem(coach_id, type_name)

    # DAYOFWEEK gives 1 = Sunday ... 7 = Saturday, the same numbers as slot_day
    slots = db.query_all("""
        SELECT TIME_FORMAT(s.start_time, '%H:%i') AS start_time, s.slot_type, t.training_id,
               TIMESTAMP(%s, s.start_time) <= NOW() AS started
        FROM slot s
        LEFT JOIN training t ON t.training_date = %s AND t.start_time = s.start_time
        WHERE s.slot_day = DAYOFWEEK(%s)
        ORDER BY s.start_time""", (training_date, training_date, training_date))

    if request.method == "POST":
        slot = next((s for s in slots if s["start_time"] == request.form.get("start_time")), None)
        if slot is None:
            problem = "There is no fixed slot at this time on this day."
        elif slot["started"]:
            problem = "A training can be scheduled only in the future."
        elif slot["training_id"]:
            problem = "There is already a training in this slot."
        elif (slot["slot_type"] == "special") != (type_name is not None):
            problem = "The training does not match the type of the slot."
        if problem:
            flash(problem, "danger")
            return redirect(url_for("new_training", training_date=training_date))

        # The date must exist in calendar before the training. IGNORE skips it if it is already there.
        db.execute_all([
            ("INSERT IGNORE INTO calendar (cal_date, week_day) VALUES (%s, DAYOFWEEK(%s))",
             (training_date, training_date)),
            ("""INSERT INTO training (training_date, start_time, type_name, coach_id, manager_id)
                VALUES (%s, %s, %s, %s, %s)""",
             (training_date, slot["start_time"], type_name, coach_id, session["user_id"]))])
        flash("The training was scheduled.", "success")
        return redirect(url_for("new_training", training_date=training_date))

    return render_template("manager_new_training.html", training_date=training_date, slots=slots,
                           coaches=get_active_coaches(), pairs=get_certified_pairs())


@app.route("/manager/trainings/<int:training_id>", methods=["GET", "POST"])
def edit_training(training_id):
    """Replace the coach of a future training, or change the type of a special one."""
    # The lock stops new registrations while the type is being changed
    db.query_one("SELECT training_id FROM training WHERE training_id = %s FOR UPDATE", (training_id,))
    if request.method == "POST":
        coach_id, type_name = read_assignment()
        problem = find_assignment_problem(coach_id, type_name)

    training = db.query_one(TRAINING_SELECT + "WHERE t.training_id = %s GROUP BY t.training_id", (training_id,))
    if training is None:
        return render_template("error.html", message="This training does not exist."), 404
    if training["started"]:
        flash("Only a future training can be changed.", "danger")
        return redirect(url_for("manager_schedule"))

    if request.method == "POST":
        if (training["type_name"] is None) != (type_name is None):
            problem = "A regular training cannot become special, or the opposite."
        elif type_name != training["type_name"] and training["registered"] > 0:
            problem = "The type cannot be changed while the training has active registrations."
        if problem:
            flash(problem, "danger")
            return redirect(url_for("edit_training", training_id=training_id))
        if coach_id == training["coach_id"] and type_name == training["type_name"]:
            flash("Nothing was changed.", "info")  # the manager that assigned the coach stays the same
            return redirect(url_for("manager_schedule", week=training["training_date"]))
        # manager_id keeps the last manager that changed the training. Registrations are not touched.
        db.execute("UPDATE training SET coach_id = %s, type_name = %s, manager_id = %s WHERE training_id = %s",
                   (coach_id, type_name, session["user_id"], training_id))
        flash("The training was updated.", "success")
        return redirect(url_for("manager_schedule", week=training["training_date"]))

    pairs = get_certified_pairs()
    if training["registered"] > 0:  # only the coach can be replaced
        pairs = [p for p in pairs if p["type_name"] == training["type_name"]]
    return render_template("manager_edit_training.html", training=training,
                           coaches=get_active_coaches(), pairs=pairs)


# ----- reports -----

@app.route("/manager/reports")
def manager_reports():
    """Three reports: subscriptions, income by month, and training activity."""
    # Report 1. A subscription is active when the trainee signed and a paid period includes today,
    # the same rule as in get_subscription. SUM over a condition counts the rows where it is true.
    subscriptions = db.query_one("""
        SELECT IFNULL(SUM(approved AND is_active), 0) AS active,
               IFNULL(SUM(approved AND NOT is_active), 0) AS not_active,
               IFNULL(SUM(NOT approved), 0) AS waiting
        FROM (SELECT tr.approved,
                     tr.signed_health AND EXISTS (
                         SELECT 1
                         FROM purchase p
                         JOIN plan pl ON pl.plan_name = p.plan_name
                         WHERE p.trainee_id = tr.trainee_id
                           AND p.start_date <= CURDATE()
                           AND CURDATE() < DATE_ADD(p.start_date, INTERVAL pl.duration_months MONTH)) AS is_active
              FROM trainee tr) AS trainee_status""")

    # Report 2. Extra payments include cancelled registrations, because there are no refunds.
    # The payment date of a registration is not stored, so it is counted in the month of the training.
    income = db.query_all("""
        SELECT month, SUM(subscriptions) AS subscriptions, SUM(extra) AS extra, SUM(subscriptions + extra) AS total
        FROM (SELECT DATE_FORMAT(purchase_time, '%Y-%m') AS month, amount_paid AS subscriptions, 0 AS extra
              FROM purchase
              UNION ALL
              SELECT DATE_FORMAT(t.training_date, '%Y-%m'), 0, r.amount_paid
              FROM registration r
              JOIN training t ON t.training_id = r.training_id
              WHERE r.amount_paid > 0) AS payments
        GROUP BY month
        ORDER BY month""")

    # Report 3. The inner query counts every training, the outer one sums the trainings of each type.
    # If max_participants was lowered after people registered, their places still count (GREATEST).
    activity = db.query_all(f"""
        SELECT IFNULL(type_name, 'Regular') AS training_type, started,
               COUNT(*) AS trainings,
               SUM(active + cancelled) AS registrations,
               SUM(cancelled) AS cancelled,
               SUM(active) AS active,
               SUM(GREATEST(capacity, active)) AS places
        FROM (SELECT t.training_id, t.type_name,
                     TIMESTAMP(t.training_date, t.start_time) <= NOW() AS started,
                     IFNULL(st.max_participants, {REGULAR_CAPACITY}) AS capacity,
                     COUNT(CASE WHEN r.is_cancelled = TRUE THEN 1 END) AS cancelled,
                     COUNT(CASE WHEN r.is_cancelled = FALSE THEN 1 END) AS active
              FROM training t
              LEFT JOIN special_type st ON st.type_name = t.type_name
              LEFT JOIN registration r ON r.training_id = t.training_id
              GROUP BY t.training_id) AS one_training
        GROUP BY type_name, started
        ORDER BY type_name IS NOT NULL, type_name""")
    return render_template("manager_reports.html", subscriptions=subscriptions, income=income,
                           held=[a for a in activity if a["started"]],
                           upcoming=[a for a in activity if not a["started"]])


# ======================= errors =======================

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="Page not found"), 404


@app.errorhandler(405)
def wrong_method(e):
    """The address exists, but only as the target of a form (POST), and it was opened directly."""
    return render_template("error.html", message="This page cannot be opened directly."), 405


@app.errorhandler(mysql.connector.Error)
def db_error(e):
    app.logger.error("Database error: %s", e)  # the details go to the log, not to the user
    return render_template("error.html", message="The action could not be completed. Please try again."), 500


if __name__ == "__main__":
    app.run()  # debug mode is off, so visitors never see the code when there is an error
