# 0.6 Accounts

**Release:** R0 · **Depends on:** 0.3 · **Covers:** A-02 (part) · **Estimate:** 2 days

## Goal
Local accounts with sign-in that lasts a working day, and a way to create the first admin from the CLI.

## Context — read first
- `analyzer/db/schema.py` (`users`), `analyzer/config/models.py` (`auth`), `api/main.py`

## Files
- create `analyzer/accounts.py` (create_user, verify_password, set_password)
- create `api/routes/auth.py` (`POST /auth/sign-in`, `POST /auth/sign-out`, `GET /auth/me`), `api/deps.py` (`current_user`)
- add the dependency `argon2-cffi` and `pyjwt` to `pyproject.toml`
- create `tests/api/test_auth.py`, `tests/unit/test_accounts.py`

## Steps
1. Hash passwords with argon2. Never store or log a plain password.
2. Sign-in returns an HTTP-only, `SameSite=Lax` cookie holding a signed token (HS256, `auth.secret_key`) that
   expires after `auth.session_hours`. `Secure` is set when the request is HTTPS.
3. `current_user` dependency: reads the cookie, verifies it, loads the user; 401 with a JSON error otherwise.
4. Error shape for every API error from now on: `{error: {code: str, message: str}}`. Wrong email or password
   both answer `401 INVALID_CREDENTIALS` (never say which one was wrong).
5. `create_user(conn, email, name, password, is_superuser=False)`; emails stored lower-case; duplicates raise `UserExistsError`.

## Do not
- put the token in local storage or in a response body.
- add roles yet (task 6.1).

## Passing criteria
1. `pytest tests/api/test_auth.py tests/unit/test_accounts.py -q` passes with tests for: correct sign-in sets the cookie;
   wrong password and unknown email give the same 401 body; `/auth/me` without a cookie is 401; an expired token is 401;
   sign-out clears the cookie; the stored hash is not the password.
2. `grep -rn "password" api analyzer | grep -i log` finds no logging of a password (show the command output).
3. `mypy analyzer api` passes.
