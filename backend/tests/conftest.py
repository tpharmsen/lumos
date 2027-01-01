import socket
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from fakes import FakeLamp

from lumos.auth import hash_password
from lumos.config import Settings
from lumos.migrate import migrate
from lumos.services import Services, open_services

PASSWORD = "correct horse"


@pytest.fixture(scope="session")
def password_hash() -> str:
    return hash_password(PASSWORD, iterations=100_000)


@pytest.fixture
def port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.2", 0))
        return int(probe.getsockname()[1])


@pytest.fixture
def fakes(port: int) -> Iterator[list[FakeLamp]]:
    lamps = [
        FakeLamp("127.0.0.2", port, "aaaaaaaaaaa1", 11),
        FakeLamp("127.0.0.3", port, "aaaaaaaaaaa2", 11),
    ]
    yield lamps
    for lamp in lamps:
        lamp.close()


@pytest.fixture
def settings(tmp_path: Path, password_hash: str, port: int) -> Settings:
    return Settings(
        _env_file=None,
        password_hash=password_hash,
        session_secret="s" * 32,
        data_dir=tmp_path / "data",
        lan_subnet="127.0.0.0/29",
        wiz_port=port,
        latitude=52.37,
        longitude=4.90,
    )


@pytest.fixture
async def services(settings: Settings, fakes: list[FakeLamp]) -> AsyncIterator[Services]:
    migrate(settings.database_path)
    async with open_services(settings) as opened:
        assert await opened.lamps.scan() == 2
        yield opened
