from collections.abc import Iterator

import pytest
from conftest import PASSWORD
from fakes import FakeLamp
from fastapi.testclient import TestClient

from lumos.app import create_app
from lumos.config import Settings

ORIGIN = {"Origin": "http://testserver"}
ALL = {"type": "all"}


@pytest.fixture
def anonymous(settings: Settings, fakes: list[FakeLamp]) -> Iterator[TestClient]:
    settings.cookie_secure = False
    with TestClient(create_app(settings), headers=ORIGIN) as client:
        yield client


@pytest.fixture
def client(anonymous: TestClient) -> TestClient:
    assert anonymous.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    scan = anonymous.post("/api/lamps/scan").json()
    assert scan == {"found": 2, "subnet": "127.0.0.0/29"}
    return anonymous


def test_requires_login_and_same_origin(anonymous: TestClient) -> None:
    assert anonymous.get("/api/lamps").status_code == 401
    assert anonymous.post("/api/auth/login", json={"password": "no"}).status_code == 401
    anonymous.post("/api/auth/login", json={"password": PASSWORD})
    body = {"target": ALL, "light": {"on": False}}
    response = anonymous.post("/api/lamps/control", json=body, headers={"Origin": "http://evil"})
    assert response.status_code == 403


def test_control_rooms_and_names(client: TestClient, fakes: list[FakeLamp]) -> None:
    home = client.get("/api/lamps").json()
    # Both lamps share a WiZ room.
    assert [room["name"] for room in home["rooms"]] == ["Room 1"]
    assert [lamp["light"]["temp"] for lamp in home["lamps"]] == [2700, 2700]
    room = home["rooms"][0]["id"]

    target = {"type": "room", "id": str(room)}
    body = {"target": target, "light": {"color": "#ff0000", "brightness": 30}}
    assert client.post("/api/lamps/control", json=body).json() == {"failed": []}
    assert [lamp.pilot["r"] for lamp in fakes] == [255, 255]

    path = f"/api/lamps/{fakes[0].mac}"
    assert client.patch(path, json={"name": "Desk"}).status_code == 204
    assert client.get("/api/lamps").json()["lamps"][0]["room_id"] == room
    assert client.delete(f"/api/rooms/{room}").status_code == 409
    client.patch(path, json={"room_id": None})
    lamps = {lamp["name"]: lamp["room_id"] for lamp in client.get("/api/lamps").json()["lamps"]}
    assert lamps["Desk"] is None


def test_unanswering_lamp(client: TestClient, fakes: list[FakeLamp]) -> None:
    fakes[0].online = False
    body = {"target": ALL, "light": {"on": False}}
    assert client.post("/api/lamps/control", json=body).json() == {"failed": ["Lamp 1"]}
    assert client.get("/api/lamps").json()["lamps"][0]["light"] is None
    assert client.post("/api/presets", json={"name": "p", "target": ALL}).status_code == 502


def test_identify_puts_the_lamp_back(client: TestClient, fakes: list[FakeLamp]) -> None:
    assert client.post(f"/api/lamps/{fakes[0].mac}/identify").status_code == 204
    assert fakes[0].pilot["temp"] == 2700
    assert fakes[0].pilot["dimming"] == 50
    assert fakes[0].pilot["state"] is True


def test_presets_and_schedules(client: TestClient, fakes: list[FakeLamp]) -> None:
    assert client.post("/api/presets", json={"name": "Evening", "target": ALL}).status_code == 204
    preset = client.get("/api/presets").json()[0]["id"]
    client.post("/api/lamps/control", json={"target": ALL, "light": {"scene": 4}})
    client.post(f"/api/presets/{preset}/apply")
    assert [lamp.pilot["sceneId"] for lamp in fakes] == [0, 0]

    schedule = {
        "name": "Dusk",
        "days": [0],
        "trigger": "sunset",
        "action": {"type": "preset", "preset_id": preset},
        "target": ALL,
    }
    assert client.post("/api/schedules", json=schedule).status_code == 204
    assert client.get("/api/schedules").json()["items"][0]["next_run"]
    assert client.delete(f"/api/presets/{preset}").status_code == 409


def test_gradients(client: TestClient, fakes: list[FakeLamp]) -> None:
    spec = {
        "name": "Dawn",
        "stops": [{"color": "#0000ff"}, {"color": "#ff0000", "seconds": 600}],
        "ending": "restore",
    }
    assert client.post("/api/gradients", json=spec).status_code == 204
    gradient = client.get("/api/gradients").json()[-1]["id"]
    assert client.post(f"/api/gradients/{gradient}/start", json={"target": ALL}).status_code == 204
    run = client.get("/api/gradients/runs").json()[0]
    assert (run["name"], len(run["lamps"])) == ("Dawn", 2)
    assert client.delete(f"/api/gradients/runs/{run['id']}").status_code == 204
    assert [lamp.pilot["temp"] for lamp in fakes] == [2700, 2700]
