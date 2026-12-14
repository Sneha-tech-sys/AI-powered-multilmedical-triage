import uuid
import pytest


@pytest.mark.asyncio
async def test_auth_register_login_me(client):
    email = f"auth_test_{uuid.uuid4().hex[:8]}@example.com"
    password = "StrongPassword123!"

    reg_resp = await client.post(
        "/api/auth/register",
        json={
            "full_name": "Auth Test Patient",
            "email": email,
            "phone": "+919876500111",
            "password": password,
            "confirm_password": password,
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text
    reg_data = reg_resp.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == email

    login_resp = await client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    me_resp = await client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200, me_resp.text
    assert me_resp.json()["email"] == email
    assert me_resp.json()["full_name"] == "Auth Test Patient"
