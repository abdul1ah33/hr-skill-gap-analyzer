"""Employee logins: links from HR, passwords, login lock and sessions."""
from datetime import UTC, datetime, timedelta

import pytest

from app.core import config
from app.core.security import create_access_token, hash_password
from app.models.account_link import AccountLink
from app.models.employee import Employee
from app.models.user import User

pytestmark = pytest.mark.integration

PASSWORD = "a-good-password"


@pytest.fixture
def employee(factory):
    factory.role("Employee")
    return factory.employee()


def _link(client, employee, hr_headers) -> dict:
    response = client.post(f"/employees/{employee.id}/account-link", headers=hr_headers)
    assert response.status_code == 201, response.text
    return response.json()


def _accept(client, token, **body):
    return client.post("/auth/account-link/accept", json={"token": token, "password": PASSWORD, **body})


def _login(client, login, password=PASSWORD):
    return client.post("/auth/login", json={"login": login, "password": password})


def _bearer(response) -> dict:
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# ─── Links ───────────────────────────────────────────────────────────────────

def test_public_signup_is_gone(client, employee):
    response = client.post("/auth/signup", json={"email": employee.email, "username": "x", "password": PASSWORD})

    assert response.status_code == 404


def test_only_hr_can_create_links(client, factory, employee):
    path = f"/employees/{employee.id}/account-link"

    assert client.post(path).status_code == 401
    assert client.post(path, headers=factory.auth_headers(factory.user(employee=employee))).status_code == 403


def test_invite_creates_the_login(client, db, employee, hr_headers):
    link = _link(client, employee, hr_headers)
    assert link["purpose"] == "invite"
    assert db.query(AccountLink).one().token_hash != link["token"]

    info = client.post("/auth/account-link/check", json={"token": link["token"]}).json()
    assert info == {"purpose": "invite", "first_name": employee.first_name, "username": None}

    accepted = _accept(client, link["token"], username="Sam.Lee")
    assert accepted.status_code == 200, accepted.text
    assert client.get("/me/profile", headers=_bearer(accepted)).json()["id"] == employee.id

    assert _login(client, "sam.lee").status_code == 200
    assert _login(client, employee.email.upper()).status_code == 200
    account = client.get(f"/employees/{employee.id}", headers=hr_headers).json()["account"]
    assert account["username"] == "Sam.Lee"


def test_a_link_works_once(client, employee, hr_headers):
    token = _link(client, employee, hr_headers)["token"]
    _accept(client, token, username="samlee")

    assert _accept(client, token, username="other").status_code == 410
    assert client.post("/auth/account-link/check", json={"token": token}).status_code == 410


def test_expired_replaced_and_unknown_links_are_refused(client, db, employee, hr_headers):
    old = _link(client, employee, hr_headers)["token"]
    new = _link(client, employee, hr_headers)["token"]
    assert _accept(client, old, username="samlee").status_code == 410

    db.query(AccountLink).update({"expires_at": datetime.now(UTC) - timedelta(minutes=1)})
    assert _accept(client, new, username="samlee").status_code == 410
    assert _accept(client, "made-up", username="samlee").status_code == 410


@pytest.mark.parametrize("body, status", [
    ({"username": "samlee", "password": "short"}, 422),
    ({"username": "samlee", "password": "x" * 73}, 422),
    ({"username": "someone@example.com"}, 422),
    ({}, 422),
    ({"username": "TAKEN"}, 409),
])
def test_bad_credentials_are_refused_and_the_link_survives(client, db, factory, employee, hr_headers, body, status):
    factory.user().username = "taken"
    db.flush()
    token = _link(client, employee, hr_headers)["token"]

    assert _accept(client, token, **body).status_code == status
    assert _accept(client, token, username="samlee").status_code == 200


def test_reset_link_changes_the_password_and_ends_old_sessions(client, db, factory, employee, hr_headers):
    user = factory.user(employee=employee)
    old_token = create_access_token(user.id, "Employee")
    link = _link(client, employee, hr_headers)
    assert link["purpose"] == "reset"

    # Tokens are timed in whole seconds; make the old one clearly older
    accepted = _accept(client, link["token"])
    user.password_changed_at += timedelta(seconds=2)
    db.flush()

    assert accepted.status_code == 200
    assert client.get("/me/profile", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    assert _login(client, user.username, "password").status_code == 401
    assert _login(client, user.username).status_code == 200


# ─── Login lock and password change ──────────────────────────────────────────

def test_wrong_passwords_lock_the_account_for_a_while(client, db, factory):
    user = factory.user()
    for _ in range(config.LOGIN_MAX_ATTEMPTS):
        assert _login(client, user.username, "wrong").status_code == 401

    # Even the right password has to wait
    assert _login(client, user.username, "password").status_code == 429

    user.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()
    assert _login(client, user.username, "password").status_code == 200


def test_a_correct_login_resets_the_count(client, factory):
    user = factory.user()
    for _ in range(2):
        for _ in range(config.LOGIN_MAX_ATTEMPTS - 1):
            _login(client, user.username, "wrong")
        assert _login(client, user.username, "password").status_code == 200


def test_reset_link_unlocks_the_account(client, db, factory, employee, hr_headers):
    user = factory.user(employee=employee)
    user.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    db.flush()

    _accept(client, _link(client, employee, hr_headers)["token"])

    assert _login(client, user.username).status_code == 200


def test_change_password(client, factory):
    user = factory.user()
    headers = factory.auth_headers(user)
    change = lambda current: client.post(  # noqa: E731
        "/auth/change-password", headers=headers, json={"current_password": current, "new_password": PASSWORD},
    )

    assert change("wrong").status_code == 400
    changed = change("password")
    assert changed.status_code == 200
    # The returned token keeps this browser signed in
    assert client.post("/auth/refresh", headers=_bearer(changed)).status_code == 200
    assert _login(client, user.username).status_code == 200


# ─── Sessions ────────────────────────────────────────────────────────────────

def test_refresh_renews_a_session_until_the_maximum(client, factory):
    user = factory.user()
    now = int(datetime.now(UTC).timestamp())

    def refresh(hours_ago):
        token = create_access_token(user.id, "Employee", logged_in_at=now - int(hours_ago * 3600))
        return client.post("/auth/refresh", headers={"Authorization": f"Bearer {token}"})

    first = refresh(config.SESSION_MAX_HOURS - 0.1)
    assert first.status_code == 200
    assert refresh(config.SESSION_MAX_HOURS + 0.1).status_code == 401
    assert client.post("/auth/refresh").status_code == 401


# ─── Employee changes ────────────────────────────────────────────────────────

def test_deleting_an_employee_deletes_their_login(client, db, factory, employee, hr_headers):
    user_id = factory.user(employee=employee).id
    employee_id = employee.id
    _link(client, employee, hr_headers)

    assert client.delete(f"/employees/{employee_id}", headers=hr_headers).status_code == 200

    db.expire_all()
    assert db.get(Employee, employee_id) is None
    assert db.get(User, user_id) is None


def test_deleting_an_employee_keeps_an_hr_login(client, db, factory, employee, hr_headers):
    user_id = factory.user("HR", employee).id

    client.delete(f"/employees/{employee.id}", headers=hr_headers)

    db.expire_all()
    assert db.get(User, user_id).employee_id is None


def test_the_login_email_follows_the_employee(client, factory, employee, hr_headers):
    factory.user(employee=employee).password_hash = hash_password(PASSWORD)

    client.put(f"/employees/{employee.id}", headers=hr_headers, json={"email": "new@example.com"})

    assert _login(client, "new@example.com").status_code == 200
