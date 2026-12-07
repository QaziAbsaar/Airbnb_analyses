import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings


@pytest.fixture
def settings(tmp_path):
    return Settings(database_url=f"sqlite:///{tmp_path}/test.db", media_root=str(tmp_path / "media"),
                    staff_password="pw", secret_key="k" * 32, redis_url=None)


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def anon(app):
    return TestClient(app)


@pytest.fixture
def client(app):
    c = TestClient(app)
    assert c.post("/auth/login", json={"password": "pw"}).status_code == 200
    return c


def _vision_fixtures():
    """Load the vision package's test helpers (synthetic textured rooms) under a unique module name."""
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "vision" / "tests" / "conftest.py"
    spec = importlib.util.spec_from_file_location("vision_fixtures", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vision = _vision_fixtures()


def png_bytes(seed: int = 1, w: int = 1280, h: int = 720) -> bytes:
    import cv2

    return cv2.imencode(".png", vision.make_scene(seed=seed, w=w, h=h))[1].tobytes()


@pytest.fixture
def make_room(client):
    def _make(name="Room 101", refs=("bed",)):
        room = client.post("/rooms", json={"name": name}).json()
        for i, v in enumerate(refs):
            r = client.put(f"/rooms/{room['id']}/references/{v}", files={"image": (f"{v}.png", png_bytes(i + 1), "image/png")})
            assert r.status_code == 200, r.text
        return room
    return _make
