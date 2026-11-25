from dataclasses import replace

import pytest
from pydantic import ValidationError

from careermatch.matching.hybrid import HybridMatch, HybridRankingConfig
from careermatch.matching.hybrid.evaluation import load_cases, measure_case, variants
from careermatch.planning import SearchPreferences

pytestmark = pytest.mark.usefixtures("offline_network")


@pytest.mark.parametrize(
    "language,title,text",
    [
        ("en", "description is missing", "Only text comparisons"),
        ("tr", "açıklaması eksik", "yalnızca metin benzerliği"),
    ],
)
def test_high_relative_score_without_requirement_evidence(
    ranker, job, candidate, language, title, text
):
    ranker.config = HybridRankingConfig(language=language)
    index = ranker.build_index(
        [job(title="Python developer"), job("React interfaces", key="b", title="Web")]
    )
    row = ranker.rank(candidate("Python developer"), index)[0]
    assert row.final_score == 1
    assessment = row.evidence_assessment
    assert assessment.description_quality == "missing"
    assert assessment.ranking_basis == "retrieval_only"
    assert assessment.requirement_evidence == "not_assessable"
    assert assessment.absolute_suitability == "undetermined"
    assert title in row.explanation and text in row.explanation
    assert not any(t in row.explanation.lower() for t in ("100%", "perfect match", "tam uyum"))
    assert HybridMatch.model_validate_json(row.model_dump_json()) == row
    converted = row.to_ranked_job()
    assert converted.explanation == row.explanation and converted.final_score == 1
    assert "RETRIEVAL_ONLY_RANKING" in converted.reason_codes


@pytest.mark.parametrize("size", [1, 3])
@pytest.mark.parametrize("policy", ["available", "neutral_half", "observed_weight"])
def test_no_differentiation_without_structured_evidence(ranker, job, candidate, size, policy):
    ranker.config = HybridRankingConfig(missing_policy=policy)
    rows = ranker.rank(
        candidate(), ranker.build_index([job("Operations", key=str(i)) for i in range(size)])
    )
    for row in rows:
        assert row.evidence_assessment.ranking_basis == "unscorable"
        assert row.components.retrieval is row.final_score is None
        assert row.evidence_assessment.positively_supported == ()
        assert "could not distinguish" in row.explanation
        with pytest.raises(ValueError):
            row.to_ranked_job()


@pytest.mark.parametrize("years,expected", [(None, ()), (1, ()), (2, ("experience_minimum",))])
def test_positive_requirement_support_with_full_description(
    ranker, job, candidate, years, expected
):
    index = ranker.build_index(
        [
            job(
                "Build services",
                required_skills=["Python"],
                preferred_skills=["Rust"],
                years_required=2,
            )
        ]
    )
    (row,) = ranker.rank(candidate(confirmed_skills=["Python"], years_experience=years), index)
    assessment = row.evidence_assessment
    assert assessment.requirement_evidence == "positive_observed"
    assert assessment.positively_supported == ("required_skills", *expected)
    assert ("experience_minimum" in assessment.evaluated_requirements) == (years is not None)
    assert row.components.retrieval is None and assessment.ranking_basis == "structured_only"
    assert (row.skills.required, row.skills.preferred) == (1, 0)


def test_role_and_zero_minimum_do_not_establish_skill_support(ranker, job, candidate):
    index = ranker.build_index([job(years_required=0)])
    (row,) = ranker.rank(
        candidate(years_experience=3),
        index,
        preferences=SearchPreferences(selected_roles=["Backend Developer"]),
    )
    assert row.components.role == row.components.experience == 1
    assert row.evidence_assessment.requirement_evidence == "not_assessable"


@pytest.mark.parametrize(
    "text,excluded,kind,phrase",
    [
        ("I never used Docker.", [], "negated", "Explicitly negated"),
        ("I used Python.", [], "not_observed", "Required, no evidence"),
        ("I used Docker.", ["Docker"], "excluded", "Excluded by the user"),
    ],
)
def test_available_skill_component_with_no_positive_support(
    ranker, job, candidate, text, excluded, kind, phrase
):
    index = ranker.build_index([job(required_skills=["Docker"])])
    (row,) = ranker.rank(
        candidate(text), index, preferences=SearchPreferences(excluded_skills=excluded)
    )
    assert row.skills.observations[0].evidence == kind and phrase in row.explanation
    assert row.components.skills == 0 and row.quality.available_weight == 0.35
    assert row.evidence_assessment.requirement_evidence == "insufficient_positive_evidence"
    data = row.model_dump(mode="json")
    data["evidence_assessment"].update(
        requirement_evidence="positive_observed", positively_supported=["required_skills"]
    )
    with pytest.raises(ValidationError):
        HybridMatch.model_validate(data)


@pytest.mark.parametrize(
    "language,phrase", [("en", "description is partial"), ("tr", "açıklaması kısmi")]
)
def test_unknown_taxonomy_is_still_retrievable(ranker, job, candidate, language, phrase):
    ranker.config = HybridRankingConfig(language=language)
    jobs = [
        job(
            "AuroraIR compiler passes",
            title="Compiler tools",
            required_skills=["AuroraIR"],
            description_quality="snippet",
        ),
        job("React applications", title="Web", key="b"),
    ]
    row = ranker.rank(candidate("AuroraIR compiler passes"), ranker.build_index(jobs))[0]
    assert row.job.external_id == "one" and row.skills.unknown == ("AuroraIR",)
    assert row.evidence_assessment.requirement_evidence == "not_assessable"
    assert row.evidence_assessment.description_quality == "snippet" and phrase in row.explanation
    assert "AuroraIR" in row.to_ranked_job().unknown_skills


@pytest.mark.parametrize("suite,key", [("shared", "zero_overlap"), ("development", "ceramics")])
def test_irrelevant_pool_and_changed_judgments(ranker, suite, key):
    case = next(c for c in load_cases(suite) if c.identifier == key)
    assert not any(case.labels.values())
    index = ranker.build_index(case.jobs)
    reports = []
    for version in (case, replace(case, labels=dict.fromkeys(case.labels, 3))):
        rows = ranker.rank(version.profile, index, preferences=version.preferences)
        assert all(not row.evidence_assessment.positively_supported for row in rows)
        reports.append(measure_case(version, rows, variants()))
    assert reports[0]["diagnostics"] == reports[1]["diagnostics"]
    for name, method in reports[0]["methods"].items():
        assert method["ranking"] == reports[1]["methods"][name]["ranking"]
        assert method["metrics"]["mrr"] == 0


def test_observed_weight_does_not_redistribute_missing_credit(ranker, job, candidate):
    person = candidate(confirmed_skills=["Python"])
    index = ranker.build_index(
        [job("Build services", required_skills=["Python"], years_required=2)]
    )
    (original,) = ranker.rank(person, index)
    ranker.config = HybridRankingConfig(missing_policy="observed_weight")
    (experimental,) = ranker.rank(person, index)
    assert original.final_score == 1 and experimental.final_score == 0.35
    assert experimental.evidence_assessment == original.evidence_assessment
    assert (
        experimental.components == original.components
        and experimental.components.experience is None
    )
    assert experimental.quality.configured_weights == original.quality.configured_weights
    assert (
        experimental.quality.effective_weights.skills
        == experimental.quality.available_weight
        == 0.35
    )
    assert experimental.quality.effective_weights.experience == 0
