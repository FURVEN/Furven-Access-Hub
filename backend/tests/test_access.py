from tests.conftest import USER, get_ids, login


def test_user_sees_only_licensed_services(user_client):
    res = user_client.get("/api/me/services")
    assert res.status_code == 200
    codes = [svc["code"] for svc in res.json()]
    assert codes == ["RECEIPT_OCR"]


def test_user_can_access_receipt_ocr(user_client):
    res = user_client.get("/api/access/check/RECEIPT_OCR")
    assert res.status_code == 200
    assert res.json()["allowed"] is True


def test_user_cannot_access_rpa_monitor(user_client):
    res = user_client.get("/api/access/check/RPA_MONITOR")
    assert res.status_code == 200
    body = res.json()
    assert body["allowed"] is False
    assert body["reason"] == "No license for this service"


def test_user_cannot_access_prompt_generator(user_client):
    res = user_client.get("/api/access/check/PROMPT_GENERATOR")
    assert res.status_code == 200
    assert res.json()["allowed"] is False


def test_unknown_service_returns_clear_denial(user_client):
    res = user_client.get("/api/access/check/NO_SUCH_SERVICE")
    assert res.status_code == 200
    body = res.json()
    assert body == {
        "service_code": "NO_SUCH_SERVICE",
        "allowed": False,
        "reason": "Service not found",
    }


def test_revoked_license_denies_access(admin_client):
    users, services = get_ids(admin_client)
    grant = admin_client.post(
        "/api/admin/licenses/grant",
        json={"user_id": users[USER["email"]], "service_id": services["RPA_MONITOR"]},
    )
    assert grant.status_code == 201
    revoke = admin_client.post(
        "/api/admin/licenses/revoke", json={"license_id": grant.json()["id"]}
    )
    assert revoke.status_code == 200

    login(admin_client, USER)
    res = admin_client.get("/api/access/check/RPA_MONITOR")
    body = res.json()
    assert body["allowed"] is False
    assert body["reason"] == "License has been revoked"


def test_expired_license_denies_access(admin_client):
    users, services = get_ids(admin_client)
    grant = admin_client.post(
        "/api/admin/licenses/grant",
        json={
            "user_id": users[USER["email"]],
            "service_id": services["PROMPT_GENERATOR"],
            "expires_at": "2020-01-01T00:00:00Z",
        },
    )
    assert grant.status_code == 201
    assert grant.json()["status"] == "ACTIVE"  # status alone doesn't grant access

    login(admin_client, USER)
    res = admin_client.get("/api/access/check/PROMPT_GENERATOR")
    body = res.json()
    assert body["allowed"] is False
    assert body["reason"] == "License is expired"

    # An expired license must also not surface in the user's service list.
    codes = [svc["code"] for svc in admin_client.get("/api/me/services").json()]
    assert "PROMPT_GENERATOR" not in codes
