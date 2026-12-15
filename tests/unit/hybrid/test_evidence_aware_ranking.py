import math

import pytest
from pydantic import ValidationError

from careermatch.contracts.titles import SeniorityEvidence
from careermatch.matching.hybrid import HybridRankingConfig, Weights
from careermatch.matching.hybrid.evidence_policy import (
    POLICY_SPECS,
    assess_qualification_evidence,
    enrich_qualification_seniority,
    order_entries,
    policy_score,
)
from careermatch.matching.hybrid.models import (
    Components,
    EvidenceAssessment,
    ExperienceEvidence,
    JobRequirements,
    QualificationEvidence,
    Quality,
    SkillMatch,
    SkillObservation,
)
from careermatch.matching.hybrid.scoring import combine
from careermatch.planning import SearchPreferences
from careermatch.schemas import CandidateProfile, SearchFilters


def skill_match(
    *,
    required=None,
    preferred=None,
    score=None,
    matched_required=(),
    missing_required=(),
    matched_preferred=(),
    missing_preferred=(),
    observations=(),
    uncertain=(),
    unknown=(),
):
    return SkillMatch(
        required=required,
        preferred=preferred,
        score=score,
        category_coverage=0.8 * (required is not None) + 0.2 * (preferred is not None),
        observations=observations,
        matched_required=matched_required,
        matched_preferred=matched_preferred,
        missing_required=missing_required,
        missing_preferred=missing_preferred,
        satisfied_alternatives=(),
        uncertain=uncertain,
        learning=(),
        unclassified=(),
        unknown=unknown,
    )


def requirements(
    *,
    minimum_years=None,
    experience_scope="uncertain",
    experience=(),
    warnings=(),
):
    return JobRequirements(
        units=(),
        unknown=(),
        minimum_years=minimum_years,
        experience_scope=experience_scope,
        warnings=warnings,
        experience=experience,
    )


@pytest.mark.parametrize(
    ("values", "expected_score", "expected_available", "expected_effective"),
    [
        ((0.8, None, None, None), 0.8, 0.50, (1.0, 0.0, 0.0, 0.0)),
        (
            (0.916667, None, None, 1.0),
            (0.50 * 0.916667 + 0.05 * 1.0) / 0.55,
            0.55,
            (0.50 / 0.55, 0.0, 0.0, 0.05 / 0.55),
        ),
        (
            (0.8, 0.6, None, None),
            (0.50 * 0.8 + 0.35 * 0.6) / 0.85,
            0.85,
            (0.50 / 0.85, 0.35 / 0.85, 0.0, 0.0),
        ),
        (
            (0.8, None, 0.5, None),
            (0.50 * 0.8 + 0.10 * 0.5) / 0.60,
            0.60,
            (0.50 / 0.60, 0.0, 0.10 / 0.60, 0.0),
        ),
        (
            (0.8, 0.6, 0.5, 1.0),
            0.50 * 0.8 + 0.35 * 0.6 + 0.10 * 0.5 + 0.05 * 1.0,
            1.0,
            (0.50, 0.35, 0.10, 0.05),
        ),
        (
            (0.8, None, 1.0, 1.0),
            (0.50 * 0.8 + 0.10 * 1.0 + 0.05 * 1.0) / 0.65,
            0.65,
            (0.50 / 0.65, 0.0, 0.10 / 0.65, 0.05 / 0.65),
        ),
        (
            (0.8, 0.0, None, 1.0),
            (0.50 * 0.8 + 0.05 * 1.0) / 0.90,
            0.90,
            (0.50 / 0.90, 0.35 / 0.90, 0.0, 0.05 / 0.90),
        ),
        ((0.9, 1.0, 1.0, 1.0), 0.95, 1.0, (0.50, 0.35, 0.10, 0.05)),
        (
            (0.8, 0.5, None, None),
            (0.50 * 0.8 + 0.35 * 0.5) / 0.85,
            0.85,
            (0.50 / 0.85, 0.35 / 0.85, 0.0, 0.0),
        ),
        (
            (0.9, 1.0, None, 1.0),
            (0.50 * 0.9 + 0.35 * 1.0 + 0.05 * 1.0) / 0.90,
            0.90,
            (0.50 / 0.90, 0.35 / 0.90, 0.0, 0.05 / 0.90),
        ),
    ],
)
def test_mathematical_baseline_ten_component_combinations(
    values, expected_score, expected_available, expected_effective
):
    parts = Components(**dict(zip(Weights.model_fields, values, strict=True)))
    score, available, effective = combine(parts, HybridRankingConfig())
    assert score == pytest.approx(expected_score)
    assert available == pytest.approx(expected_available)
    for actual, expected in zip(effective.model_dump().values(), expected_effective, strict=True):
        assert actual == pytest.approx(expected)


