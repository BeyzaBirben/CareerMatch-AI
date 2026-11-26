import shutil
import socket
from collections.abc import Callable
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


@pytest.fixture
def offline_provider_http(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    async def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("Provider tests require an injected HTTP transport.")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", forbidden)


@pytest.fixture
def pdf_factory() -> Callable[..., bytes]:
    import pymupdf

    def make(
        pages: tuple[str, ...] = (
            "Education\nComputer Engineering\n\nTechnical Skills\nPython, SQL, Docker, FastAPI",
        ),
        *,
        encrypted: bool = False,
        image_only: bool = False,
        columns: bool = False,
    ) -> bytes:
        with pymupdf.open() as document:
            if columns:
                page = document.new_page()
                for position, value in (
                    ((330, 60), "Experience\nBackend Development"),
                    ((50, 180), "Technical Skills\nPython SQL C++"),
                    ((330, 180), "Projects\nSynthetic portfolio"),
                    ((50, 60), "Education\nComputer Engineering"),
                    ((40, 25), "SYNTHETIC RESUME EDUCATION AND EXPERIENCE OVERVIEW"),
                ):
                    page.insert_text(position, value, fontsize=10)
            else:
                for value in pages:
                    page = document.new_page()
                    if image_only:
                        image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
                        image.clear_with(200)
                        page.insert_image(pymupdf.Rect(50, 50, 250, 250), pixmap=image)
                    elif value:
                        font = pymupdf.Font(
                            "cjk" if any(ord(char) > 255 for char in value) else "helv"
                        )
                        page.insert_font(fontname="synthetic", fontbuffer=font.buffer)
                        page.insert_text((50, 60), value, fontname="synthetic", fontsize=10)
            arguments = {"deflate": True, "garbage": 4}
            if encrypted:
                arguments.update(
                    encryption=pymupdf.PDF_ENCRYPT_AES_256,
                    owner_pw="synthetic-owner",
                    user_pw="synthetic-user",
                )
            return document.tobytes(**arguments)

    return make


@pytest.fixture
def docx_factory() -> Callable[..., bytes]:
    import io

    from docx import Document

    def make(
        paragraphs: tuple[str, ...] = (
            "Education",
            "Computer Engineering",
            "Technical Skills",
            "Python, SQL, Docker",
        ),
        *,
        table: bool = False,
        nested: bool = False,
        merged: bool = False,
        header: bool = False,
    ) -> bytes:
        document = Document()
        for paragraph in paragraphs:
            document.add_paragraph(paragraph)
        if table:
            document.add_paragraph("Before table")
            grid = document.add_table(rows=2, cols=2)
            grid.cell(0, 0).text = "Skills"
            grid.cell(0, 1).text = "Python, SQL, Docker"
            grid.cell(1, 0).text = "Education"
            grid.cell(1, 1).text = "Computer Engineering"
            document.add_paragraph("After table")
        if nested or merged:
            grid = document.add_table(rows=2, cols=2)
            if merged:
                grid.cell(0, 0).merge(grid.cell(0, 1)).text = "Merged synthetic cell"
            if nested:
                inner = grid.cell(1, 0).add_table(rows=1, cols=1)
                inner.cell(0, 0).text = "Nested synthetic content"
        if header:
            document.sections[0].header.paragraphs[0].text = "Synthetic header content"
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    return make


@pytest.fixture
def rewrite_docx() -> Callable[..., bytes]:
    import io
    from zipfile import ZIP_DEFLATED, ZipFile

    def rewrite(
        data: bytes,
        *,
        replacements: dict[str, bytes] | None = None,
        additions: dict[str, bytes] | None = None,
    ) -> bytes:
        buffer = io.BytesIO()
        with ZipFile(io.BytesIO(data)) as source, ZipFile(buffer, "w", ZIP_DEFLATED) as target:
            for name in source.namelist():
                target.writestr(name, (replacements or {}).get(name, source.read(name)))
            for name, payload in (additions or {}).items():
                target.writestr(name, payload)
        raw = buffer.getvalue()
        for name in additions or {}:
            if "\\" in name:
                raw = raw.replace(name.replace("\\", "/").encode(), name.encode())
        return raw

    return rewrite


@pytest.fixture
def semantic_backend():
    import hashlib
    import re

    import numpy as np

    from careermatch.matching.embeddings.config import MODEL_REVISION

    class FakeTokenizer:
        is_fast = True
        special_tokens = 2

        def __call__(self, text, **kwargs):
            matches = list(re.finditer(r"\w+|[^\w\s]", text))
            result = {"input_ids": list(range(len(matches)))}
            if kwargs.get("add_special_tokens", True):
                result["input_ids"] += [0] * self.special_tokens
            if kwargs.get("return_offsets_mapping"):
                result["offset_mapping"] = [match.span() for match in matches]
            return result

    class FakeBackend:
        real_model = False
        embedding_dimension = 384
        max_sequence_length = 512
        model_revision = MODEL_REVISION

        def __init__(self):
            self.tokenizer = FakeTokenizer()
            self.calls = []
            self.mode = "normal"
            self.provided_vectors = None

        def encode(self, texts, *, batch_size):
            self.calls.append(tuple(texts))
            if self.provided_vectors is not None:
                return self.provided_vectors.copy()
            result = np.zeros((len(texts), 384), dtype=np.float32)
            for row, text in enumerate(texts):
                for token in re.findall(r"\w+", text.split(":", 1)[-1].casefold()):
                    column = (
                        int.from_bytes(hashlib.sha256(token.encode()).digest()[:2], "big") % 384
                    )
                    result[row, column] += 1
            if self.mode == "nan":
                result[:] = np.nan
            elif self.mode == "infinite":
                result[:] = np.inf
            elif self.mode == "zero":
                result[:] = 0
            elif self.mode == "shape":
                result = result[:, :12]
            elif self.mode == "integer":
                result = result.astype(np.int32)
            return result

    return FakeBackend()


@pytest.fixture
def storage_clock():
    from datetime import UTC, datetime

    return [datetime(2026, 1, 1, tzinfo=UTC)]


@pytest.fixture
def storage_repo(tmp_path, storage_clock):
    from careermatch.storage.database import Database, StorageConfig
    from careermatch.storage.repository import JobRepository

    db = Database(StorageConfig(path=tmp_path / "jobs.sqlite3", mode="demo"))
    db.initialize()
    return JobRepository(db, now=lambda: storage_clock[0])


@pytest.fixture
def storage_listing(storage_clock):
    from careermatch.providers.jobicy.config import TURKEY_TECH
    from careermatch.providers.jobicy.normalizer import normalize_jobicy
    from careermatch.schemas import SourceState

    def make(identifier=1, **changes):
        raw = {
            "id": identifier,
            "url": f"https://jobicy.com/jobs/{identifier}-example",
            "jobTitle": "Backend Developer",
            "companyName": "Synthetic Studio",
            "jobGeo": "Anywhere",
            "jobDescription": "<p>Required skills: Python and SQL.</p>",
        }
        return normalize_jobicy(
            raw | changes, TURKEY_TECH[0], storage_clock[0], SourceState.DEMO, 5000
        )

    return make
