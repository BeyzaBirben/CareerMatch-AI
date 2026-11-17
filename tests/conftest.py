import shutil
import socket
from pathlib import Path
from typing import NoReturn

import pytest


@pytest.fixture
def dataset_dir(tmp_path: Path) -> Path:
    source = Path(__file__).parent / "fixtures" / "dataset"
    destination = tmp_path / "dataset"
    shutil.copytree(source, destination)
    return destination


@pytest.fixture
def offline_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("External network access is forbidden in dataset tests.")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
