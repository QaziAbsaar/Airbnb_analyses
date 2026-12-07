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
