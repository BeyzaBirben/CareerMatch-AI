import json
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from pydantic import TypeAdapter, ValidationError

from careermatch.schemas import (
    CandidateProfile,
    CanonicalJob,
    CVFileType,
    DescriptionQuality,
    EmploymentType,
    EvidenceSpan,
    ProviderErrorCode,
    ProviderStatus,
    ProviderStatusCode,
    RankedJob,
    SearchFilters,
    WorkMode,
    job_identity,
    stable_url_identifier,
)

pytestmark = pytest.mark.usefixtures("offline_network")
TIME = datetime(2026, 11, 17, 12, tzinfo=timezone(timedelta(hours=3)))
PROFILE_ID = UUID("00000000-0000-4000-8000-000000000001")
PRIVATE = "PRIVATE_SENTINEL fixture-person@example.invalid"


def profile(**updates: object) -> CandidateProfile:
    values = {
        "profile_id": PROFILE_ID,
        "source_file_type": "pdf",
        "clean_text": PRIVATE + "\nPython and SQL experience.",
        "detected_skills": ["Python", "SQL"],
        "confirmed_skills": ["Python"],
        "education_summary": PRIVATE,
        "extraction_warnings": [PRIVATE],
        "target_roles": ["Synthetic developer"],
    }
    return CandidateProfile(**(values | updates))


def job(**updates: object) -> CanonicalJob:
    values = {
        "source": "greenhouse",
        "external_id": "001",
        "title": "Synthetic Python developer",
        "description": "Synthetic Python SQL position",
        "description_quality": "full",
        "url": "https://jobs.example.invalid/roles/001",
        "fetched_at": TIME,
        "source_state": "live",
    }
    return CanonicalJob(**(values | updates))


def test_english_candidate_and_unknown_defaults() -> None:
    candidate = profile()
    assert candidate.profile_id == PROFILE_ID
    assert candidate.source_file_type == CVFileType.PDF
    assert candidate.years_experience is None
    assert candidate.language is None
    assert candidate.evidence_spans is None


def test_turkish_profile_preserves_unicode() -> None:
    candidate = profile(
        clean_text="Türkçe özgeçmiş\r\nİstanbul'da Python deneyimi.",
        source_file_type=".DOCX",
        language="TR_tr",
    )
    assert "Türkçe" in candidate.clean_text
    assert "\r" not in candidate.clean_text
    assert candidate.language == "tr-TR"
    assert candidate.source_file_type == CVFileType.DOCX


def test_candidate_uuid_is_generated_only_when_omitted() -> None:
    candidate = CandidateProfile(source_file_type="pdf", clean_text="Synthetic profile")
    assert isinstance(candidate.profile_id, UUID)


def test_skills_deduplicate_without_damaging_skill_names() -> None:
    candidate = profile(
        confirmed_skills=["  Python ", "python", "C", "C++", "C#", ".NET", "Go", "go"],
    )
    assert candidate.confirmed_skills == ("Python", "C", "C++", "C#", ".NET", "Go")


