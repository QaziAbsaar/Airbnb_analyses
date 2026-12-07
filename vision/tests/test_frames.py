import pytest

from roomcheck.frames import sample_frames


def test_samples_at_requested_rate(tmp_path, scene, write_video):
    p = tmp_path / "v.mp4"
    write_video(p, [scene(seed=0)] * 60, fps=30)  # 2.0 s
    out = sample_frames(p, fps=5)
    assert len(out) == 10
    assert all(b.t > a.t for a, b in zip(out, out[1:]))
    assert out[0].image.shape == (720, 1280, 3)


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        sample_frames(tmp_path / "nope.mp4")


def test_unreadable_file_raises(tmp_path):
    p = tmp_path / "bad.mp4"
    p.write_bytes(b"not a video")
    with pytest.raises(ValueError):
        sample_frames(p)


def test_large_frames_are_capped(tmp_path, scene, write_video):
    import cv2
    from roomcheck.config import FRAME_MAX_SIDE
    p = tmp_path / "4k.mp4"
    write_video(p, [cv2.resize(scene(), (3840, 2160))] * 4, fps=4)
    out = sample_frames(p, fps=4)
    assert len(out) == 4 and max(out[0].image.shape[:2]) == FRAME_MAX_SIDE
