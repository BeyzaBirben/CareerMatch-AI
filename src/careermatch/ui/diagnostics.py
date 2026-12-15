import platform
import re
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from careermatch import __version__
from careermatch.matching.embeddings.config import MODEL_NAME, MODEL_REVISION, MODEL_ROOT
from careermatch.parsing.exceptions import ParseErrorCode, ParseWarning
from careermatch.services import RecommendationService
from careermatch.services.models import RecommendationItem
from careermatch.skills.exceptions import SkillErrorCode
from careermatch.skills.models import MentionStatus, SkillWarning
from careermatch.storage.maintenance import statistics
from careermatch.ui.evidence import current_pool, gaps, original_url
from careermatch.ui.session import Workflow

ANALYSIS_CODES = {*ParseErrorCode, *ParseWarning, *SkillWarning, *SkillErrorCode}
PARTS = {"retrieval", "skills", "experience", "role"}
MODEL_KEYS = (
    "matching_profile",
    "weights_source",
    "tfidf",
    "corpus",
    "semantic",
    "backend",
    "revision",
)
TIMINGS = (
    "planning synchronization_due_check synchronization repository_read filter_and_select "
    "tfidf_initialization encoder_initialization lexical_index semantic_index job_interpretation "
    "job_interpretation_cache_lookup job_interpretation_compute "
    "candidate_evidence candidate_encoding retrieval structured_matching hybrid_score "
    "ordering_policy sorting explanation_and_output hybrid_rank final_validation "
    "recommendation_total"
).split()
POOL_FIELDS = {
    "stored",
    "fresh_active",
    "invalid",
    "compatible",
    "incompatible",
    "unknown",
    "filter_rejected",
    "filter_unverifiable",
    "seniority_excluded",
    "seniority_unknown",
    "seniority_conflicting",
    "eligible",
    "selected",
    "omitted",
}
ITEM_FIELDS = {
    "rank",
    "identity",
    "title",
    "employer",
    "provider",
    "source_state",
    "published",
    "work_mode",
    "employment_type",
    "location",
    "availability",
    "checked_at",
    "fresh_until",
    "relative_score",
    "score_interpretation",
    "ordering_policy",
    "ordering_policy_version",
    "ordering_policy_parameters",
    "ordering_score",
    "legacy_rank",
    "ordering_reasons",
    "explanation",
    "evidence_limitation",
}
EMPTY = {
    "no_jobs_matching_filters",
    "empty_local_pool",
    "no_fresh_active_jobs",
    "no_geographically_eligible_jobs",
}


def codes(values):
    return [v for v in values if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,95}", v)]


def candidate(flow: Workflow, service):
    a, prefs = flow.analysis, flow.preferences
    ext = a.extraction if a else None
    fmt = Path(flow.upload[1]).suffix.lower().lstrip(".") if flow.upload else None
    mentions = {s.value: [] for s in MentionStatus}
    if ext:
        for m in ext.mentions:
            mentions[m.status.value].append(
                m.model_dump(mode="json", include={"skill_id", "name", "category"})
            )
    selected = set()
    if prefs:
        selected.update(prefs.accepted_detected_skills or ())
        selected.update(prefs.additional_confirmed_skills)
        selected.update(prefs.excluded_skills)
    status = "not_executed"
    parsing = extraction = "not_executed"
    warnings = []
    if a:
        status = a.status
        warnings = [code for code in a.warnings if code in ANALYSIS_CODES]
        if a.profile:
            parsing = extraction = "completed"
        elif any(code in set(SkillErrorCode) for code in warnings):
            parsing, extraction = "completed", "failed"
        else:
            parsing = "failed"
    elif flow.analysis_failed:
        status = "internal_error"
        parsing = extraction = "unavailable"
    elif flow.upload_too_large:
        status = "upload_too_large"
    if a and a.profile:
        fmt = a.profile.source_file_type
    return {
        "status": status,
        "format": fmt if fmt in ("pdf", "docx") else None,
        "parsing": parsing,
        "skill_extraction": extraction,
        "warning_codes": warnings,
        "taxonomy_version": ext.taxonomy_version if ext else None,
        "mentions": mentions,
        "detected_skills": ext.detected_skills if ext else None,
        "accepted": prefs.accepted_detected_skills if prefs else None,
        "excluded": prefs.excluded_skills if prefs else None,
        "additional_confirmed": prefs.additional_confirmed_skills if prefs else None,
        "selected_skill_catalog": [
            {"skill_id": skill.id, "name": skill.name, "category": skill.category}
            for skill in service.planner.taxonomy.skills
            if skill.name in selected
        ]
        if service and selected
        else [],
        "suggested_roles": [
            role.model_dump(mode="json", include={"role_id", "title", "title_tr", "category"})
            for role in a.suggested_roles
        ]
        if a
        else [],
        "selected_roles": prefs.selected_roles if prefs else None,
    }


