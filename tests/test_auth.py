def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_register_and_login_flow(client):
    res = client.post(
        "/register",
        data={
            "full_name": "New User",
            "email": "newuser@example.com",
            "password": "StrongPassword123",
            "confirm_password": "StrongPassword123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Welcome to Automated Email Reporter" in res.data

    # Logout
    res = client.post("/logout", follow_redirects=True)
    assert res.status_code == 200
    assert b"You have been signed out" in res.data

    # Login with wrong password
    res = client.post(
        "/login",
        data={"email": "newuser@example.com", "password": "WrongPassword"},
        follow_redirects=True,
    )
    assert b"Invalid email address or password" in res.data

    # Login with correct password
    res = client.post(
        "/login",
        data={"email": "newuser@example.com", "password": "StrongPassword123"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"7-Day Reporting Activity" in res.data


def test_protected_routes_require_login(client):
    for route in ("/dashboard", "/data-sources", "/reports", "/recipients", "/schedules", "/history", "/settings"):
        res = client.get(route)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]
