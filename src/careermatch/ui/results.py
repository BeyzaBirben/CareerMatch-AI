from datetime import UTC, datetime
from html import escape

import streamlit as st

from careermatch.matching.embeddings.config import MODEL_NAME, MODEL_REVISION, MODEL_ROOT
from careermatch.matching.hybrid.models import ExperienceEvidence
from careermatch.services.models import RecommendationItem
from careermatch.storage.maintenance import statistics
from careermatch.storage.sync import SyncCoordinator
from careermatch.ui.evidence import gaps, original_url, requirement_labels
from careermatch.ui.i18n import TEXT
from careermatch.ui.presentation import bars, summary
from careermatch.ui.report import report_panel
from careermatch.ui.resources import current_snapshot, ranking_service
from careermatch.ui.session import Workflow


def moment(value: datetime | None, t) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC") if value else t("unavailable")


def number(value: float | None, t) -> str:
    return t("unknown_value") if value is None else f"{value:.4f}"


@st.fragment(run_every=15)
def check_visible_result(flow: Workflow, source: str) -> None:
    if flow is not st.session_state.flow or st.session_state.page not in ("matches", "gaps"):
        return
    try:
        current = current_snapshot(flow, ranking_service(source))
    except (OSError, ValueError):
        current = False
    if not current:
        flow.expired = True
        st.rerun()


def visible(flow: Workflow, source: str, t) -> bool:
    if not flow.expired:
        check_visible_result(flow, source)
    if flow.expired:
        st.warning(t("historical"))
        return False
    st.caption(t("passive_note"))
    return True


def sync_label(outcome: str, demo: bool, t) -> str:
    if outcome == "empty":
        return t("sync_empty")
    if demo and outcome == "deferred":
        return t("sim_deferred")
    return t(outcome) if outcome in TEXT else t("unavailable")


def diagnostics(flow: Workflow, t) -> None:
    result = flow.result
    if result is None:
        return
    interp = result.interpretation_cache
    with st.expander(t("diagnostics")):
        for key, value in (
            ("seconds", round(result.seconds.get("recommendation_total", 0), 3)),
            ("hits", result.cache.hits),
            ("misses", result.cache.misses),
            ("interp_hits", interp.hits),
            ("interp_misses", interp.misses),
            ("interp_calls", interp.interpreter_calls),
            ("interp_seconds", round(result.seconds.get("job_interpretation", 0), 4)),
            ("tfidf_initializations", result.counts.get("tfidf_initializations", 0)),
            ("e5_initializations", result.counts.get("e5_initializations", 0)),
            ("sim_attempts" if result.source_mode == "demo" else "attempts", result.sync.attempts),
            (
                "sim_sync" if result.source_mode == "demo" else "latest_sync",
                sync_label(result.sync.outcome, result.source_mode == "demo", t),
            ),
        ):
            st.text(f"{t(key)} · {value}")
        if result.warnings:
            st.text(" · ".join(result.warnings))


def title_details(item: RecommendationItem, flow: Workflow, t) -> None:
    role = item.role_evidence
    display = role.display_name if role else None
    if role and st.session_state.get("language") == "tr":
        display = role.display_name_tr or display
    st.text(f"{t('recognized_role')} · {display or t('unknown_value')}")
    if role:
        st.text(f"{t('role_status')} · {t('role_' + role.status)}")
    role_code = next(
        (code for code in item.reason_codes if code.startswith("ROLE_")), "ROLE_UNKNOWN"
    )
    st.text(f"{t('role_comparison')} · {t(role_code) if role_code in TEXT else role_code}")

    seniority = item.seniority
    if seniority is None:
        return
    level = t("seniority_" + (seniority.level or seniority.status))
    st.text(f"{t('seniority_resolved')} · {level}")
    title_levels = ", ".join(t("seniority_" + value) for value in seniority.title_levels)
    st.text(f"{t('seniority_title')} · {title_levels or t('unknown_value')}")
    provider_label = seniority.provider_label or t("unknown_value")
    st.text(f"{t('seniority_provider')} · {provider_label}")
    if seniority.employment_level:
        st.text(f"{t('seniority_employment')} · {t('seniority_' + seniority.employment_level)}")
    levels = flow.preferences.filters.seniority_levels if flow.preferences.filters else ()
    selected = ", ".join(t("seniority_" + value) for value in levels)
    st.text(f"{t('seniority_levels')} · {selected or t('seniority_unrestricted')}")
    if item.seniority_compatibility:
        st.text(
            t("seniority_compatibility") + " · " + t("seniority_" + item.seniority_compatibility)
        )