def preferences(flow, source, geo):
    p, o = flow.preferences, flow.options
    filters = p.filters if p else None
    data = {
        "source": source,
        "source_mode": "live" if source == "live" else "demo",
        "confirmed": bool(p),
        "selected_roles": p.selected_roles if p else None,
        "years_experience": o.years_experience if o else None,
        "remote_only": filters.remote_only if filters else None,
        "employment_types": filters.employment_types if filters else None,
        "seniority_levels": filters.seniority_levels if filters else None,
        "max_age_days": filters.max_age_days if filters else None,
        "top_k": o.top_k if o else None,
        "language": o.language if o else None,
        "ordering_policy": o.ordering_policy if o else None,
        "request_mode": o.mode if o else None,
        "live_refresh_authorized": source == "live" and o.mode == "live_if_due" if o else None,
    }
    if geo and filters:
        data.update(country=filters.country, city=filters.city)
    return data


def recommendation(item: RecommendationItem, ids):
    row = item.model_dump(mode="json", include=ITEM_FIELDS)
    row.update(
        url=original_url(item.url),
        model_ids=ids,
        recognized_role=item.role_evidence.display_name if item.role_evidence else None,
        role_evidence=item.role_evidence.model_dump(
            mode="json",
            include={
                "original_title", "role_id", "display_name", "display_name_tr",
                "status", "method", "reason_codes", "source",
            },
        ) if item.role_evidence else None,
        seniority=item.seniority.model_dump(
            mode="json",
            include={
                "provider_label", "title_levels", "title_level", "provider_level",
                "employment_level", "level", "status", "source",
            },
        ) if item.seniority else None,
        seniority_compatibility=item.seniority_compatibility,
        role_code=next((c for c in codes(item.reason_codes) if c.startswith("ROLE_")), None),
        reason_codes=codes(item.reason_codes),
        metadata=item.metadata.model_dump(
            mode="json",
            include={
                "geography",
                "industries",
                "employment_labels",
                "employment_types",
                "seniority",
            },
        ),
        geography=item.geography.model_dump(mode="json", include={"status", "reason"})
        if item.geography
        else None,
        retrieval=item.retrieval.model_dump(
            mode="json",
            include={
                "lexical",
                "semantic",
                "normalized_semantic",
                "lexical_rank",
                "semantic_rank",
                "lexical_tied_rank",
                "semantic_tied_rank",
                "lexical_weight",
                "semantic_weight",
                "score",
                "warnings",
            },
        ),
        components=item.components.model_dump(mode="json", include=PARTS),
        quality=item.quality.model_dump(
            mode="json",
            include={
                "available_weight": True,
                "configured_weights": PARTS,
                "effective_weights": PARTS,
                "required_known": True,
                "preferred_known": True,
                "candidate_skill_evidence": True,
                "candidate_years_known": True,
                "job_years_known": True,
                "role_preference_known": True,
            },
        ),
        requirements=item.requirements.model_dump(
            mode="json",
            include={
                "units": {"__all__": {"category", "skills", "source"}},
                "minimum_years": True,
                "experience_scope": True,
                "interpretation_version": True,
                "experience": {
                    "__all__": {
                        "scope",
                        "kind",
                        "minimum_years",
                        "maximum_years",
                        "unit",
                        "skills",
                        "source",
                    }
                },
                "warnings": True,
            },
        ),
        skills=item.skills.model_dump(
            mode="json",
            include={
                "required": True,
                "preferred": True,
                "score": True,
                "category_coverage": True,
                "observations": {"__all__": {"name", "evidence"}},
                "matched_required": True,
                "missing_required": True,
                "matched_preferred": True,
                "missing_preferred": True,
                "satisfied_alternatives": True,
                "uncertain": True,
                "learning": True,
                "unclassified": True,
            },
        ),
        evidence=item.evidence.model_dump(
            mode="json",
            include={
                "ranking_basis",
                "description_quality",
                "evaluated_requirements",
                "positively_supported",
                "requirement_evidence",
                "absolute_suitability",
            },
        ),
        qualification_evidence=item.qualification_evidence.model_dump(
            mode="json",
            include={
                "tier",
                "has_assessable_qualification",
                "positive_signals",
                "negative_signals",
                "unsupported_signals",
                "unassessable_signals",
                "unassessable_components",
            },
        )
        if item.qualification_evidence
        else None,
    )
    row["requirements"]["unknown_count"] = len(item.requirements.unknown)
    technology_tenure = item.requirements.experience_scope == "specific" or any(
        entry.scope == "specific" for entry in item.requirements.experience
    )
    row["requirements"]["technology_tenure_assessable"] = False if technology_tenure else None
    return row


