"""Creating employees from the form, and positions with or without a department."""
import pytest

from app.api.endpoints import positions as positions_endpoint

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def no_skill_generation(monkeypatch):
    """Creating a position starts ESCO + Gemini skill generation; not needed here."""
    monkeypatch.setattr(positions_endpoint, "_generate_skills_background", lambda **kwargs: None)


# ─── Employees ───────────────────────────────────────────────────────────────

def test_create_employee_gets_an_employee_number(client, factory, hr_headers):
    position = factory.position()

    response = client.post(
        "/employees/",
        json={"first_name": "Sam", "last_name": "Lee", "email": "sam.lee@example.com", "position_id": position.id},
        headers=hr_headers,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["employee_number"] == f"EMP{body['id']:04d}"


def test_two_employees_get_different_numbers(client, factory, hr_headers):
    position = factory.position()
    numbers = {
        client.post(
            "/employees/",
            json={"first_name": "A", "last_name": str(n), "email": f"a{n}@example.com", "position_id": position.id},
            headers=hr_headers,
        ).json()["employee_number"]
        for n in range(2)
    }

    assert len(numbers) == 2


def _new(position, **changes):
    return {"first_name": "A", "last_name": "B", "email": "a@example.com", "position_id": position.id, **changes}


def test_duplicate_email_or_phone_is_a_conflict(client, factory, hr_headers):
    position = factory.position()
    post = lambda **changes: client.post("/employees/", json=_new(position, **changes), headers=hr_headers)  # noqa: E731

    first = post(phone="123")
    assert first.status_code == 201
    assert post(email="A@example.com").status_code == 409
    assert post(email="b@example.com", phone="123").status_code == 409

    second = post(email="b@example.com", phone="456")
    path = f"/employees/{second.json()['id']}"
    assert client.put(path, json={"email": "a@example.com"}, headers=hr_headers).status_code == 409
    # Saving the form with their own values is fine
    assert client.put(path, json={"email": "b@example.com", "phone": "456"}, headers=hr_headers).status_code == 200


def test_several_employees_can_have_no_phone(client, factory, hr_headers):
    position = factory.position()
    responses = [
        client.post("/employees/", json=_new(position, email=f"{n}@example.com", phone=" "), headers=hr_headers)
        for n in range(2)
    ]

    assert [(r.status_code, r.json()["phone"]) for r in responses] == [(201, None)] * 2


def test_employee_with_unknown_position_is_404(client, factory, hr_headers):
    body = {**_new(factory.position()), "position_id": 999999}

    assert client.post("/employees/", json=body, headers=hr_headers).status_code == 404


# ─── Positions ───────────────────────────────────────────────────────────────

def test_create_position_without_a_department(client, hr_headers):
    response = client.post("/positions/", json={"title": "Port Consultant"}, headers=hr_headers)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["department_id"] is None
    assert body["department"] is None


def test_create_position_with_explicit_null_department(client, hr_headers):
    response = client.post(
        "/positions/", json={"title": "Port Advisor", "department_id": None}, headers=hr_headers
    )

    assert response.status_code == 201, response.text
    assert response.json()["department_id"] is None


def test_create_position_with_unknown_department_is_404(client, hr_headers):
    response = client.post(
        "/positions/", json={"title": "Port Advisor", "department_id": 999999}, headers=hr_headers
    )

    assert response.status_code == 404


def test_department_can_be_removed_from_a_position(client, factory, hr_headers):
    position = factory.position()
    assert position.department_id is not None

    response = client.put(f"/positions/{position.id}", json={"department_id": None}, headers=hr_headers)

    assert response.status_code == 200, response.text
    assert response.json()["department_id"] is None
