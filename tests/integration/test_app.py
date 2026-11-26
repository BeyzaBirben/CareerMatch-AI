from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


def test_start_page_renders_without_credentials(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("JOOBLE_API_KEY", raising=False)
    monkeypatch.delenv("CAREERMATCH_APP_NAME", raising=False)
    monkeypatch.delenv("CAREERMATCH_UPLOAD_LIMIT_MB", raising=False)
    app_path = Path(__file__).resolve().parents[2] / "app.py"
    monkeypatch.chdir(tmp_path)

    app = AppTest.from_file(str(app_path)).run(timeout=20)

    assert not app.exception
    assert app.title[0].value == "CareerMatch AI"
    assert app.radio[0].value == "overview"
    assert app.button(key="go_start").label == "Analyze a resume"
    assert app.session_state.flow.analysis is None