def experience_duration(entry: ExperienceEvidence, t) -> str:
    low, high = entry.minimum_years, entry.maximum_years
    if low is None and high is None:
        return t("unknown_value")
    months = entry.unit == "months"
    scale = 12 if months else 1
    if low is not None:
        low *= scale
    if high is not None:
        high *= scale
    if low is None:
        value = t("experience_up_to", value=f"{high:g}")
    elif high is None or high == low:
        value = f"{low:g}"
    else:
        value = f"{low:g}–{high:g}"
    unit = "month" if months else "year"
    singular = low == 1 and high in (None, 1) or low is None and high == 1
    return f"{value} {t(unit + ('_one' if singular else '_many'))}"


def experience_details(item: RecommendationItem, flow: Workflow, t) -> None:
    requirements = item.requirements
    general_minimum = (
        requirements.minimum_years if requirements.experience_scope == "general" else None
    )
    for key, years in (("years", flow.options.years_experience), ("minimum", general_minimum)):
        value = (
            t("unknown_value")
            if years is None
            else f"{years:g} {t('year_one' if years == 1 else 'year_many')}"
        )
        st.text(f"{t(key)} · {value}")

    specific = requirements.experience_scope == "specific"
    for entry in requirements.experience:
        specific |= entry.scope == "specific"
        if (
            entry.scope == "general"
            and entry.kind == "mandatory"
            and entry.minimum_years is not None
            and entry.minimum_years == general_minimum
            and entry.maximum_years is None
            and entry.unit == "years"
        ):
            continue

        fields = []
        if entry.scope == "specific":
            fields.append(t("requirement_experience_specific"))
            if entry.skills:
                fields.append(" / ".join(entry.skills))
        fields += [
            t("requirement_experience_" + entry.kind),
            experience_duration(entry, t),
        ]
        st.text(" · ".join(fields))

    if specific:
        st.caption(t("requirement_tenure_unknown"))
    for code in requirements.warnings:
        if code in TEXT:
            st.caption(t(code))


