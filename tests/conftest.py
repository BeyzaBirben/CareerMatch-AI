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
