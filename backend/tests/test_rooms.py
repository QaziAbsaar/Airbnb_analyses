from conftest import png_bytes


def test_create_list_get_room(client):
    r = client.post("/rooms", json={"name": "Room 101", "inventory": ["tv", "kettle"]})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert [x["name"] for x in client.get("/rooms").json()] == ["Room 101"]
    got = client.get(f"/rooms/{rid}").json()
    assert got["inventory"] == ["tv", "kettle"] and got["references"] == []
    assert client.get("/rooms/999").status_code == 404


def test_reference_upload_and_media(client, make_room):
    room = make_room(refs=("bed",))
    refs = client.get(f"/rooms/{room['id']}").json()["references"]
    assert [x["view_id"] for x in refs] == ["bed"]
    img = client.get(refs[0]["url"])
    assert img.status_code == 200 and img.content == png_bytes(1)
    # re-upload replaces
    client.put(f"/rooms/{room['id']}/references/bed", files={"image": ("b.png", png_bytes(7), "image/png")})
    refs = client.get(f"/rooms/{room['id']}").json()["references"]
    assert len(refs) == 1 and client.get(refs[0]["url"]).content == png_bytes(7)


def test_bad_view_id_rejected(client, make_room):
    room = make_room(refs=())
    for bad in ["..%2Fx", "A B", "x" * 41]:
        r = client.put(f"/rooms/{room['id']}/references/{bad}", files={"image": ("a.png", png_bytes(), "image/png")})
        assert r.status_code in (404, 422), bad


def test_non_image_rejected(client, make_room):
    room = make_room(refs=())
    r = client.put(f"/rooms/{room['id']}/references/bed", files={"image": ("a.png", b"not an image", "image/png")})
    assert r.status_code == 422


def test_media_traversal_blocked(client, settings, tmp_path):
    (tmp_path / "secret.txt").write_text("top secret")
    for path in ["/media/../secret.txt", "/media/%2e%2e/secret.txt", "/media/..%2Fsecret.txt", "/media//etc/passwd"]:
        r = client.get(path)
        assert r.status_code == 404 and b"top secret" not in r.content, path


def test_media_requires_login(anon):
    assert anon.get("/media/rooms/1/bed.jpg").status_code == 401