def card(item: RecommendationItem, flow: Workflow, t) -> None:
    demo = item.source_state == "demo"
    with st.container(border=True):
        st.html(f'<h3 class="cm-job-title">{item.rank}. {escape(item.title)}</h3>')
        attribution = t("demo_source") if demo else item.provider.title()
        st.text(f"{item.employer or t('unavailable')}  ·  {attribution}")
        a, b = st.columns(2)
        a.metric(t("score"), number(item.relative_score, t))
        b.metric(t("weight"), number(item.quality.available_weight, t))
        if item.ordering_policy != "legacy":
            legacy_rank_text = (
                str(item.legacy_rank) if item.legacy_rank is not None else t("unknown_value")
            )
            st.caption(
                f"{t('ordering_score_label')} · {number(item.ordering_score, t)}   |   "
                f"{t('legacy_rank_label')} · {legacy_rank_text}"
            )
        if item.evidence.ranking_basis == "retrieval_only":
            st.warning(t("retrieval_only"))
        if item.qualification_evidence is not None:
            st.text(
                f"{t('qualification_tier')} · "
                f"{t('qualification_tier_' + item.qualification_evidence.tier)}"
            )
            if (
                item.qualification_evidence.tier == "text_and_role_only"
                and item.evidence_limitation
            ):
                st.caption(item.evidence_limitation)
            if "EXPERIENCE_SHORTFALL" in item.qualification_evidence.negative_signals:
                st.caption(t("experience_shortfall_label"))
            if "MANDATORY_SKILLS_UNSUPPORTED" in item.qualification_evidence.unsupported_signals:
                st.caption(t("required_skills_unsupported_label"))
            if item.components.experience is None and any(
                signal in item.qualification_evidence.unassessable_signals
                for signal in (
                    "NO_GENERAL_EXPERIENCE_REQUIREMENT",
                    "TECHNOLOGY_TENURE_UNASSESSABLE",
                    "MISSING_CANDIDATE_EXPERIENCE",
                )
            ):
                st.caption(t("experience_unassessable_label"))
        st.text(t(item.evidence.requirement_evidence))
        st.caption(t("weight_note"))
        geo = t(item.geography.status) if item.geography else t("unknown_value")
        work = t("remote_mode" if item.work_mode == "remote" else item.work_mode)
        employment = (
            t(item.employment_type) if item.employment_type in TEXT else item.employment_type
        )
        st.text(" · ".join(filter(None, (work, employment, item.metadata.geography, geo))))
        check_label = t("sim_checked" if demo else "checked")
        st.caption(
            f"{t('published')} · {moment(item.published, t)}   |   "
            f"{check_label} · {moment(item.checked_at, t)}"
        )
        with st.expander(t("details")):
            st.write(f"**{t('retrieval_metrics')}**")
            lexical, semantic, fusion = st.columns(3)
            for column, label, value in (
                (lexical, "lexical", item.retrieval.lexical),
                (semantic, "semantic", item.retrieval.semantic),
                (fusion, "retrieval", item.retrieval.score),
            ):
                column.caption(t(label))
                column.text(str(value) if value is not None else t("unknown_value"))
            st.write(f"**{t('hybrid_parts')} · {t('nominal')}**")
            weights = item.quality.configured_weights.model_dump()
            bars(
                [
                    (f"{t(k)} · {weights[k]:.0%}", v, t("unknown_value") if v is None else str(v))
                    for k, v in item.components.model_dump().items()
                ]
            )
            effective = item.quality.effective_weights.model_dump()
            st.caption(t("effective") + " · " + " / ".join(
                f"{t(k)} {number(v, t)}" for k, v in effective.items()
            ))
            experience_details(item, flow, t)
            st.text(f"{t('roles')} · {', '.join(flow.preferences.selected_roles)}")
            title_details(item, flow, t)
            st.text(f"{t('quality')} · {t(item.evidence.description_quality)}")
            for key in (
                "matched_required",
                "missing_required",
                "matched_preferred",
                "missing_preferred",
            ):
                groups = ", ".join(sorted(requirement_labels(item, key)))
                st.text(f"{t(key)} · {groups or t('none_observed')}")
            if item.skills.uncertain:
                st.text(f"{t('uncertain_skill_evidence')} · {', '.join(item.skills.uncertain)}")
            if item.skills.satisfied_alternatives:
                st.text(f"{t('alternatives')} · {', '.join(item.skills.satisfied_alternatives)}")
            st.caption(f"{t('explanation')} · {flow.options.language.upper()}")
            st.text(item.explanation)
            if item.ordering_reasons:
                st.text(
                    f"{t('ordering_policy')} · {t('ordering_policy_' + item.ordering_policy)} "
                    f"({item.ordering_policy_version})"
                )
                st.caption(
                    f"{t('ordering_reasons_label')} · {' · '.join(item.ordering_reasons)}"
                )
            st.caption(t("codes"))
            st.text(" · ".join(item.reason_codes))
        url = original_url(item.url)
        if url and item.source_state == "live":
            st.link_button(t("original"), url)


