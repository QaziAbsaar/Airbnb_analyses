def test_wrong_password(anon):
    assert anon.post("/auth/login", json={"password": "nope"}).status_code == 401


def test_login_me_logout(client):
    assert client.get("/auth/me").json() == {"staff": True}
    client.post("/auth/logout")
    assert client.get("/auth/me").status_code == 401


def test_health_is_public(anon):
    assert anon.get("/health").json() == {"ok": True}


def test_routes_require_login(anon):
    for path in ["/rooms", "/inspections/1", "/comparisons/1", "/media/x.jpg"]:
        assert anon.get(path).status_code == 401, path