def test_evidence_taxonomy_distinguishes_missing_negative_zero_and_specific_tenure():
    weights = Weights()
    retrieval_only = assess_qualification_evidence(
        skill_match(),
        requirements(),
        Components(retrieval=0.9, skills=None, experience=None, role=None),
        Quality(
            configured_weights=weights,
            available_weight=0.5,
            effective_weights=Components(retrieval=1.0, skills=None, experience=None, role=None),
            required_known=False,
            preferred_known=False,
            candidate_skill_evidence=True,
            candidate_years_known=True,
            job_years_known=False,
            role_preference_known=True,
        ),
    )
    assert retrieval_only.tier == "retrieval_only"
    assert not retrieval_only.has_assessable_qualification
    assert "NO_ASSESSABLE_SKILL_REQUIREMENTS" in retrieval_only.unassessable_signals
    assert "NO_GENERAL_EXPERIENCE_REQUIREMENT" in retrieval_only.unassessable_signals
    assert not retrieval_only.negative_signals

    shortfall_and_contradiction = assess_qualification_evidence(
        skill_match(
            required=0.0,
            score=0.0,
            missing_required=("Go",),
            observations=(SkillObservation(name="Go", evidence="negated"),),
        ),
        requirements(minimum_years=5.0, experience_scope="general"),
        Components(retrieval=0.8, skills=0.0, experience=0.4, role=0.0),
        Quality(
            configured_weights=weights,
            available_weight=1.0,
            effective_weights=Components(retrieval=0.5, skills=0.35, experience=0.1, role=0.05),
            required_known=True,
            preferred_known=False,
            candidate_skill_evidence=True,
            candidate_years_known=True,
            job_years_known=True,
            role_preference_known=True,
        ),
        seniority=SeniorityEvidence(status="conflicting", source="multiple"),
    )
    assert shortfall_and_contradiction.tier == "structured_qualification_evidence"
    assert shortfall_and_contradiction.has_assessable_qualification
    assert {
        "EXPERIENCE_SHORTFALL",
        "EXPLICIT_CANDIDATE_CONTRADICTION",
        "CANONICAL_ROLE_DIFFERENT",
    } <= set(shortfall_and_contradiction.negative_signals)
    assert "MANDATORY_SKILLS_UNSUPPORTED" in shortfall_and_contradiction.unsupported_signals
    assert "SENIORITY_CONFLICTING" in shortfall_and_contradiction.unassessable_signals

    preferred_and_zero = assess_qualification_evidence(
        skill_match(preferred=1.0, score=1.0, matched_preferred=("PyTorch",)),
        requirements(
            minimum_years=0.0,
            experience_scope="general",
            experience=(
                ExperienceEvidence(
                    scope="general", kind="not_required", minimum_years=0.0, source="description"
                ),
            ),
        ),
        Components(retrieval=0.8, skills=1.0, experience=1.0, role=1.0),
        Quality(
            configured_weights=weights,
            available_weight=1.0,
            effective_weights=Components(retrieval=0.5, skills=0.35, experience=0.1, role=0.05),
            required_known=False,
            preferred_known=True,
            candidate_skill_evidence=True,
            candidate_years_known=True,
            job_years_known=True,
            role_preference_known=True,
        ),
    )
    assert preferred_and_zero.tier == "limited_qualification_evidence"
    assert "EXPLICIT_ZERO_EXPERIENCE_MET" in preferred_and_zero.positive_signals
    assert "EXPLICIT_NO_EXPERIENCE_REQUIRED" in preferred_and_zero.unassessable_signals

    specific_tenure = assess_qualification_evidence(
        skill_match(required=1.0, score=1.0, matched_required=("Python",)),
        requirements(
            minimum_years=None,
            experience_scope="specific",
            experience=(
                ExperienceEvidence(
                    scope="specific",
                    kind="mandatory",
                    minimum_years=2.0,
                    unit="years",
                    skills=("Python",),
                    source="description",
                ),
            ),
        ),
        Components(retrieval=0.8, skills=1.0, experience=None, role=1.0),
        Quality(
            configured_weights=weights,
            available_weight=0.9,
            effective_weights=Components(
                retrieval=0.5 / 0.9, skills=0.35 / 0.9, experience=0.0, role=0.05 / 0.9
            ),
            required_known=True,
            preferred_known=False,
            candidate_skill_evidence=True,
            candidate_years_known=True,
            job_years_known=False,
            role_preference_known=True,
        ),
    )
    assert "TECHNOLOGY_TENURE_UNASSESSABLE" in specific_tenure.unassessable_signals
    enriched = enrich_qualification_seniority(
        specific_tenure, SeniorityEvidence(status="unknown", source=None)
    )
    assert enriched is not None and "SENIORITY_UNKNOWN" in enriched.unassessable_signals