def matches_page(flow: Workflow, source: str, t) -> None:
    st.title(t("matches"))
    if not flow.preferences:
        st.info(t("need_prefs" if flow.analysis and flow.analysis.profile else "need_resume"))
        return
    if st.button(t("generate"), key="generate", type="primary", disabled=flow.busy):
        flow.busy = True
        flow.invalidate()
        try:
            with st.spinner(t("wait")):
                service = ranking_service(source)
                flow.result = service.recommend(
                    flow.analysis.profile, flow.preferences, flow.options
                )
                flow.generated = service.repo.now()
        except Exception:
            flow.result = None
            flow.request_failed = True
        finally:
            flow.busy = False
    if not flow.result:
        if flow.request_failed:
            st.error(t("internal_error"))
            report_panel(flow, source, t)
        else:
            st.info(t("no_result"))
        return
    result = flow.result
    st.caption(f"{t('snapshot')} · {moment(flow.generated, t)}")
    if result.status != "success":
        st.warning(t(result.status if result.status in TEXT else "internal_error"))
    for warning in result.warnings:
        if warning in TEXT:
            st.warning(t(warning))
    if result.sync.outcome in ("deferred", "already_running", "failed", "rate_limited"):
        st.info(
            t(
                "sim_deferred"
                if source != "live" and result.sync.outcome == "deferred"
                else result.sync.outcome
            )
        )
    if result.recommendations and not visible(flow, source, t):
        return
    p = result.pool
    if result.status == "no_jobs_matching_filters" and p.seniority_excluded and not p.eligible:
        st.info(t("seniority_empty"))
    summary(
        [
            (t("sim_active" if source != "live" else "fresh_active"), p.fresh_active),
            (t("eligible"), p.eligible),
            (t("ranked"), p.selected),
            (t("returned"), len(result.recommendations)),
        ]
    )
    with st.expander(t("pool")):
        st.text(f"{t('stored')} · {p.stored}")
        st.text(
            "   ·   ".join(
                f"{t(k)} {getattr(p, k)}"
                for k in ("compatible", "incompatible", "unknown", "omitted")
            )
        )
        if p.seniority_unknown or p.seniority_conflicting or p.seniority_excluded:
            st.text(
                "   ·   ".join(
                    f"{t(k)} {getattr(p, k)}"
                    for k in ("seniority_unknown", "seniority_conflicting", "seniority_excluded")
                )
            )
    if p.omitted:
        st.warning(f"{t('truncated')} {t('omitted')} · {p.omitted}")
    if result.recommendations:
        st.caption(t("relative_note"))
        if result.recommendations[0].ordering_policy != "legacy":
            st.caption(
                f"{t('ordering_policy')} · "
                f"{t('ordering_policy_' + result.recommendations[0].ordering_policy)}"
            )
    for item in result.recommendations:
        card(item, flow, t)
    diagnostics(flow, t)
    report_panel(flow, source, t, ranking_service(source))


def gap_page(flow: Workflow, source: str, t) -> None:
    st.title(t("gaps"))
    if not flow.result or not flow.result.recommendations:
        st.info(t("no_result"))
        return
    if not visible(flow, source, t):
        return
    items = flow.result.recommendations
    n, counts = gaps(items)
    st.write(t("coverage", n=n, total=len(items)))
    st.caption(t("gap_note"))
    summary([(t("returned"), len(items)), (t("assessed"), n), (t("unassessed"), len(items) - n)])
    if not n:
        st.info(t("no_assessment"))
        return
    for first, second in (
        ("matched_required", "missing_required"),
        ("matched_preferred", "missing_preferred"),
    ):
        for column, key in zip(st.columns(2), (first, second), strict=True):
            with column.container(border=True):
                st.subheader(t(key))
                tally = counts[key]
                if tally:
                    bars(
                        [
                            (name, freq, f"{freq} / {n}")
                            for name, freq in sorted(
                                tally.items(), key=lambda pair: (-pair[1], pair[0])
                            )
                        ],
                        maximum=n,
                    )
                else:
                    st.caption(t("none_observed"))


