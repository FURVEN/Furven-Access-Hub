from tests.conftest import USER, get_ids, login


def test_user_cannot_call_admin_apis(user_client):
    assert user_client.get("/api/admin/users").status_code == 403
    assert user_client.get("/api/admin/services").status_code == 403
    assert user_client.get("/api/admin/licenses").status_code == 403
    assert (
        user_client.post(
            "/api/admin/licenses/grant", json={"user_id": 2, "service_id": 2}
        ).status_code
        == 403
    )
    assert (
        user_client.post(
            "/api/admin/licenses/revoke", json={"license_id": 1}
        ).status_code
        == 403
    )


def test_admin_can_access_admin_apis(admin_client):
    users = admin_client.get("/api/admin/users")
    assert users.status_code == 200
    assert {u["email"] for u in users.json()} >= {"admin@example.com", "user@example.com"}

    services = admin_client.get("/api/admin/services")
    assert services.status_code == 200
    assert {s["code"] for s in services.json()} == {
        "RECEIPT_OCR",
        "RPA_MONITOR",
        "PROMPT_GENERATOR",
    }

    licenses = admin_client.get("/api/admin/licenses")
    assert licenses.status_code == 200
    assert len(licenses.json()) >= 1  # seeded Receipt OCR license


def test_admin_can_grant_license(admin_client):
    users, services = get_ids(admin_client)
    res = admin_client.post(
        "/api/admin/licenses/grant",
        json={"user_id": users[USER["email"]], "service_id": services["RPA_MONITOR"]},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "ACTIVE"
    assert body["user"]["email"] == USER["email"]
    assert body["service"]["code"] == "RPA_MONITOR"

    # The grant takes effect for the user immediately.
    login(admin_client, USER)
    assert admin_client.get("/api/access/check/RPA_MONITOR").json()["allowed"] is True


def test_admin_can_revoke_license(admin_client):
    licenses = admin_client.get("/api/admin/licenses").json()
    seeded = next(
        lic
        for lic in licenses
        if lic["user"]["email"] == USER["email"] and lic["service"]["code"] == "RECEIPT_OCR"
    )
    res = admin_client.post("/api/admin/licenses/revoke", json={"license_id": seeded["id"]})
    assert res.status_code == 200
    assert res.json()["status"] == "REVOKED"

    # The revoke takes effect for the user immediately.
    login(admin_client, USER)
    assert admin_client.get("/api/access/check/RECEIPT_OCR").json()["allowed"] is False
    assert admin_client.get("/api/me/services").json() == []
