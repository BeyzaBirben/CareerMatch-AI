import json
from pathlib import Path

import pytest

from careermatch.matching.hybrid.models import JobRequirements
from careermatch.matching.hybrid.scoring import match_experience
from careermatch.planning.title_evidence import interpret_seniority

ROLE_CASES = [
    ("Backend Developer", "backend_developer", "exact"),
    ("Senior Backend Engineer", "backend_developer", "normalized"),
    ("Junior Backend Developer", "backend_developer", "normalized"),
    ("Senior Backend Engineer | Example Company", "backend_developer", "normalized"),
    ("Backend Engineer (Core Team)", "backend_developer", "normalized"),
    ("Frontend Software Engineer", "frontend_developer", "normalized"),
    ("Full-Stack Engineer", "full_stack_developer", "normalized"),
    ("Full Stack Software Developer", "full_stack_developer", "normalized"),
    ("Junior Data Analyst", "data_analyst", "normalized"),
    ("Staff Machine Learning Engineer", "machine_learning_engineer", "normalized"),
    ("Machine Learning Engineer, Operations", "machine_learning_engineer", "normalized"),
    ("DevOps Engineer (Cloud Platform)", "devops_engineer", "normalized"),
    ("Mobile Developer — Product Team", "mobile_developer", "normalized"),
    ("Flutter Developer", "flutter_developer", "exact"),
    ("Kıdemli Backend Geliştirici", "backend_developer", "normalized"),
    ("Junior Veri Analisti", "data_analyst", "normalized"),
    ("Yazılım Mühendisi", "software_engineer", "exact"),
    ("Mobil Uygulama Geliştiricisi", "mobile_developer", "normalized"),
    ("Director of Engineering", None, "unknown"),
    ("Engineering Manager", None, "unknown"),
    ("Software Engineering Recruiter", None, "unknown"),
    ("Technical Product Manager", None, "unknown"),
    ("Sales Engineer", None, "unknown"),
    ("Solutions Architect", None, "unknown"),
    ("Machine Learning Research Scientist", None, "unknown"),
    ("Assistant to the Engineering Director", None, "unknown"),
    ("Customer Success Engineer", None, "unknown"),
    ("Backend Developer and Product Manager", None, "ambiguous"),
    ("Web Frontend Engineer — JS, CSS, React, Flutter", None, "ambiguous"),
    ("Lead Backend Engineer", None, "unknown"),
    ("Lead Android Developer", None, "unknown"),
    ("Backend Engineer | Product Manager", None, "ambiguous"),
    ("Senior Seniority Analyst", None, "unknown"),
    ("Bilingual Backend Developer Liaison", None, "unknown"),
    ("Senior Data Scientist (London)", None, "ambiguous"),
]
LABELS = Path(__file__).parents[2] / "fixtures/planning/synthetic_job_titles.json"


@pytest.mark.parametrize(("title", "role_id", "status"), ROLE_CASES)
def test_legacy_recognizes_supported_titles(ranker, job, title, role_id, status):
    posting = job(title=title)
    evidence = ranker.interpret_job_role(posting.title)
    assert ranker.role_for(posting.title) == role_id == evidence.role_id
    assert evidence.status == status and evidence.original_title == title
    assert bool(evidence.display_name) == bool(role_id)


@pytest.mark.parametrize(
    ("title", "role_id", "level", "status", "provider"),
    json.loads(LABELS.read_text(encoding="utf8")),
)
def test_independent_titles(ranker, job, title, role_id, level, status, provider):
    posting = job(title=title)
    evidence = ranker.interpret_job_role(posting.title)
    assert ranker.role_for(posting.title) == role_id == evidence.role_id
    assert evidence.status == status and evidence.original_title == title
    assert bool(evidence.display_name) == bool(role_id)

    seniority = interpret_seniority(title, provider)
    assert seniority.title_level == level
    assert seniority.provider_label == provider


@pytest.mark.parametrize(
    ("title", "label", "employment", "expected", "status"),
    [
        ("Junior Python Developer", None, None, "junior", "known"),
        ("Cloud Engineer", "Entry-Level, Junior", None, "junior", "known"),
        ("Principal Systems Engineer", "Principal", None, "principal", "known"),
        ("Senior Backend Engineer", "Entry-Level", None, None, "conflicting"),
        ("Junior / Senior Backend Engineer", "Any", None, None, "conflicting"),
        ("Staff API Engineer", "Any", None, "staff", "known"),
        ("Engineering Manager", "Any", None, "manager", "known"),
        ("Director of Data Engineering", None, None, "director", "known"),
        ("Assistant to the Engineering Director", None, None, None, "unknown"),
        ("Lead Mobile Engineer", None, None, "lead", "known"),
        ("Veri Mühendisi", None, "internship", "internship", "known"),
        ("Veri Mühendisi", "Any", None, None, "unknown"),
        ("Backend Mühendisi", "Başlangıç Seviyesi", None, "junior", "known"),
        ("Senior Data Analyst", None, "internship", None, "conflicting"),
        ("Kıdemli Mobil Geliştirici", "Senior", None, "senior", "known"),
    ],
)
def test_seniority_sources(title, label, employment, expected, status):
    evidence = interpret_seniority(title, label, employment)
    assert evidence.level == expected and evidence.status == status
    assert evidence.provider_label == label


@pytest.mark.parametrize(
    ("years", "expected"), [(None, None), (0, 0), (1, 1 / 3), (2, 2 / 3), (3, 1), (4, 1)]
)
def test_numeric_experience_retains_existing_formula(years, expected):
    requirements = JobRequirements(
        units=(), unknown=(), minimum_years=3, experience_scope="general", warnings=()
    )
    assert match_experience(years, requirements)[0] == expected


@pytest.mark.parametrize(("scope", "minimum"), [("specific", 3), ("uncertain", None)])
def test_seniority_cannot_supply_numeric_experience(scope, minimum):
    requirements = JobRequirements(
        units=(), unknown=(), minimum_years=minimum, experience_scope=scope, warnings=()
    )
    assert interpret_seniority("Senior Backend Engineer", "Senior").level == "senior"
    assert match_experience(2, requirements)[0] is None


@pytest.mark.parametrize(
    ("title", "role_id", "level", "status"),
    [
        ("Software Engineer (Senior)", "software_engineer", "senior", "known"),
        ("Python Engineer, Staff", "python_developer", "staff", "known"),
        ("Junior Backend Engineer (Senior)", None, None, "conflicting"),
        ("Frontend Developer — Lead", None, "lead", "known"),
        ("Front-End Software Engineer", "frontend_developer", None, "unknown"),
    ],
)
def test_explicit_level_suffix_is_part_of_title(ranker, title, role_id, level, status):
    assert ranker.role_for(title) == role_id
    seniority = interpret_seniority(title, None)
    assert (seniority.level, seniority.status) == (level, status)
