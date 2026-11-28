# Spec: Registration

## Overview
Turn the existing `/register` page into a working sign-up flow. Step 1 built the data layer
(`users` / `expenses` tables, hashed demo user); this step is the first feature that *writes* to it:
the register template already POSTs `name`, `email` and `password` to `/register` and already renders an
`error` variable, but the route is GET-only, so submitting the form currently returns 405. This step adds
POST handling, server-side validation, a werkzeug-hashed insert into `users`, and a redirect to `/login`
on success. It deliberately stops short of signing the new user in — sessions, `/login` POST and `/logout`
are Step 3 — so Spendly gains real accounts before it gains real logins.

## Depends on
- **Step 1 — Database setup** (`database/db.py`: `get_db()`, `init_db()`, `seed_db()`, `users` table with
  `UNIQUE` email). Already complete.

## Routes
- `GET /register` — render the sign-up form (existing route, unchanged behaviour) — public
- `POST /register` — validate input, create the user, redirect to `/login?registered=1`; on failure
  re-render `register.html` with `error` and a 400 status — public

No other routes change. `/login` stays GET-only in this step; it only learns to show a success banner when
`registered=1` is present in the query string.

## Database changes
No database changes. The `users` table from Step 1 already has every column this feature writes
(`name`, `email`, `password_hash`) plus the `UNIQUE` constraint on `email` and the `created_at` default.

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html` — change `action="/register"` to `action="{{ url_for('register') }}"`;
    repopulate `name` and `email` with submitted values (`value="{{ name or '' }}"`,
    `value="{{ email or '' }}"`) so a validation error does not wipe the form; move `autofocus` to stay on
    the name field. The `error` block and all `auth-*` / `form-*` classes stay as they are.
  - `templates/login.html` — add a success banner shown only when `registered` is truthy
    (`<div class="auth-success">Account created. Sign in to continue.</div>`).

## Files to change
- `app.py` — add `request`, `redirect`, `url_for` to the Flask imports; give `/register` and
  `methods=["GET", "POST"]`; implement validation + insert; pass `registered` into `login()`.
- `database/db.py` — add two helpers beside the existing three functions:
  - `get_user_by_email(email)` → single `sqlite3.Row` or `None`
  - `create_user(name, email, password)` → new user id, hashing with `generate_password_hash`
- `templates/register.html` — as above.
- `templates/login.html` — as above.
- `static/css/style.css` — add `.auth-success`, mirroring the existing `.auth-error` rule but using
  `var(--accent)` / `var(--accent-light)`.

## Files to create
- None.

## New dependencies
No new dependencies. `werkzeug.security` and `flask` are already pinned in `requirements.txt`.

## Rules for implementation
- No SQLAlchemy or ORMs — raw `sqlite3` through `get_db()` only.
- Parameterised queries only (`?` placeholders); never f-strings or `%` formatting in SQL.
- Passwords hashed with `werkzeug.security.generate_password_hash`; never store or log the plaintext.
- Use CSS variables — never hardcode hex values in `style.css`.
- All templates extend `base.html`.
- Fill in the existing `/register` stub; do not restructure the app (no blueprints, no app factory,
  no Flask-Login, no `secret_key`/session work — that belongs to Step 3). The success message is carried
  by the `registered=1` query parameter, not `flash()`, precisely because there is no `secret_key` yet.
- Close every connection (`try` / `finally`, as in `db.py`) and `commit()` the insert.
- Validation happens server-side in `app.py`, in this order, returning the first failure as `error`:
  1. `name`, `email`, `password` all present after `.strip()` → "All fields are required."
  2. `email` contains a single `@` with text either side → "Enter a valid email address."
  3. `len(password) >= 8` → "Password must be at least 8 characters."
  4. `get_user_by_email(email)` is `None` → "An account with that email already exists."
- Normalise email with `.strip().lower()` before both the duplicate check and the insert; strip `name`.
  Do not strip or otherwise alter the password.
- Keep the duplicate-email check and the insert both present — also catch `sqlite3.IntegrityError`
  around the insert and surface the same "already exists" error, since the check-then-insert race is real.
- Re-render the form with HTTP 400 on validation failure; redirect with 302 on success.
- Keep the dev server on port 5001.

## Definition of done
Verified by running `python app.py` and visiting `http://127.0.0.1:5001`:
- [ ] `GET /register` still renders the form, unchanged visually.
- [ ] Submitting a valid new name/email/password redirects to `/login?registered=1`, and the login page
      shows the "Account created" banner styled with the accent colour.
- [ ] The new row exists with a hashed password:
      `sqlite3 spendly.db "SELECT name, email, substr(password_hash,1,7) FROM users"` shows `scrypt:`.
- [ ] Re-submitting the same email re-renders `/register` with "An account with that email already exists."
      and no second row is created.
- [ ] `Demo@Spendly.com` is also rejected as a duplicate (case-insensitive normalisation).
- [ ] Submitting an empty form shows "All fields are required."; `abc` as email shows the invalid-email
      error; a 5-character password shows the length error.
- [ ] After any validation error, the name and email fields still contain what was typed and the password
      field is empty.
- [ ] No `secret_key`, session, or `flash()` call was added, and `app.py` still has no blueprints.
- [ ] `grep -rn "SELECT\|INSERT" app.py database/db.py` shows every statement using `?` placeholders.
- [ ] App starts with no errors and `init_db()` / `seed_db()` still run once at import time.
