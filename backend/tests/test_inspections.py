def test_video_upload_extracts_keyframes(client, make_room, upload_video):
    room = make_room(refs=("bed",))  # reference seed 1
    insp = upload_video(room["id"], "before", seeds=[1])
    assert insp["status"] == "done" and insp["missing_views"] == [] and insp["stage"] == "before"
    assert [k["view_id"] for k in insp["keyframes"]] == ["bed"]
    assert client.get(insp["keyframes"][0]["url"]).status_code == 200


def test_missing_view_needs_recapture(make_room, upload_video):
    room = make_room(refs=("bed", "desk"))  # seeds 1, 2
    insp = upload_video(room["id"], "after", seeds=[1])
    assert insp["status"] == "needs_recapture" and insp["missing_views"] == ["desk"]


def test_corrupt_video_fails(client, make_room):
    room = make_room(refs=("bed",))
    r = client.post(f"/rooms/{room['id']}/inspections", data={"stage": "before"},
                    files={"video": ("v.mp4", b"not a video", "video/mp4")})
    insp = client.get(f"/inspections/{r.json()['id']}").json()
    assert insp["status"] == "failed" and insp["error"]


def test_bad_stage_rejected(client, make_room, tmp_path):
    room = make_room(refs=("bed",))
    r = client.post(f"/rooms/{room['id']}/inspections", data={"stage": "during"},
                    files={"video": ("v.mp4", b"x", "video/mp4")})
    assert r.status_code == 422


def test_room_without_references_409(client, make_room):
    room = make_room(refs=())
    r = client.post(f"/rooms/{room['id']}/inspections", data={"stage": "before"},
                    files={"video": ("v.mp4", b"x", "video/mp4")})
    assert r.status_code == 409


def test_unknown_inspection_404(client):
    assert client.get("/inspections/999").status_code == 404