@pytest.mark.parametrize("policy", tuple(POLICY_SPECS))
def test_legacy_score_preserved_and_bounds_enforced(policy):
    assert policy_score(None, 0.5, policy) is None
    assert policy_score(0.8, 0.0, policy) is None
    score = policy_score(0.924242, 0.55, policy)
    assert score is not None and 0.0 <= score <= 1.0
    if policy in ("legacy", "evidence_grouped"):
        assert score == pytest.approx(0.924242)
    else:
        assert score < 0.924242

    for bad in (-0.01, 1.01, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            policy_score(bad, 0.5, policy)
        with pytest.raises(ValueError):
            policy_score(0.5, bad, policy)
    with pytest.raises(ValueError):
        policy_score(0.5, 0.5, "unknown_policy")


def test_ordering_policies_empty_single_ties_and_low_info_tradeoff():
    for policy in POLICY_SPECS:
        assert order_entries((), policy) == ()

    weights = Weights()
    sparse_assess = EvidenceAssessment(
        ranking_basis="retrieval_and_structured",
        description_quality="full",
        evaluated_requirements=(),
        positively_supported=(),
        requirement_evidence="not_assessable",
    )
    sparse_qual = QualificationEvidence(
        tier="text_and_role_only",
        has_assessable_qualification=False,
        positive_signals=("TEXTUAL_RETRIEVAL_AVAILABLE", "CANONICAL_ROLE_MATCH"),
        negative_signals=(),
        unassessable_signals=("NO_ASSESSABLE_SKILL_REQUIREMENTS",),
        unassessable_components=("skills", "experience"),
    )
    single = order_entries(
        (("one", "jobicy:1", 0.9, 0.55, sparse_assess, sparse_qual),), "evidence_aware"
    )
    assert len(single) == 1 and single[0].legacy_rank == 1

    matched_assess = EvidenceAssessment(
        ranking_basis="retrieval_and_structured",
        description_quality="full",
        evaluated_requirements=("required_skills", "experience_minimum"),
        positively_supported=("required_skills", "experience_minimum"),
        requirement_evidence="positive_observed",
    )
    matched_qual = QualificationEvidence(
        tier="structured_qualification_evidence",
        has_assessable_qualification=True,
        positive_signals=(
            "TEXTUAL_RETRIEVAL_AVAILABLE",
            "MANDATORY_SKILLS_SUPPORTED",
            "EXPERIENCE_MINIMUM_MET",
        ),
        negative_signals=(),
        unassessable_signals=(),
        unassessable_components=(),
    )
    irr_assess = EvidenceAssessment(
        ranking_basis="retrieval_and_structured",
        description_quality="full",
        evaluated_requirements=("required_skills",),
        positively_supported=(),
        requirement_evidence="insufficient_positive_evidence",
    )
    irr_qual = QualificationEvidence(
        tier="structured_qualification_evidence",
        has_assessable_qualification=True,
        positive_signals=("TEXTUAL_RETRIEVAL_AVAILABLE",),
        negative_signals=(),
        unsupported_signals=("MANDATORY_SKILLS_UNSUPPORTED",),
        unassessable_signals=("MISSING_CANDIDATE_SKILL_EVIDENCE",),
        unassessable_components=("experience",),
    )

    entries = [
        ("sparse", "jobicy:1", 0.924242, 0.55, sparse_assess, sparse_qual),
        ("matched", "jobicy:2", 0.900000, 1.00, matched_assess, matched_qual),
        ("irrelevant", "jobicy:3", 0.550000, 0.90, irr_assess, irr_qual),
        ("tie_b", "jobicy:5", 0.550000, 0.90, irr_assess, irr_qual),
        ("tie_a", "jobicy:4", 0.550000, 0.90, irr_assess, irr_qual),
    ]
    assert weights.retrieval == 0.50

    legacy_ordered = order_entries(entries, "legacy")
    assert [e.identity for e in legacy_ordered] == [
        "jobicy:1",
        "jobicy:2",
        "jobicy:3",
        "jobicy:4",
        "jobicy:5",
    ]

    for policy in ("coverage_adjusted", "evidence_aware", "evidence_grouped"):
        forward = order_entries(entries, policy)
        backward = order_entries(list(reversed(entries)), policy)
        assert [e.identity for e in forward] == [e.identity for e in backward]
        assert forward[0].identity == "jobicy:2"
        assert math.isclose(forward[0].legacy_score, 0.900000)


def test_ranker_preserves_legacy_score_and_supports_experimental_policies(ranker, candidate, job):
    jobs = (
        job(
            "Responsibilities: build web APIs for remote product teams.",
            title="Backend Developer",
            key="sparse",
        ),
        job(
            "Requirements:\n- Python and SQL.\n- Minimum 2 years of experience.",
            title="Backend Developer",
            key="matched",
        ),
        job(
            "Requirements:\n- Rust and Kubernetes.\n- Minimum 6 years of experience.",
            title="Backend Developer",
            key="incompatible",
        ),
    )
    idx = ranker.build_index(jobs)
    person = candidate("I built backend APIs using Python and SQL.", years_experience=2.0)
    prefs = SearchPreferences(
        selected_roles=("Backend Developer",),
        filters=SearchFilters(max_results=10),
    )

    legacy_timings = {}
    legacy_rows = ranker.rank(person, idx, preferences=prefs, timings=legacy_timings)
    assert "ordering_policy" in legacy_timings
    assert all(row.ordering_policy == "legacy" for row in legacy_rows)
    assert all(row.ordering_score == row.final_score for row in legacy_rows)

    for policy in ("coverage_adjusted", "evidence_aware", "evidence_grouped"):
        alt_rows = ranker.rank(person, idx, preferences=prefs, ordering_policy=policy)
        legacy_by_id = {row.job_identity: row for row in legacy_rows}
        for row in alt_rows:
            assert row.final_score == legacy_by_id[row.job_identity].final_score
            assert row.legacy_rank == legacy_by_id[row.job_identity].rank
            assert row.ordering_policy == policy
            assert row.qualification_evidence is not None
        sparse = next(r for r in alt_rows if r.job_identity == "demo:sparse")
        assert sparse.qualification_evidence.tier == "text_and_role_only"
        incompatible = next(r for r in alt_rows if r.job_identity == "demo:incompatible")
        assert (
            "MANDATORY_SKILLS_UNSUPPORTED"
            in incompatible.qualification_evidence.unsupported_signals
        )
        assert "EXPERIENCE_SHORTFALL" in incompatible.qualification_evidence.negative_signals
        assert (
            "MISSING_CANDIDATE_SKILL_EVIDENCE"
            in incompatible.qualification_evidence.unassessable_signals
        )


def test_hybrid_config_rejects_invalid_ordering_policy():
    assert HybridRankingConfig().ordering_policy == "legacy"
    with pytest.raises(ValidationError):
        HybridRankingConfig(ordering_policy="custom_unapproved")


def test_empty_and_zero_candidate_experience_distinction(ranker, candidate, job):
    posting = job(
        "Requirements:\n- Python.\n- Deneyim şartı aranmaz.",
        title="Backend Developer",
        key="zero",
    )
    idx = ranker.build_index((posting,))
    prefs = SearchPreferences(
        selected_roles=("Backend Developer",), filters=SearchFilters(max_results=10)
    )
    zero_person = candidate("Built Python services.", years_experience=0.0)
    unknown_person = CandidateProfile(
        source_file_type="pdf", clean_text="Built Python services.", years_experience=None
    )

    zero_match = ranker.rank(zero_person, idx, preferences=prefs)[0]
    unknown_match = ranker.rank(unknown_person, idx, preferences=prefs)[0]
    assert zero_match.components.experience == 1.0
    assert "EXPLICIT_ZERO_EXPERIENCE_MET" in zero_match.qualification_evidence.positive_signals
    assert unknown_match.components.experience is None
    assert (
        "MISSING_CANDIDATE_EXPERIENCE"
        in unknown_match.qualification_evidence.unassessable_signals
    )


def test_unsupported_missing_and_contradictory_evidence_remain_distinct(
    ranker, candidate, job
):
    posting = job(
        "Requirements:\n- Rust.\n- Minimum 2 years of experience.",
        title="Backend Developer",
        key="rust",
    )
    idx = ranker.build_index((posting,))

    missing_person = candidate("Built Python backend services.", years_experience=2.0)
    missing_prefs = SearchPreferences(
        selected_roles=("Backend Developer",), filters=SearchFilters(max_results=5)
    )
    missing_ev = ranker.rank(
        missing_person, idx, preferences=missing_prefs
    )[0].qualification_evidence
    assert missing_ev is not None
    assert missing_ev.negative_signals == ()
    assert "MANDATORY_SKILLS_UNSUPPORTED" in missing_ev.unsupported_signals
    assert "MISSING_CANDIDATE_SKILL_EVIDENCE" in missing_ev.unassessable_signals

    negated_person = candidate(
        "Built Python backend services. No experience with Rust.", years_experience=2.0
    )
    negated_ev = ranker.rank(
        negated_person, idx, preferences=missing_prefs
    )[0].qualification_evidence
    assert negated_ev is not None
    assert "EXPLICIT_CANDIDATE_CONTRADICTION" in negated_ev.negative_signals
    assert "MANDATORY_SKILLS_UNSUPPORTED" in negated_ev.unsupported_signals
    assert "MISSING_CANDIDATE_SKILL_EVIDENCE" not in negated_ev.unassessable_signals

    excluded_prefs = SearchPreferences(
        selected_roles=("Backend Developer",),
        excluded_skills=("Rust",),
        filters=SearchFilters(max_results=5),
    )
    excluded_ev = ranker.rank(
        missing_person, idx, preferences=excluded_prefs
    )[0].qualification_evidence
    assert excluded_ev is not None
    assert "EXPLICIT_CANDIDATE_CONTRADICTION" in excluded_ev.negative_signals
    assert "MANDATORY_SKILLS_UNSUPPORTED" in excluded_ev.unsupported_signals
    assert "MISSING_CANDIDATE_SKILL_EVIDENCE" not in excluded_ev.unassessable_signals


def test_alternative_policies_reorder_full_pool_before_top_k_truncation(
    ranker, candidate, job
):
    jobs = (
        job(
            "Distributed payment ledger gateway microservice platform for remote teams.",
            title="Backend Developer",
            key="sparse",
        ),
        job(
            "Distributed payment ledger gateway.\n"
            "Requirements:\n- Python and SQL.\n- Minimum 2 years of experience.",
            title="Backend Developer",
            key="matched",
        ),
    )
    idx = ranker.build_index(jobs)
    person = candidate(
        "Distributed payment ledger gateway microservice platform with Python and SQL.",
        years_experience=2.0,
    )
    prefs = SearchPreferences(
        selected_roles=("Backend Developer",),
        filters=SearchFilters(max_results=10),
    )

    legacy_full = ranker.rank(person, idx, top_k=2, preferences=prefs, ordering_policy="legacy")
    assert [r.job_identity for r in legacy_full] == ["demo:sparse", "demo:matched"]
    assert legacy_full[0].final_score > legacy_full[1].final_score

    for policy in ("evidence_aware", "coverage_adjusted", "evidence_grouped"):
        top1 = ranker.rank(person, idx, top_k=1, preferences=prefs, ordering_policy=policy)
        assert len(top1) == 1
        assert top1[0].job_identity == "demo:matched"
        assert top1[0].rank == 1
        assert top1[0].legacy_rank == 2
        assert top1[0].final_score == legacy_full[1].final_score
