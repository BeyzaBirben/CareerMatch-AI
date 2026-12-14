import json
from io import BytesIO
from zipfile import ZipFile

import pytest

from careermatch.services import CandidateService
from careermatch.ui.report import download
from careermatch.ui.session import Workflow

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize("extension", ["pdf", "docx"])
@pytest.mark.parametrize(
    ("language", "lines", "positive", "learning", "negated", "role"),
    [
        (
            "en",
            (
                "Technical Skills",
                "Git, Python, Machine Learning, PyTorch, Deep Learning, Pandas, NumPy,",
                "Scikit-learn, XGBoost",
                "Projects",
                "Built forecasting tools for a bicycle rental pilot.",
                "Currently learning TensorFlow. No experience with Kubernetes.",
            ),
            {
                "Python",
                "Machine Learning",
                "Deep Learning",
                "PyTorch",
                "Pandas",
                "Scikit-learn",
                "NumPy",
                "XGBoost",
                "Git",
            },
            "TensorFlow",
            "Kubernetes",
            "machine_learning_engineer",
        ),
        (
            "tr",
            (
                "Teknik Beceriler",
                "Veri Analizi, Jupyter, Python, SQL, Pandas, PostgreSQL, NumPy, Matplotlib",
                "Projeler",
                "Pandas ile eksik kayıtları taradım ve Matplotlib ile özet çizdim.",
                "Apache Spark konusunda deneyimim yok. Makine öğrenmesi öğreniyorum.",
            ),
            {
                "Data Analysis",
                "Jupyter",
                "Python",
                "SQL",
                "Pandas",
                "PostgreSQL",
                "NumPy",
                "Matplotlib",
            },
            "Machine Learning",
            "Apache Spark",
            "data_analyst",
        ),
    ],
)
def test_bilingual_resume_to_diagnostic_archive(
    pdf_factory, docx_factory, extension, language, lines, positive, learning, negated, role
):
    paragraphs = ("PrivateResumeMarker", *lines, "Redis?")
    content = (
        pdf_factory(("\n".join(paragraphs),)) if extension == "pdf" else docx_factory(paragraphs)
    )
    flow = Workflow(upload=(content, f"PrivateFileMarker.{extension}"))
    analysis = CandidateService().analyze_resume(*flow.upload, language=language)
    flow.analysis = analysis
    assert analysis.status == "ready"
    assert set(analysis.profile.detected_skills) == positive
    assert not analysis.profile.confirmed_skills
    assert role in {suggestion.role_id for suggestion in analysis.suggested_roles}
    for mention in analysis.extraction.mentions:
        span = mention.evidence
        assert analysis.profile.clean_text[span.start : span.end] == mention.matched_expression

    with ZipFile(BytesIO(download(flow, "test", None, "context")())) as archive:
        assert json.loads(archive.read("manifest.json"))["schema_version"] == "1.0"
        candidate = json.loads(archive.read("candidate_analysis.json"))
        payload = b"".join(archive.read(name) for name in archive.namelist())
        assert b"PrivateResumeMarker" not in payload and b"PrivateFileMarker" not in payload
    assert set(candidate["detected_skills"]) == positive
    assert role in {r["role_id"] for r in candidate["suggested_roles"]}
    assert candidate["accepted"] is candidate["additional_confirmed"] is None
    assert {
        status: {item["name"] for item in mentions}
        for status, mentions in candidate["mentions"].items()
    } == {
        "positive": positive,
        "learning": {learning},
        "negated": {negated},
        "ambiguous": {"Redis"},
    }
    if language == "tr":
        assert sum(m["name"] == "Pandas" for m in candidate["mentions"]["positive"]) == 2