def skill_gaps(items):
    n, counts = gaps(items)
    return {
        "returned": len(items),
        "assessable": n,
        "insufficient_evidence": len(items) - n,
        "frequencies": {
            key: {
                name: {"numerator": freq, "denominator": n} for name, freq in sorted(tally.items())
            }
            for key, tally in counts.items()
        },
        "alternative_groups": [
            {"identity": item.identity, "category": unit.category, "skills": unit.skills}
            for item in items
            for unit in item.requirements.units
            if len(unit.skills) > 1
        ],
    }


def diagnostics(flow, ids):
    result = flow.result
    a = flow.analysis
    times = result.seconds if result else {}
    counts = result.counts if result else {}
    cache = result.cache if result else None
    interp = result.interpretation_cache if result else None
    sync = result.sync if result else None
    total = cache.hits + cache.misses if cache else 0
    interp_total = interp.hits + interp.misses if interp else 0
    status = (
        result.status if result else "internal_error" if flow.request_failed else "not_executed"
    )
    ranked = status in ("success", "partial_success")
    ranking = "completed" if ranked else "failed"
    if status in EMPTY:
        ranking = "empty"
    elif status == "not_executed":
        ranking = "not_executed"
    return {
        "status": status,
        "ranking": ranking,
        "model_ids": ids,
        "analysis_seconds": {
            k: a.seconds.get(k) if a else None for k in ("analysis", "parse", "skills")
        },
        "seconds": {k: times.get(k) for k in TIMINGS},
        "counts": {
            k: counts.get(k)
            for k in (
                "tfidf_initializations",
                "tfidf_fits",
                "encoder_initializations",
                "e5_initializations",
                "index_builds",
                "index_reuses",
                "candidate_encodings",
            )
        },
        "cache": {
            k: getattr(cache, k, None)
            for k in (
                "requested",
                "hits",
                "misses",
                "invalid",
                "recomputed",
                "stored",
                "encoder_calls",
                "lookup_seconds",
                "encoding_seconds",
                "persistence_seconds",
            )
        }
        | {"hit_rate": cache.hits / total if total else None},
        "interpretation_cache": {
            k: getattr(interp, k, None)
            for k in (
                "requested",
                "hits",
                "misses",
                "interpreter_calls",
                "insertions",
                "evictions",
                "invalidations",
                "lookup_seconds",
                "interpretation_seconds",
                "cache_version",
                "max_entries",
                "max_bytes",
            )
        }
        | {
            "invalidation_reasons": list(interp.invalidation_reasons) if interp else [],
            "hit_rate": interp.hits / interp_total if interp_total else None,
        },
        "sync": {
            "outcome": sync.outcome,
            "attempts": sync.attempts,
            "seconds": sync.seconds,
            "errors": codes(sync.errors),
        }
        if sync
        else None,
        "pool": result.pool.model_dump(include=POOL_FIELDS)
        if result and result.pool.selected_fingerprint
        else None,
        "ordering_policy": (
            result.recommendations[0].ordering_policy
            if result and result.recommendations
            else flow.options.ordering_policy if flow.options else "legacy"
        ),
        "ranked": result.pool.selected if ranked else 0 if status in EMPTY else None,
        "returned": len(result.recommendations) if result else None,
        "warning_codes": codes(result.warnings) if result else [],
    }


