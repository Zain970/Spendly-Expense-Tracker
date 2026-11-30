import os
import sqlite3
from functools import wraps

from flask import Flask, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

app = Flask(__name__)

# Signs the session cookie. The fallback exists so `python app.py` works out of the
# box — it is dev-only: set SPENDLY_SECRET_KEY in the environment for anything real,
# or every deployment shares a publicly known key.
app.secret_key = os.environ.get("SPENDLY_SECRET_KEY", "dev-only-change-me")

# Make sure the schema and demo data exist before any request is served.
with app.app_context():
    init_db()
    seed_db()


def login_required(view):
    """Send anonymous visitors to the login page instead of running the view.

    @wraps is not cosmetic here: Flask derives the endpoint name from the view's
    __name__, so without it every decorated route would register as "wrapped" and
    collide.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    # The landing page is a sign-up pitch, so it has nothing to offer someone who
    # is already signed in — send them straight to their profile, matching the
    # same guard on /login and /register. Note this also makes the navbar brand
    # link resolve to /profile while signed in.
    if session.get("user_id"):
        return redirect(url_for("profile"))
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        if session.get("user_id"):
            return redirect(url_for("profile"))
        return render_template("register.html")

    # Normalise what we store and compare on; the password is used exactly as
    # typed — stripping it would silently change the user's credentials.
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    error = None
    if not name or not email or not password:
        error = "All fields are required."
    elif email.count("@") != 1 or not all(email.split("@")):
        error = "Enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    elif get_user_by_email(email) is not None:
        error = "An account with that email already exists."

    if error is None:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            # The UNIQUE constraint is the real guard — the check above can lose
            # a race between two simultaneous sign-ups with the same email.
            error = "An account with that email already exists."

    if error is not None:
        return render_template(
            "register.html", error=error, name=name, email=email
        ), 400

    return redirect(url_for("login", registered=1))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if session.get("user_id"):
            return redirect(url_for("profile"))
        return render_template(
            "login.html", registered=request.args.get("registered")
        )

    # Normalise the email the same way register() stores it; the password is used
    # exactly as typed.
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = get_user_by_email(email) if email and password else None

    # One message for every failure — a blank field, an unknown email and a wrong
    # password are indistinguishable, so the response never reveals which emails
    # have accounts.
    if user is None or not check_password_hash(user["password_hash"], password):
        return render_template(
            "login.html", error="Invalid email or password.", email=email
        ), 401

    # Start from an empty session so nothing from a previous visitor survives.
    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    return redirect(url_for("profile"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# Hardcoded profile data — Step 4 designs the page, Step 5 replaces each of these
# with a query in database/db.py. The values mirror seed_db() exactly, so the page
# must render identically once the real queries land.
PROFILE_USER = {
    "name": "Demo User",
    "email": "demo@spendly.com",
    "initials": "DU",
    "member_since": "November 2026",
}

PROFILE_SUMMARY = {
    "total_spent": 5180.24,
    "txn_count": 8,
    "top_category": "Shopping",
}

# Newest first — the same eight expenses seed_db() inserts.
PROFILE_TXNS = [
    {"date": "21 Nov 2026", "description": "Dinner with friends", "category": "Food", "amount": 275.75},
    {"date": "18 Nov 2026", "description": "Birthday gift", "category": "Other", "amount": 150.00},
    {"date": "15 Nov 2026", "description": "Running shoes", "category": "Shopping", "amount": 2499.99},
    {"date": "12 Nov 2026", "description": "Movie tickets", "category": "Entertainment", "amount": 199.00},
    {"date": "09 Nov 2026", "description": "Pharmacy — vitamins", "category": "Health", "amount": 300.00},
    {"date": "06 Nov 2026", "description": "Electricity bill", "category": "Bills", "amount": 1250.00},
    {"date": "04 Nov 2026", "description": "Metro card top-up", "category": "Transport", "amount": 85.00},
    {"date": "02 Nov 2026", "description": "Weekly grocery run", "category": "Food", "amount": 420.50},
]

# Per-category totals, descending. bar_class names a fixed width in profile.css
# because the project forbids inline styles; Step 5 revisits it when the shares
# become dynamic.
PROFILE_BREAKDOWN = [
    {"category": "Shopping", "total": 2499.99, "bar_class": "bar-100"},
    {"category": "Bills", "total": 1250.00, "bar_class": "bar-50"},
    {"category": "Food", "total": 696.25, "bar_class": "bar-28"},
    {"category": "Health", "total": 300.00, "bar_class": "bar-12"},
    {"category": "Entertainment", "total": 199.00, "bar_class": "bar-08"},
    {"category": "Other", "total": 150.00, "bar_class": "bar-06"},
    {"category": "Transport", "total": 85.00, "bar_class": "bar-04"},
]


@app.route("/profile")
@login_required
def profile():
    # @login_required is the session guard — an anonymous visitor is redirected to
    # /login before this body runs, so there is no second check here.
    return render_template(
        "profile.html",
        user=PROFILE_USER,
        summary=PROFILE_SUMMARY,
        txns=PROFILE_TXNS,
        breakdown=PROFILE_BREAKDOWN,
    )


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
@login_required
def logout():
    # A GET link is enough here because Spendly has no CSRF protection yet and both
    # the navbar entry and this stub are plain links. In production this would be a
    # POST so a third-party page cannot sign the user out with an <img> tag.
    session.clear()
    return redirect(url_for("landing"))


@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
