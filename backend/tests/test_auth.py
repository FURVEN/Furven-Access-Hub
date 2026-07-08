from tests.conftest import ADMIN, USER


def test_admin_login_success(client):
    res = client.post("/api/auth/login", json=ADMIN)
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == ADMIN["email"]
    assert body["role"] == "ADMIN"
    assert "furven_access_token" in res.cookies


def test_user_login_success(client):
    res = client.post("/api/auth/login", json=USER)
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == USER["email"]
    assert body["role"] == "USER"
    assert "furven_access_token" in res.cookies


def test_get_current_user_success(user_client):
    res = user_client.get("/api/auth/me")
    assert res.status_code == 200
    body = res.json()
    assert body["email"] == USER["email"]
    assert body["role"] == "USER"


def test_unauthenticated_current_user_fails(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_invalid_login_fails(client):
    res = client.post(
        "/api/auth/login",
        json={"email": USER["email"], "password": "wrong-password"},
    )
    assert res.status_code == 401
    assert "furven_access_token" not in res.cookies

    res = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "whatever123"},
    )
    assert res.status_code == 401
