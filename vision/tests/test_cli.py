import cv2

from roomcheck.cli import main


def _run(tmp_path, refs):
    return main(["keyframes", "--video", str(tmp_path / "v.mp4"), "--refs", str(refs), "--out", str(tmp_path / "out")])


def test_cli_writes_keyframes(tmp_path, scene, write_video):
    refs = tmp_path / "refs"
    refs.mkdir()
    cv2.imwrite(str(refs / "bed.png"), scene(seed=1))
    write_video(tmp_path / "v.mp4", [scene(seed=1)] * 30)
    assert _run(tmp_path, refs) == 0 and (tmp_path / "out" / "bed.jpg").exists()


def test_cli_missing_views_exit_code(tmp_path, scene, write_video, capsys):
    refs = tmp_path / "refs"
    refs.mkdir()
    cv2.imwrite(str(refs / "bath.png"), scene(seed=3))
    write_video(tmp_path / "v.mp4", [scene(seed=1)] * 30)
    assert _run(tmp_path, refs) == 2 and "missing: bath" in capsys.readouterr().out


def test_cli_bad_input_exit_code(tmp_path, scene):
    refs = tmp_path / "refs"
    refs.mkdir()
    cv2.imwrite(str(refs / "bed.png"), scene(seed=1))
    assert _run(tmp_path, refs) == 1  # video does not exist


def test_cli_unreadable_ref_reported_missing(tmp_path, scene, write_video, capsys):
    refs = tmp_path / "refs"
    refs.mkdir()
    cv2.imwrite(str(refs / "bed.png"), scene(seed=1))
    (refs / "bath.jpg").write_bytes(b"corrupt")
    (refs / "desk.heic").write_bytes(b"heic-bytes")
    write_video(tmp_path / "v.mp4", [scene(seed=1)] * 30)
    assert _run(tmp_path, refs) == 2
    out, err = capsys.readouterr()
    assert "missing: bath,desk" in out and "bath.jpg" in err and "desk.heic" in err