def source_status(source: str, t) -> None:
    try:
        repo = ranking_service(source).repo
        stats = statistics(repo)
        due = SyncCoordinator(repo).due()
    except (ValueError, OSError):
        st.info(t("storage_unavailable"))
        return
    st.text(f"{t('fresh_active')} · {stats['availability']['fresh_active']}")
    st.text(f"{t('sync_state')} · {t(due) if due in TEXT else due}")
    state = next(iter(stats["sync_state"]), {})
    for key in ("successful", "next_allowed"):
        st.text(f"{t(key)} · {state.get(key) or t('unavailable')}")


def status_page(flow: Workflow, source: str, t) -> None:
    st.title(t("status"))
    st.subheader(t("application"))
    st.text(t(flow.stage))
    try:
        service = ranking_service(source)
        if not service.repo.db.path.is_file():
            st.info(t("storage_unavailable"))
            if st.button(t("init")):
                service.initialize_storage()
                st.rerun()
            return
        stats = statistics(service.repo)
        due = SyncCoordinator(service.repo).due()
        with service.repo.db.connection() as conn:
            permitted = service.repo.allowed(conn, "jobicy", "display")
    except (OSError, ValueError):
        st.error(t("storage_unavailable"))
        return
    demo = source != "live"
    st.subheader(t("demo_source") if demo else "Jobicy")
    st.caption(t("demo_scope" if demo else "scope_body"))
    permission = t("sim_permission" if demo else "permission")
    st.text(
        f"{permission} · {t('allowed' if permitted else 'disabled')}   |   "
        f"Lever / Greenhouse · {t('disabled')}"
    )
    with st.container(border=True):
        st.subheader(t("storage"))
        summary(
            [
                (t("stored"), stats["jobs"]),
                (
                    t("sim_active" if demo else "fresh_active"),
                    stats["availability"]["fresh_active"],
                ),
            ]
            + [
                (t(k), stats["availability"][k])
                for k in ("closed", "stale", "unknown", "unchecked")
            ]
        )
    with st.container(border=True):
        st.subheader(t("sim_sync" if demo else "sync_history"))
        latest = stats["latest_sync"] or "unavailable"
        st.text(f"{t('latest_sync')} · {sync_label(latest, demo, t)}")
        due_label = "sim_deferred" if demo and due == "deferred" else due
        st.text(f"{t('sync_state')} · {t(due_label)}")
        state = next(iter(stats["sync_state"]), {})
        for key in ("attempted", "successful", "next_allowed"):
            st.text(f"{t(key)} · {state.get(key) or t('unavailable')}")
    with st.container(border=True):
        st.subheader(t("resources"))
        st.text(f"{t('active_profile')} · {service.resources.profile}")
        if flow.result and flow.result.status == "model_unavailable":
            st.warning(t("latest_model_failure"))
        st.text(MODEL_NAME if source != "test" else t("test"))
        present = (MODEL_ROOT / MODEL_REVISION / "model.safetensors").is_file()
        st.text(f"{t('installed')} · {t('yes' if present else 'no')}")
        with service.resources.lock:
            for label, obj in [
                ("TF-IDF", service.resources._baseline),
                ("E5" if source != "test" else t("test"), service.resources._encoder),
            ]:
                st.text(f"{label} · {t('loaded' if obj is not None else 'idle')}")
    with st.container(border=True):
        st.subheader(t("job_vectors"))
        st.text(f"{t('cache')} · {stats['cached_embeddings']}")
    snap = service.resources.interpretation_cache.snapshot()
    with st.container(border=True):
        st.subheader(t("job_interpretation_cache"))
        st.text(f"{t('interp_entries')} · {snap.entries} / {snap.max_entries}")
        st.text(f"{t('interp_payload')} · {snap.payload_bytes} / {snap.max_bytes}")
        st.text(f"{t('interp_evictions')} · {snap.total_evictions}")
    if flow.result:
        diagnostics(flow, t)
    else:
        st.caption(t("no_request"))
