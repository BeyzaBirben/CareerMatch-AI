import numpy as np
import pytest

from careermatch.matching import (
    MatchingError,
    MatchingErrorCode,
    MatchingLimits,
    MatchWarning,
    TfidfBaseline,
    build_job_index,
    rank_job_index,
    rank_jobs,
)
from careermatch.schemas import CandidateProfile


def test_related_jobs_rank_above_unrelated_and_scores_are_finite(baseline, job_factory):
    jobs = [
        job_factory("backend"),
        job_factory("artist", "Graphic Artist", "Typography illustration"),
    ]
    results = rank_jobs(baseline, "Python FastAPI PostgreSQL backend", jobs)
    assert [result.job.external_id for result in results] == ["backend", "artist"]
    assert results[0].cosine_similarity > results[1].cosine_similarity
    assert all(
        np.isfinite(result.cosine_similarity) and 0 <= result.cosine_similarity <= 1
        for result in results
    )
    assert [result.rank for result in results] == [1, 2]


def test_ties_use_stable_identity_independent_of_input_order(baseline, job_factory):
    jobs = [job_factory("z"), job_factory("a")]
    left = rank_jobs(baseline, "Python", jobs)
    right = rank_jobs(baseline, "Python", list(reversed(jobs)))
    assert left == right
    assert [result.job.external_id for result in left] == ["a", "z"]


@pytest.mark.parametrize("top_k", [1, 2, 4])
def test_top_k(top_k, baseline, job_factory):
    jobs = [job_factory("one"), job_factory("two")]
    assert len(rank_jobs(baseline, "Python", jobs, top_k=top_k)) == min(top_k, 2)


@pytest.mark.parametrize("top_k", [0, -1, True, 1.5, 5001])
def test_invalid_top_k(top_k, baseline, job_factory):
    with pytest.raises(MatchingError):
        rank_jobs(baseline, "Python", [job_factory("one")], top_k=top_k)


def test_duplicate_identities_rejected(baseline, job_factory):
    with pytest.raises(MatchingError) as error:
        rank_jobs(baseline, "Python", [job_factory("same"), job_factory("same")])
    assert error.value.code == MatchingErrorCode.DUPLICATE_JOBS


def test_no_jobs_and_zero_vector_candidate(baseline, job_factory):
    assert rank_jobs(baseline, "", []) == ()
    result = rank_jobs(baseline, "qzxprivate", [job_factory("one")])[0]
    assert result.cosine_similarity == 0.0
    assert result.lexical_overlap == ()
    assert MatchWarning.CANDIDATE_ZERO_VECTOR in result.warnings
    assert "NO_SHARED_LEXICAL_FEATURES" in result.reason_codes


def test_title_only_and_zero_vector_job_are_explicit(baseline, job_factory):
    title = job_factory("title_only", title="Python Developer", description="")
    result = rank_jobs(baseline, "Python", [title])[0]
    assert result.cosine_similarity > 0
    assert MatchWarning.TITLE_ONLY in result.warnings
    unseen = job_factory("unseen", title="QuasarVector", description="FluxCompiler")
    zero = rank_jobs(baseline, "Python", [unseen])[0]
    assert zero.cosine_similarity == 0
    assert MatchWarning.JOB_ZERO_VECTOR in zero.warnings


@pytest.mark.parametrize("state", ["demo", "dataset", "live", "cached"])
def test_metadata_source_state_and_urls_preserved(state, baseline, job_factory):
    job = job_factory("synthetic", state=state)
    result = rank_jobs(baseline, "Python", [job])[0]
    assert result.job == job
    assert result.job.source_state == state
    assert result.job.url == job.url
    assert result.job.posted_at is None
    ranked = result.to_ranked_job()
    assert ranked.job == job
    assert ranked.final_score == result.cosine_similarity
    assert (
        ranked.semantic_score
        is ranked.skill_score
        is ranked.experience_score
        is ranked.role_score
        is None
    )
    assert ranked.matched_skills == ranked.missing_skills == ()
    assert "TFIDF_BASELINE_ONLY" in ranked.reason_codes


def test_candidate_representation_is_raw_text_without_structured_boosting(baseline, job_factory):
    candidate = CandidateProfile(
        source_file_type="pdf",
        clean_text="Python backend",
        confirmed_skills=["C++", "Docker"],
        target_roles=["Data Analyst"],
    )
    jobs = [job_factory("one")]
    assert rank_jobs(baseline, candidate, jobs) == rank_jobs(baseline, candidate.clean_text, jobs)


def test_explanations_are_limited_taxonomy_lexical_features_not_skills(baseline, job_factory):
    result = rank_jobs(
        baseline, "PRIVATE_PERSON Python FastAPI PostgreSQL Docker", [job_factory("one")]
    )[0]
    assert 0 < len(result.lexical_overlap) <= 5
    assert all(
        term.term in baseline.vocabulary and term.contribution > 0
        for term in result.lexical_overlap
    )
    assert "PRIVATE" not in result.model_dump_json()
    assert result.score_interpretation == "lexical_similarity_not_hiring_probability"
    assert result.to_ranked_job().matched_skills == ()


def test_reusable_index_matches_direct_ranking(baseline, job_factory):
    jobs = [
        job_factory("one"),
        job_factory("two", title="React Developer", description="React CSS"),
    ]
    index = build_job_index(baseline, jobs)
    for query in ("Python", "React", ""):
        assert rank_job_index(baseline, query, index) == rank_jobs(baseline, query, jobs)
    assert "Python" not in repr(index)
    assert not index.matrix.data.flags.writeable


def test_index_for_different_model_is_rejected(training, baseline, job_factory):
    from careermatch.matching import TfidfConfig

    other = TfidfBaseline(TfidfConfig(ngram_range=(1, 1))).fit(training)
    with pytest.raises(MatchingError):
        rank_job_index(other, "Python", build_job_index(baseline, [job_factory("one")]))


def test_job_count_and_combined_text_limits(training, job_factory):
    model = TfidfBaseline(limits=MatchingLimits(max_jobs=1)).fit(training)
    with pytest.raises(MatchingError):
        rank_jobs(model, "Python", [job_factory("one"), job_factory("two")])
    small = TfidfBaseline(limits=MatchingLimits(max_text_characters=150)).fit(training)
    with pytest.raises(MatchingError):
        rank_jobs(small, "Python", [job_factory("long", description="Python " * 100)])


def test_structured_job_skills_do_not_silently_change_primary_baseline(baseline, job_factory):
    job = job_factory("one")
    values = job.model_dump()
    values["required_skills"] = ["C++", "C#", "React"]
    from careermatch.schemas import CanonicalJob

    other = CanonicalJob.model_validate(values)
    left = rank_jobs(baseline, "Python", [job])[0]
    right = rank_jobs(baseline, "Python", [other])[0]
    assert left.cosine_similarity == right.cosine_similarity