@pytest.mark.parametrize(
    "updates",
    [
        {"years_experience": -1},
        {"years_experience": float("nan")},
        {"years_experience": float("inf")},
        {"years_experience": True},
        {"years_experience": "2"},
        {"source_file_type": "txt"},
        {"clean_text": "  "},
        {"confirmed_skills": "Python"},
        {"confirmed_skills": [""]},
        {"language": "not-a-language-code"},
        {"name": PRIVATE},
        {"gender": PRIVATE},
        {"nationality": PRIVATE},
        {"api_key": PRIVATE},
    ],
)
def test_candidate_rejects_invalid_and_personal_fields(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        profile(**updates)


def test_public_candidate_serialization_and_repr_hide_private_fields() -> None:
    candidate = profile()
    assert PRIVATE not in repr(candidate)
    assert PRIVATE not in str(candidate)
    assert set(candidate.model_dump()) == {"profile_id", "source_file_type", "language"}
    assert PRIVATE not in candidate.model_dump_json()
    assert PRIVATE not in repr(dict(candidate))
    assert "Python" not in candidate.model_dump_json()
    assert PRIVATE not in TypeAdapter(CandidateProfile).dump_json(candidate).decode()


def test_explicit_internal_candidate_roundtrip() -> None:
    candidate = profile(years_experience=2)
    data = candidate.model_dump(context={"include_sensitive": True})
    restored = CandidateProfile.model_validate(data)
    assert restored == candidate
    serialized = candidate.model_dump_json(context={"include_sensitive": True})
    assert CandidateProfile.model_validate_json(serialized) == candidate


def test_validation_errors_redact_all_structured_forms() -> None:
    with pytest.raises(ValidationError) as raised:
        CandidateProfile.model_validate(
            {
                "source_file_type": "pdf",
                "clean_text": PRIVATE,
                "years_experience": PRIVATE,
            }
        )
    error = raised.value
    assert "years_experience" in str(error)
    for representation in (str(error), repr(error), error.json(), repr(error.errors())):
        assert PRIVATE not in representation
        assert "fixture-person@example.invalid" not in representation


def test_bad_json_and_unknown_field_names_do_not_leak_private_data() -> None:
    for data in (
        '{"source_file_type":"pdf","clean_text":"' + PRIVATE,
        json.dumps({"source_file_type": "pdf", "clean_text": PRIVATE, PRIVATE: PRIVATE}),
    ):
        with pytest.raises(ValidationError) as raised:
            CandidateProfile.model_validate_json(data)
        assert PRIVATE not in raised.value.json()
        assert PRIVATE not in repr(raised.value.errors())


def test_frozen_profile_assignment_errors_do_not_echo_new_text() -> None:
    candidate = profile()
    with pytest.raises(ValidationError) as raised:
        candidate.clean_text = "NEW_PRIVATE_SENTINEL"
    assert "NEW_PRIVATE_SENTINEL" not in raised.value.json()
    assert candidate.clean_text.startswith(PRIVATE)


def test_evidence_offsets_refer_to_normalized_text() -> None:
    candidate = profile(evidence_spans=[{"field": "skill", "start": 0, "end": 5}])
    assert isinstance(candidate.evidence_spans[0], EvidenceSpan)
    with pytest.raises(ValidationError):
        profile(evidence_spans=[{"field": "skill", "start": 0, "end": 10000}])
    with pytest.raises(ValidationError):
        EvidenceSpan(field="skill", start=5, end=2)


def test_historical_dataset_job_has_no_invented_url_or_dates() -> None:
    record = job(source="dataset", source_state="dataset", url=None)
    assert record.url is None
    assert record.posted_at is None
    assert record.updated_at is None
    assert record.identity == "dataset:001"
    assert not record.is_live_fetched


def test_valid_live_job_and_utc_conversion() -> None:
    record = job(external_id=123)
    assert record.external_id == "123"
    assert record.fetched_at == datetime(2026, 11, 17, 9, tzinfo=UTC)
    assert record.fetched_at.tzinfo == UTC
    assert record.work_mode == WorkMode.UNKNOWN
    assert record.employment_type == EmploymentType.UNKNOWN
    assert record.is_live_fetched


@pytest.mark.parametrize(
    "url",
    [
        "not-a-url",
        "/jobs/001",
        "ftp://example.invalid/job",
        "javascript:alert(1)",
        "file:///private.txt",
        "https://user:secret@example.invalid/jobs/1",
        "https://example.invalid/jobs/1?api_key=PRIVATE_SENTINEL",
        "https://example.invalid/jobs/1#access_token=PRIVATE_SENTINEL",
    ],
)
def test_unsafe_job_urls_are_rejected_without_echoing_credentials(url: str) -> None:
    with pytest.raises(ValidationError) as raised:
        job(url=url)
    assert "PRIVATE_SENTINEL" not in raised.value.json()
    assert "user:secret" not in str(raised.value)


@pytest.mark.parametrize(
    "updates",
    [
        {"title": " "},
        {"work_mode": "telepathy"},
        {"employment_type": "unknown_type"},
        {"years_required": -1},
        {"years_required": True},
        {"years_required": float("inf")},
        {"url": None},
        {"fetched_at": datetime(2026, 11, 17)},
        {"posted_at": "2026-11-10T10:00:00"},
        {"fetched_at": 12345678},
        {"source": "invalid source"},
        {"source": "demo"},
        {"source": "dataset"},
        {"description": ""},
        {"description_quality": "missing"},
        {"external_id": True},
        {"external_id": 1.5},
    ],
)
def test_invalid_job_fields_and_states_are_rejected(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        job(**updates)


def test_optional_blank_metadata_remains_unknown() -> None:
    record = job(company=" ", location_text="\t", country="", city="", language="")
    assert record.company is None
    assert record.location_text is None
    assert record.country is None
    assert record.city is None
    assert record.language is None
    assert record.posted_at is None


def test_publication_update_and_fetch_dates_remain_independent() -> None:
    record = job(posted_at="2026-11-10T10:00:00+03:00", updated_at="2026-11-16T12:00:00Z")
    assert record.posted_at == datetime(2026, 11, 10, 7, tzinfo=UTC)
    assert record.updated_at != record.fetched_at
    assert record.posted_at != record.fetched_at


def test_identity_preserves_provider_and_id_and_uses_deterministic_url_digest() -> None:
    record = job(external_id=None)
    assert record.external_id == stable_url_identifier(str(record.url))
    assert record.identity == job_identity("Greenhouse", url=record.url)
    assert len(record.external_id.removeprefix("url-sha256:")) == 64
    assert job_identity("greenhouse", "001") != job_identity("lever", "001")
    assert job_identity("greenhouse", "001") != job_identity("greenhouse", "1")
    assert stable_url_identifier("HTTPS://EXAMPLE.INVALID:443/job") == (
        stable_url_identifier("https://example.invalid/job")
    )


def test_missing_id_and_url_are_rejected_even_for_dataset_records() -> None:
    with pytest.raises(ValidationError):
        job(source="dataset", source_state="dataset", external_id=None, url=None)


def test_provider_identifiers_remain_extensible() -> None:
    assert job(source="future_provider_v3").source == "future_provider_v3"


def test_demo_and_cached_records_are_distinguished_from_live() -> None:
    assert not job(source="demo", source_state="demo", url=None).is_live_fetched
    assert not job(source_state="cached").is_live_fetched


def test_job_json_roundtrip_preserves_source_and_metadata() -> None:
    record = job()
    assert CanonicalJob.model_validate_json(record.model_dump_json()) == record
    assert CanonicalJob.model_validate(record.model_dump()) == record


def test_minimal_descriptionless_dataset_record() -> None:
    record = CanonicalJob(
        source="dataset",
        external_id="historical-1",
        title="Synthetic role",
        fetched_at=TIME,
        source_state="dataset",
    )
    assert record.description_quality == DescriptionQuality.MISSING


def test_nested_ranked_job_and_skill_statuses_roundtrip() -> None:
    ranked = RankedJob(
        job=job(),
        rank=1,
        final_score=0.8,
        semantic_score=0.7,
        matched_skills=["Python"],
        missing_skills=["SQL"],
        unknown_skills=["Docker"],
        reason_codes=["skill_match", "SKILL_MATCH"],
    )
    assert ranked.missing_skills != ranked.unknown_skills
    assert ranked.reason_codes == ("SKILL_MATCH",)
    assert ranked.job.source == "greenhouse"
    assert str(ranked.job.url).startswith("https://")
    assert ranked.score_interpretation == "ranking_score_not_hiring_probability"
    assert RankedJob.model_validate_json(ranked.model_dump_json()) == ranked


@pytest.mark.parametrize(
    "field",
    [
        "final_score",
        "semantic_score",
        "skill_score",
        "experience_score",
        "role_score",
    ],
)
@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf"), True])
def test_all_ranking_scores_reject_invalid_values(field: str, value: float) -> None:
    with pytest.raises(ValidationError):
        RankedJob(**({"job": job(), "rank": 1, "final_score": 0.5} | {field: value}))


@pytest.mark.parametrize("rank", [0, -1, 1.5, True, "1"])
def test_invalid_ranking_positions(rank: object) -> None:
    with pytest.raises(ValidationError):
        RankedJob(job=job(), rank=rank, final_score=0.5)


def test_unknown_missing_and_matched_skills_cannot_overlap() -> None:
    with pytest.raises(ValidationError):
        RankedJob(
            job=job(), rank=1, final_score=0.5, matched_skills=["Python"], unknown_skills=["python"]
        )
    with pytest.raises(ValidationError):
        RankedJob(
            job=job(), rank=1, final_score=0.5, missing_skills=["SQL"], unknown_skills=["sql"]
        )


def test_ranked_job_cannot_be_labeled_as_a_hiring_probability() -> None:
    with pytest.raises(ValidationError):
        RankedJob(job=job(), rank=1, final_score=0.5, score_interpretation="hiring_probability")


def test_default_filters_make_no_location_assumptions() -> None:
    filters = SearchFilters()
    assert filters.city is None and filters.country is None
    assert filters.max_results == 10
    assert filters.providers is None
    assert filters.work_modes is None


def test_remote_filters_and_duplicate_values() -> None:
    filters = SearchFilters(
        remote_only=True,
        keywords=[" Python ", "python", "SQL"],
        providers=["Jooble", "jooble", "future-provider"],
        work_modes=["REMOTE", "remote"],
        employment_types=["contract", "contract"],
        country="  Türkiye  ",
        city=" İstanbul ",
    )
    assert filters.work_modes == (WorkMode.REMOTE,)
    assert filters.keywords == ("Python", "SQL")
    assert filters.providers == ("jooble", "future-provider")
    assert filters.employment_types == (EmploymentType.CONTRACT,)
    assert filters.country == "Türkiye" and filters.city == "İstanbul"
    assert SearchFilters.model_validate_json(filters.model_dump_json()) == filters


@pytest.mark.parametrize(
    "updates",
    [
        {"max_results": 0},
        {"max_results": -1},
        {"max_results": 101},
        {"max_results": True},
        {"max_age_days": 0},
        {"max_age_days": -1},
        {"employment_types": ["invalid"]},
        {"work_modes": ["invalid"]},
        {"remote_only": True, "work_modes": ["hybrid"]},
        {"remote_only": "true"},
        {"keywords": [PRIVATE]},
        {"keywords": ["https://example.invalid"]},
        {"keywords": ["x" * 121]},
        {"clean_text": PRIVATE},
    ],
)
def test_search_filters_reject_invalid_or_sensitive_query_inputs(
    updates: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        SearchFilters(**updates)


def test_status_successful_empty_result_is_not_a_failure() -> None:
    result = ProviderStatus(provider="jooble", status="success", fetched_at=TIME)
    assert result.result_count == 0
    assert result.error_code is None
    assert result.is_live_response


@pytest.mark.parametrize(
    ("state", "code"),
    [
        ("rate_limited", ProviderErrorCode.RATE_LIMITED),
        ("authentication_error", ProviderErrorCode.AUTHENTICATION_FAILED),
        ("partial_success", ProviderErrorCode.PARTIAL_RESULTS),
        ("unavailable", ProviderErrorCode.PROVIDER_UNAVAILABLE),
        ("error", ProviderErrorCode.UPSTREAM_ERROR),
    ],
)
def test_safe_provider_status_codes(state: str, code: ProviderErrorCode) -> None:
    result = ProviderStatus(provider="future-provider", status=state)
    assert result.error_code == code
    assert not result.is_live_response
    assert ProviderStatus.model_validate_json(result.model_dump_json()) == result


def test_cached_failure_can_carry_existing_results_without_becoming_live() -> None:
    result = ProviderStatus(
        provider="jooble",
        status="rate_limited",
        from_cache=True,
        result_count=3,
        fetched_at=TIME,
    )
    assert result.from_cache
    assert result.status == ProviderStatusCode.RATE_LIMITED
    assert not result.is_live_response
    assert "cache" in result.message


@pytest.mark.parametrize(
    "updates",
    [
        {"result_count": -1},
        {"result_count": True},
        {"status": "invalid"},
        {"status": "error", "result_count": 1},
        {"error_code": "arbitrary_secret"},
        {"error_code": "AUTHENTICATION_FAILED"},
        {"message": PRIVATE},
        {"message": "https://tr.jooble.org/api/PRIVATE_SENTINEL"},
        {"api_key": PRIVATE},
        {"request_url": "https://example.invalid/?token=PRIVATE_SENTINEL"},
    ],
)
def test_invalid_status_and_secret_content_is_rejected_safely(updates: dict[str, object]) -> None:
    with pytest.raises(ValidationError) as raised:
        ProviderStatus(**({"provider": "jooble", "status": "success"} | updates))
    assert "PRIVATE_SENTINEL" not in raised.value.json()
    assert "fixture-person@example.invalid" not in repr(raised.value.errors())


def test_contracts_and_nested_sequences_are_immutable() -> None:
    candidate = profile()
    assert isinstance(candidate.confirmed_skills, tuple)
    with pytest.raises(ValidationError):
        candidate.years_experience = -1
    with pytest.raises(ValidationError):
        RankedJob(job=job().model_copy(update={"source_state": "invalid"}), rank=1, final_score=0.5)


def test_public_json_schemas_can_be_generated_without_network() -> None:
    for model in (CandidateProfile, CanonicalJob, RankedJob, SearchFilters, ProviderStatus):
        schema = model.model_json_schema()
        assert schema["type"] == "object"


@pytest.mark.parametrize("method", ["constructor", "dictionary", "json"])
def test_model_level_errors_are_redacted_at_every_public_entry(method: str) -> None:
    data = {"provider": "jooble", "status": "error", "message": PRIVATE}
    with pytest.raises(ValidationError) as raised:
        if method == "constructor":
            ProviderStatus(**data)
        elif method == "dictionary":
            ProviderStatus.model_validate(data)
        else:
            ProviderStatus.model_validate_json(json.dumps(data))
    assert PRIVATE not in raised.value.json()
    assert PRIVATE not in repr(raised.value.errors())


def test_candidate_model_level_errors_do_not_expose_full_cv() -> None:
    with pytest.raises(ValidationError) as raised:
        profile(evidence_spans=[{"field": "skill", "start": 0, "end": 10000}])
    assert PRIVATE not in raised.value.json()
    assert PRIVATE not in str(raised.value)


def test_nested_model_level_errors_do_not_expose_credentials() -> None:
    data = job().model_dump(mode="json")
    data["url"] = None
    data["description"] = PRIVATE
    with pytest.raises(ValidationError) as raised:
        RankedJob(job=data, rank=1, final_score=0.5)
    assert PRIVATE not in raised.value.json()
