"""
FITTAU - entry point of the Flask application.

Run locally:  python app.py   then open http://127.0.0.1:5000
"""
import os

from dotenv import load_dotenv
from flask import Flask, render_template

load_dotenv()  # reads .env into environment variables

import db  # noqa: E402  (must come after load_dotenv)
from blueprints.auth import auth_bp  # noqa: E402
from blueprints.trainee import trainee_bp  # noqa: E402
from blueprints.manager import manager_bp  # noqa: E402


def create_app():
    app = Flask(__name__)
    app.secret_key = os.getenv("SECRET_KEY", "dev-only-secret")

    # One blueprint per user interface (see README)
    app.register_blueprint(auth_bp)
    app.register_blueprint(trainee_bp, url_prefix="/trainee")
    app.register_blueprint(manager_bp, url_prefix="/manager")

    app.teardown_appcontext(db.close_db)

    @app.route("/")
    def index():
        # Small sanity check that the database connection works
        stats = db.query_one(
            "SELECT (SELECT COUNT(*) FROM trainee) AS trainees, "
            "       (SELECT COUNT(*) FROM training) AS trainings"
        )
        return render_template("index.html", stats=stats)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