def system_status(flow, service, ids):
    runtime = {"python": platform.python_version()}
    for name in (
        "streamlit",
        "scikit-learn",
        "torch",
        "sentence-transformers",
        "transformers",
        "tokenizers",
        "huggingface-hub",
        "safetensors",
        "numpy",
    ):
        try:
            runtime[name] = version(name)
        except PackageNotFoundError:
            runtime[name] = None
    status = {
        "application_state": "failed"
        if flow.request_failed or flow.analysis_failed
        else flow.stage,
        "matching_profile": service.resources.profile if service else "legacy",
        "model_ids": ids,
        "runtime": runtime,
        "e5_model": MODEL_NAME,
        "e5_revision": MODEL_REVISION,
        "local_weights_present": (MODEL_ROOT / MODEL_REVISION / "model.safetensors").is_file(),
        "tfidf_initialized": None,
        "encoder_initialized": None,
        "e5_initialized": None,
        "interpretation_cache": None,
        "permissions": None,
        "storage": None,
    }
    if service is None:
        return status
    resources = service.resources
    with resources.lock:
        encoder = resources._encoder
        status.update(
            tfidf_initialized=resources._baseline is not None,
            encoder_initialized=encoder is not None,
            e5_initialized=encoder is not None and encoder.real_model,
        )
    snap = resources.interpretation_cache.snapshot()
    status["interpretation_cache"] = {
        "scope": "process_local_shared_read_time",
        "entries": snap.entries,
        "max_entries": snap.max_entries,
        "payload_bytes": snap.payload_bytes,
        "max_bytes": snap.max_bytes,
        "total_evictions": snap.total_evictions,
        "total_invalidations": snap.total_invalidations,
        "last_invalidation_reason": snap.last_invalidation_reason,
        "cache_version": snap.cache_version,
    }
    try:
        repo = service.repo
        with repo.db.connection() as conn:
            status["permissions"] = {
                name: {
                    action: repo.allowed(conn, name, action)
                    for action in ("retrieve", "process", "persist", "embeddings", "display")
                }
                | {"export_descriptions": False}
                for name in ("jobicy", "lever", "greenhouse")
            }
        stats = statistics(repo)
        sync = next((s for s in stats["sync_state"] if s["provider"] == "jobicy"), {})
        status["storage"] = {
            "jobs": stats["jobs"],
            "cached_embeddings": stats["cached_embeddings"],
            "availability": {
                k: stats["availability"][k]
                for k in (
                    "fresh_active",
                    "closed",
                    "stale",
                    "unknown",
                    "unchecked",
                    "verification_failed",
                    "retention_due",
                )
            },
            "latest_sync": stats["latest_sync"],
            "sync_state": {k: sync.get(k) for k in ("attempted", "successful", "next_allowed")},
        }
    except (OSError, ValueError):
        pass
    return status


def checked_entries(flow, source, service):
    result = flow.result
    if not result or not result.recommendations:
        return {}
    if (
        service is None
        or flow.expired
        or result.status not in ("success", "partial_success")
        or result.source_mode != service.repo.db.config.mode
        or result.source_mode != ("live" if source == "live" else "demo")
    ):
        raise ValueError("Invalid snapshot")
    pool = current_pool(flow, service)
    if not pool:
        raise ValueError("Expired snapshot")
    entries = {e.identity: e.stored.listing.job for e in pool.entries}
    if any(
        i.identity not in entries
        or i.provider != "jobicy"
        or i.source_state != result.source_mode
        or entries[i.identity].source_state != i.source_state
        for i in result.recommendations
    ):
        raise ValueError("Unavailable snapshot")
    return entries


def build_report(
    flow: Workflow,
    source: str,
    service: RecommendationService | None,
    *,
    geo=False,
    descriptions=False,
):
    entries = checked_entries(flow, source, service)
    result = flow.result
    ids = {k: result.model_ids.get(k) if result else None for k in MODEL_KEYS}
    items = result.recommendations if result else ()
    prefs = preferences(flow, source, geo)
    system = system_status(flow, service, ids)
    details = {
        "candidate_analysis.json": candidate(flow, service),
        "preferences.json": prefs,
        "recommendations.json": [recommendation(i, ids) for i in items],
        "skill_gaps.json": skill_gaps(items),
        "diagnostics.json": diagnostics(flow, ids),
        "system_status.json": system,
    }
    omitted = {}
    if "country" not in prefs:
        omitted["geographic_preferences"] = "not_requested" if prefs["confirmed"] else "unavailable"
    if source not in ("demo", "test"):
        omitted["job_descriptions.json"] = "no_redistribution_permission"
    elif not descriptions or not items:
        omitted["job_descriptions.json"] = "not_requested" if items else "unavailable"
    else:
        synthetic = [entries[i.identity] for i in items]
        if all(
            j.source_state == "demo"
            and re.fullmatch(r"https://jobicy\.com/jobs/[1-6]-synthetic", str(j.url))
            for j in synthetic
        ):
            details["job_descriptions.json"] = [
                {"identity": j.identity, "description": j.description or None} for j in synthetic
            ]
        else:
            omitted["job_descriptions.json"] = "unapproved_source"
    manifest = {
        "schema_version": "1.0",
        "app_version": __version__,
        "generated_at": datetime.now(UTC).isoformat(),
        "ranking_snapshot_at": flow.generated.astimezone(UTC).isoformat()
        if flow.generated and items
        else None,
        "source_mode": prefs["source_mode"],
        "source": source,
        "explanation_language": prefs["language"],
        "matching_profile": system["matching_profile"],
        "ordering_policy": details["diagnostics.json"]["ordering_policy"],
        "freshness": "current" if items else "no_recommendations",
        "omitted": omitted,
        "geographic_preferences_included": "country" in prefs,
        "descriptions_included": "job_descriptions.json" in details,
    }
    return manifest, details
