# Spec: Login and Logout

## Overview
Give Spendly real sessions. Step 2 created accounts but deliberately stopped short of signing anyone in —
`/login` is still GET-only, so submitting the sign-in form returns 405, and `/logout` is a placeholder
string. This step adds the app's first `secret_key` and session wiring: `POST /login` verifies the
submitted password against the stored scrypt hash with `werkzeug.security.check_password_hash`, stores the
user's id and name in the Flask session, and redirects to `/profile`; `/logout` clears the session and
returns to the landing page. It also adds a `login_required` decorator and makes the navbar
session-aware, so every later step (profile, dashboard, expense CRUD) has a logged-in user to scope its
queries to. After this step, Spendly has a complete authentication loop: register → sign in → sign out.

## Depends on
- **Step 1 — Database setup** (`database/db.py`: `get_db()`, `init_db()`, `seed_db()`, `users` table with
  `password_hash`). Complete.
- **Step 2 — Registration** (`POST /register`, `get_user_by_email()`, `create_user()`, the
  `?registered=1` success banner on `login.html`). Complete.

## Routes
- `GET /login` — render the sign-in form; if a session already exists, redirect to `/profile` instead —
  public
- `POST /login` — verify credentials, populate the session, redirect to `/profile`; on failure re-render
  `login.html` with `error` and HTTP 401 — public
- `GET /logout` — `session.clear()`, then redirect to `/` — logged-in (redirects to `/login` if not)
- `GET /register` — unchanged, except it now redirects an already-logged-in visitor to `/profile` —
  public
- `GET /profile` — still the Step 4 placeholder string, but now wrapped in `@login_required` so this step
  has something protected to demonstrate against — logged-in

No new route paths are introduced: `/login` gains `POST`, and `/logout` fills the existing stub.

## Database changes
No database changes. The `users` table from Step 1 already stores `password_hash`, and
`get_user_by_email()` from Step 2 is the only query this feature needs — login is a read-only feature.

## Templates
- **Create:** none
- **Modify:**
  - `templates/login.html` — change `action="/login"` to `action="{{ url_for('login') }}"`; repopulate the
    email field with the submitted value (`value="{{ email or '' }}"`) so a failed attempt does not wipe
    it; leave the password field empty. The existing `auth-success`, `auth-error` and `form-*` markup
    stays as it is.
  - `templates/base.html` — make `.nav-links` session-aware. When `session.user_id` is set, show the
    user's name plus links to `{{ url_for('profile') }}` and `{{ url_for('logout') }}`; otherwise show
    the current "Sign in" / "Get started" pair unchanged.

## Files to change
- `app.py`
  - imports: add `session` to the `flask` import; add
    `from werkzeug.security import check_password_hash`; add `from functools import wraps` and `import os`.
  - set `app.secret_key = os.environ.get("SPENDLY_SECRET_KEY", "dev-only-change-me")` directly after
    `app = Flask(__name__)`, before `init_db()` / `seed_db()` run.
  - add a `login_required(view)` decorator: no `session.get("user_id")` → `redirect(url_for("login"))`.
  - give `/login` `methods=["GET", "POST"]` and implement verification.
  - implement `/logout`: `session.clear()` then `redirect(url_for("landing"))`.
  - decorate `/profile` with `@login_required` (its placeholder return value is untouched).
  - add the already-signed-in guard to `GET /login` and `GET /register`.
- `templates/login.html` — as above.
- `templates/base.html` — as above.
- `static/css/style.css` — add a `.nav-user` rule for the signed-in name (`color: var(--ink)`,
  `font-weight: 600`), and extend the existing `@media (max-width: 600px)` `.nav-links a:not(.nav-cta)`
  rule so the sign-out link stays visible on small screens.

## Files to create
- None.

## New dependencies
No new dependencies. `flask.session` and `werkzeug.security.check_password_hash` ship with the two
packages already pinned in `requirements.txt`.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` through `get_db()` only.
- Parameterised queries only (`?` placeholders); never f-strings or `%` formatting in SQL.
- Passwords hashed with werkzeug — verify with `check_password_hash(row["password_hash"], password)`.
  Never store, log, or compare plaintext passwords, and never use `==` on a hash.
- Use CSS variables — never hardcode hex values.
- All templates extend `base.html`.
- No new `db.py` function: reuse `get_user_by_email()`. Login performs no writes, so nothing to commit.
- Fill in the existing `/login` and `/logout` stubs; do not restructure the app — no blueprints, no app
  factory, no Flask-Login. `login_required` is a plain `functools.wraps` decorator in `app.py`.
- Normalise the submitted email with `.strip().lower()` before the lookup, matching what Step 2 stores.
  Never strip or alter the password.
- Return **one generic error** — "Invalid email or password." — for a missing field, an unknown email,
  and a wrong password alike. Do not reveal whether an account exists. Re-render with HTTP 401.
- Session contents: `session["user_id"]` (int) and `session["user_name"]` (for the navbar greeting) only.
  Never put the password or the hash in the session.
- Call `session.clear()` on logout, not `session.pop("user_id")`, so nothing is left behind.
- `secret_key` reads from the `SPENDLY_SECRET_KEY` environment variable with a literal dev fallback, and
  the fallback is commented as dev-only. Do not commit a real secret; `.env` is already gitignored.
- `flash()` is now technically available, but keep passing `error` into the template as Step 2 does — the
  templates already render `error`, and consistency matters more than variety here.
- `/logout` stays a `GET` link (the stub and the navbar are both links, and the project has no CSRF layer
  yet). Note in a comment that a production app would make it `POST`.
- Do not implement `?next=` redirect-after-login. An unauthenticated visit to a protected page goes to a
  bare `/login`; open-redirect-safe `next` handling is out of scope for this step.
- Keep the dev server on port 5001.

## Definition of done
Verified by running `python app.py` and visiting `http://127.0.0.1:5001`:
- [ ] `GET /login` renders the form unchanged, and `GET /login?registered=1` still shows the Step 2
      "Account created" banner.
- [ ] Signing in as `demo@spendly.com` / `demo123` redirects to `/profile` and shows the Step 4
      placeholder text.
- [ ] `DEMO@Spendly.com ` (mixed case, trailing space) signs in successfully too.
- [ ] A wrong password and an unknown email both re-render `/login` with exactly
      "Invalid email or password." — the two cases are indistinguishable — and the email field keeps what
      was typed while the password field is empty.
- [ ] While signed in, the navbar shows the user's name with "Profile" and "Sign out" links, and no
      "Sign in" / "Get started" pair.
- [ ] Clicking "Sign out" lands on `/` and the navbar reverts to "Sign in" / "Get started"; navigating
      back to `/profile` afterwards redirects to `/login` rather than rendering it.
- [ ] Visiting `/profile` in a fresh private window redirects to `/login`.
- [ ] Visiting `/login` or `/register` while signed in redirects to `/profile`.
- [ ] `/logout` while signed out redirects to `/login` without erroring.
- [ ] A session cookie named `session` is set on successful login and gone after logout
      (browser devtools → Application → Cookies).
- [ ] Registering a brand-new account still redirects to `/login?registered=1`, and that account can then
      sign in — the Step 2 flow is unbroken.
- [ ] `grep -n "SELECT\|INSERT" app.py database/db.py` shows every statement using `?` placeholders, and
      `grep -n "secret_key" app.py` shows the value coming from `os.environ.get`.
- [ ] No new hex literal appears in the `style.css` rules this step adds.
- [ ] App starts with no errors, still on port 5001, and `init_db()` / `seed_db()` still run once at
      import time.
