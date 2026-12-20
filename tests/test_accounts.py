import pytest


@pytest.fixture
def registered(client):
    """A registered user; the client is logged out afterwards."""
    credentials = {"email": "user@example.com", "password": "s3cret-pass"}
    client.post("/accounts/register", data=credentials)
    client.post("/accounts/logout")
    return credentials


def test_profile_requires_login(client):
    response = client.get("/accounts/profile")
    assert response.status_code == 302
    assert "/accounts/login" in response.headers["Location"]


def test_register_login_logout(client):
    credentials = {"email": "user@example.com", "password": "s3cret-pass"}

    response = client.post("/accounts/register", data=credentials)
    assert response.status_code == 302  # registered and logged in
    assert client.get("/accounts/profile").status_code == 200

    client.post("/accounts/logout")
    assert client.get("/accounts/profile").status_code == 302

    bad = client.post("/accounts/login", data={**credentials, "password": "wrong"})
    assert bad.status_code == 200  # form re-rendered with an error

    good = client.post("/accounts/login", data=credentials)
    assert good.status_code == 302
    assert client.get("/accounts/profile").status_code == 200


def test_duplicate_email_rejected(client, registered):
    again = client.post("/accounts/register", data=registered)
    assert again.status_code == 200
    assert b"already registered" in again.data


def test_logout_rejects_get(client):
    assert client.get("/accounts/logout").status_code == 405


@pytest.mark.parametrize(
    "target",
    [
        "//evil.com",
        "/\\evil.com",
        "/\t/evil.com",
        "https://evil.com",
    ],
)
def test_login_rejects_unsafe_next(client, registered, target):
    response = client.post(
        "/accounts/login",
        query_string={"next": target},
        data=registered,
    )
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_login_follows_safe_next(client, registered):
    response = client.post(
        "/accounts/login",
        query_string={"next": "/accounts/profile"},
        data=registered,
    )
    assert response.headers["Location"] == "/accounts/profile"
