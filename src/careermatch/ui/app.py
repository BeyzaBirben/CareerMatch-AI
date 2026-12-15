from collections import Counter

import streamlit as st
from pydantic import ValidationError

from careermatch.config import Settings
from careermatch.contracts.enums import EmploymentType
from careermatch.matching.embeddings.config import MODEL_NAME
from careermatch.matching.hybrid.config import HybridRankingConfig
from careermatch.parsing.limits import MIB
from careermatch.services import RecommendationConfig
from careermatch.ui.i18n import TEXT, translator
from careermatch.ui.presentation import bars, summary
from careermatch.ui.report import report_panel
from careermatch.ui.resources import candidate_service
from careermatch.ui.results import gap_page, matches_page, source_status, status_page
from careermatch.ui.session import Workflow

PAGES = ("overview", "resume", "profile", "preferences", "matches", "gaps", "status", "about")
STYLE = """
<style>
[data-testid="stCaptionContainer"] {opacity:.85}
.cm-hero {background:#16334e;color:#fff;padding:clamp(16px,2.5vw,32px);
border-radius:16px;margin:0 0 4px;border-left:6px solid #56cab6}
.cm-hero h2 {font-family:Georgia,serif;font-weight:500;letter-spacing:-.035em;line-height:1.06;
font-size:clamp(30px,3.6vw,48px);color:white;margin:0 0 8px;padding:0;max-width:690px}
.cm-hero p {font-size:1.05rem;max-width:590px;color:#e3edf4;margin:0;line-height:1.6}
.cm-brand {display:flex;align-items:center;gap:10px;font-weight:700;font-size:1.1rem;
margin:0 0 16px}
.cm-symbol {display:inline-grid;place-items:center;color:white;background:#176b64;
width:38px;height:38px;border-radius:12px;font-family:Georgia,serif;font-size:24px}
.cm-card-title {font-weight:650;font-size:1.18rem;color:#17354e;margin:0 0 8px}
.cm-card-body {line-height:1.5;margin:0;color:#43576b}
.cm-features,.cm-summary {display:grid;gap:10px}
.cm-features {grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:960px){.cm-features {grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:520px){.cm-features {grid-template-columns:1fr}}
.cm-pipeline {display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;list-style:none;
padding:0;margin:0}.cm-pipeline li {background:#e4f2ee;color:#19483f;border-radius:6px;
padding:6px 10px;font-weight:600}.cm-pipeline li+li:before {content:"→ ";color:#176b64}
.cm-features article,.cm-summary div {padding:12px 15px;border:1px solid #ccd8e4;
border-radius:10px;background:#fff}
.cm-features article {border-top:3px solid #237e77}
.cm-summary {grid-template-columns:repeat(auto-fit,minmax(min(125px,100%),1fr));margin:0;padding:0}
.cm-summary dt {color:#43576b;font-size:.88rem}.cm-summary dd {margin:0;color:#16334e;
font-size:1.45rem;font-weight:650;font-variant-numeric:tabular-nums}
.cm-bars {display:grid;gap:.55rem}.cm-bars div {display:grid;grid-template-columns:1fr auto;
align-items:baseline;gap:0 12px}.cm-bars strong {font-variant-numeric:tabular-nums;
font-size:.85rem;overflow-wrap:anywhere}.cm-bars meter {grid-column:1/-1;width:100%;height:.85rem}
.cm-job-title {margin:0;color:#17354e;overflow-wrap:anywhere}
</style>
"""


def navigate(page: str) -> None:
    st.session_state.page = page
    st.session_state[f"nav_{st.session_state.view_epoch}"] = page


def change_language() -> None:
    st.session_state.view_epoch += 1


def select_page(key: str) -> None:
    st.session_state.page = st.session_state[key]


def reset() -> None:
    st.session_state.flow = st.session_state.flow.replace()
    st.session_state.uploader_epoch += 1
    for key in list(st.session_state):
        if key.startswith("edit_"):
            del st.session_state[key]


def switch(source: str | None = None, *, key: str | None = None) -> None:
    selected = source if source is not None else st.session_state[key]
    if source is None and selected == st.session_state.mode:
        return
    if selected != st.session_state.mode:
        reset()
    st.session_state.mode = selected
    if source is not None:
        st.session_state[f"source_{st.session_state.view_epoch}"] = selected
    navigate("resume")


def go(t, key: str, target: str, primary: bool = False) -> None:
    st.button(
        t(key),
        key=f"go_{key}",
        on_click=navigate,
        args=(target,),
        type="primary" if primary else "secondary",
    )


def overview(t) -> None:
    st.title("CareerMatch AI")
    st.html(f'<div class="cm-hero"><h2>{t("hero")}</h2><p>{t("intro")}</p></div>')
    a, b = st.columns(2)
    with a:
        go(t, "start", "resume", True)
    with b:
        st.button(t("try_demo"), on_click=switch, args=("demo",))
    st.write(t("steps"))
    features = "".join(
        f'<article><p class="cm-card-title">{t("feat_" + key)}</p>'
        f'<p class="cm-card-body">{t("brief_" + key)}</p></article>'
        for key in ("cv", "sem", "exp", "gap", "jobs", "priv")
    )
    st.html(f'<section class="cm-features">{features}</section>')
    with st.expander(t("private")):
        st.write(t("privacy"))
    st.caption(t("scope_body"))


def uploaded(key: str, limit_mib: int) -> None:
    value = st.session_state.get(key)
    if value is not None and value.size > limit_mib * MIB:
        reset()
        st.session_state.flow.upload_too_large = True
        return
    content = (value.getvalue(), value.name) if value is not None else None
    st.session_state.flow = st.session_state.flow.replace(content)


def sample(language: str) -> None:
    from scripts.recommendation_demo import resume

    reset()
    st.session_state.flow.upload = resume(language)


def resume_page(flow: Workflow, source: str, language: str, t) -> None:
    st.title(t("resume"))
    mb = Settings().effective_upload_mib
    key = f"upload_{st.session_state.uploader_epoch}_{st.session_state.view_epoch}"
    st.file_uploader(
        t("upload"),
        type=["pdf", "docx"],
        key=key,
        on_change=uploaded,
        args=(key, mb),
        help=t("limit", mb=mb),
    )
    st.caption(t("limit", mb=mb))
    if source != "live":
        st.button(t("sample"), on_click=sample, args=(language,))
    if flow.upload_too_large:
        st.error(t("upload_too_large", mb=mb))
    elif not flow.upload:
        st.info(t("no_resume"))
    if flow.upload:
        st.caption(t("selected" if flow.analysis else "uploaded"))
        st.text(flow.upload[1])
    if st.button(
        t("analyze"), type="primary", disabled=not flow.upload or flow.analysis is not None
    ):
        flow.report_epoch += 1
        flow.analysis_failed = False
        try:
            with st.spinner(t("analyzing")):
                flow.analysis = candidate_service().analyze_resume(*flow.upload, language=language)
        except Exception:
            flow.analysis_failed = True
        st.rerun()
    if flow.analysis_failed:
        st.error(t("internal_error"))
    if flow.analysis:
        if flow.analysis.profile:
            st.success(t("ready"))
            summary(
                [
                    (t("detected"), len(flow.analysis.extraction.detected_skills)),
                    (t("suggested_count"), len(flow.analysis.suggested_roles)),
                    (t("warning_count"), len(flow.analysis.warnings)),
                ]
            )
            go(t, "profile", "profile", True)
        else:
            st.error(t(flow.analysis.status))
        for warning in flow.analysis.warnings:
            if warning in TEXT:
                st.warning(t(warning))
        if flow.analysis.warnings:
            with st.expander(t("codes")):
                st.text(" · ".join(flow.analysis.warnings))
    if flow.analysis_failed or flow.upload_too_large or (
        flow.analysis and not flow.analysis.profile
    ):
        report_panel(flow, source, t)
    st.caption(t("privacy"))


def field(flow, t, name, widget, default, **options):
    key = f"edit_{flow.generation}_{st.session_state.view_epoch}_{name}"
    if key not in st.session_state:
        st.session_state[key] = flow.edits.setdefault(name, default)

    def changed():
        flow.edit(name, st.session_state[key])

    return widget(t(name), key=key, on_change=changed, **options)


def profile_page(flow: Workflow, language: str, t) -> None:
    st.title(t("profile"))
    if not flow.analysis or not flow.analysis.profile:
        st.info(t("need_resume"))
        go(t, "start", "resume")
        return
    extraction = flow.analysis.extraction
    all_skills = sorted(s.name for s in candidate_service().planner.taxonomy.skills)
    metrics = [(t("detected"), len(extraction.detected_skills))]
    for key in ("accepted", "excluded", "additional"):
        metrics.append((t(key + "_count"), len(flow.edits.get(key, ()))))
    for state in ("learning", "negated", "ambiguous"):
        names = {m.name for m in extraction.mentions if m.status.value == state}
        if names:
            metrics.append((t(state), len(names)))
    summary(metrics)
    if not extraction.detected_skills:
        st.info(t("skill_empty"))
    st.caption(t("skill_hint"))
    field(flow, t, "accepted", st.multiselect, [], options=extraction.detected_skills)
    field(flow, t, "excluded", st.multiselect, [], options=all_skills)
    field(flow, t, "additional", st.multiselect, [], options=all_skills)
    detected = set(extraction.detected_skills)
    categories = Counter(
        skill.category.value
        for skill in candidate_service().planner.taxonomy.skills
        if skill.name in detected
    )
    if categories:
        st.subheader(t("categories"))
        bars(
            [(t(key), count, str(count)) for key, count in categories.most_common()],
            maximum=len(detected),
        )
    with st.expander(t("mentions")):
        seen = set()
        for m in extraction.mentions:
            signature = (m.name, m.status)
            if signature not in seen:
                seen.add(signature)
                text = flow.analysis.profile.clean_text
                start, end = m.evidence.start, m.evidence.end
                excerpt = text[max(0, start - 28) : end + 28].strip()
                st.text(f"{m.name} · {t(m.status.value)} · {excerpt}")
    st.subheader(t("suggested"))
    suggestions = flow.analysis.suggested_roles
    if suggestions:
        st.text(
            " · ".join(
                (r.title_tr or r.title) if language == "tr" else r.title for r in suggestions
            )
        )
    else:
        st.info(t("no_suggestion"))
    st.caption(t("selected_roles"))
    st.text(" · ".join(flow.edits.get("roles", ())) or t("none_selected"))
    go(t, "preferences", "preferences", True)


def preferences_page(flow: Workflow, source: str, language: str, t) -> None:
    st.title(t("preferences"))
    if not flow.analysis or not flow.analysis.profile:
        st.info(t("need_resume"))
        go(t, "start", "resume")
        return
    roles = {r.title: r.title_for(language) for r in candidate_service().planner.role_catalog.roles}
    a, b = st.columns([2, 1])
    with a:
        st.subheader(t("career"))
        field(
            flow, t, "roles", st.multiselect, [], options=list(roles), format_func=roles.__getitem__
        )
    with b:
        st.subheader(t("experience"))
        field(flow, t, "years", st.number_input, None, min_value=0.0, step=0.5, value=None)
    with st.container(border=True):
        st.subheader(t("geographic"))
        st.caption(t("scope_body" if source == "live" else "demo_scope"))
        a, b = st.columns(2)
        with a:
            field(flow, t, "country", st.text_input, "", max_chars=120)
        with b:
            field(flow, t, "city", st.text_input, "", max_chars=120)
        st.caption(t("filter_hint"))
        st.subheader(t("job_terms"))
        field(flow, t, "remote", st.checkbox, True)
        field(
            flow,
            t,
            "employment",
            st.multiselect,
            [],
            options=[x.value for x in EmploymentType if x != EmploymentType.UNKNOWN],
            format_func=t,
        )
        field(flow, t, "age", st.number_input, None, min_value=1, step=1, value=None)
        field(
            flow, t, "seniority_levels", st.multiselect, [],
            options=(
                "internship", "junior", "mid", "senior", "staff", "principal",
                "lead", "manager", "director", "unknown",
            ),
            format_func=lambda value: t("seniority_" + value),
            help=t("seniority_help"),
        )
    st.subheader(t("settings"))
    default_k = RecommendationConfig.load().default_top_k
    count_column, language_column = st.columns(2)
    with count_column:
        field(flow, t, "top_k", st.number_input, default_k, min_value=1, max_value=50, step=1)
    with language_column:
        explanation = field(
            flow,
            t,
            "explanation_language",
            st.selectbox,
            language,
            options=["en", "tr"],
            format_func=lambda v: "English" if v == "en" else "Türkçe",
        )
    field(
        flow,
        t,
        "ordering_policy",
        st.selectbox,
        "legacy",
        options=("legacy", "evidence_aware", "coverage_adjusted", "evidence_grouped"),
        format_func=lambda value: t("ordering_policy_" + value),
        help=t("ordering_policy_help"),
    )
    st.caption(t("lang_hint"))
    if source == "live":
        st.caption(t("local_note"))
        with st.expander(t("sync_state")):
            source_status(source, t)
        field(flow, t, "refresh", st.checkbox, False)
    if flow.needs_confirmation:
        st.info(t("dirty"))
    if st.button(t("save"), type="primary"):
        try:
            flow.confirm(language=explanation, default_k=default_k, demo=source != "live")
        except ValueError as exc:
            code = str(exc)
            st.error(
                t(code if code in ("role_needed", "skill_conflict") else "invalid_preferences")
            )
        else:
            st.success(t("prepared"))
    if flow.preferences:
        go(t, "matches", "matches")


def methodology(t) -> None:
    st.title(t("about"))
    st.subheader(t("pipeline"))
    stages = "".join(f"<li>{stage}</li>" for stage in t("pipeline_steps").split(" → "))
    st.html(f'<ol class="cm-pipeline">{stages}</ol>')
    for heading, body in [
        ("parse", "method_parse"),
        ("semantic", "method_models"),
        ("score", "method_rank"),
        ("scope", "method_limits"),
    ]:
        with st.container(border=True):
            st.subheader(t(heading))
            st.write(t(body))
            if heading == "semantic":
                st.text(MODEL_NAME)
            if heading == "score":
                config = HybridRankingConfig()
                st.text(
                    f"RRF · TF-IDF {config.lexical:.2f} · E5 {config.semantic:.2f}"
                    f" · k={config.rrf_k}"
                )
                st.caption(f"{t('active_profile')} · legacy")
                weights = config.weights.model_dump()
                bars([(t(k), v, f"{v:.0%}") for k, v in weights.items()])

    st.subheader(t("method_study"))
    st.write(t("study_note"))
    bars(
        [(name, value, f"{value:.6f}") for name, value in (
            ("TF-IDF", 0.738797), ("E5", 0.818807), ("RRF", 0.825296),
            ("legacy", 0.799853), ("experimental-1.1.0", 0.751052),
            ("experimental-1.2.0", 0.769575),
        )]
    )
    st.caption(t("study_limits"))


def main() -> None:
    try:
        settings = Settings()
    except ValidationError:
        st.error("Invalid application configuration. / Uygulama yapılandırması geçersiz.")
        return
    st.set_page_config(page_title=settings.app_name, page_icon="🎯", layout="wide")
    if "flow" not in st.session_state:
        st.session_state.flow = Workflow()
        st.session_state.uploader_epoch = 0
        st.session_state.view_epoch = 0
        st.session_state.mode = "live"
        st.session_state.page = "overview"
    st.html(STYLE)
    with st.sidebar:
        st.html('<div class="cm-brand"><span class="cm-symbol">C</span>CareerMatch AI</div>')
        language = st.selectbox(
            "Language / Dil",
            ["en", "tr"],
            key="language",
            on_change=change_language,
            format_func=lambda v: "English" if v == "en" else "Türkçe",
        )
        t = translator(language)
        nav_key = f"nav_{st.session_state.view_epoch}"
        source_key = f"source_{st.session_state.view_epoch}"
        st.session_state.setdefault(nav_key, st.session_state.page)
        st.session_state.setdefault(source_key, st.session_state.mode)
        page = st.radio(
            t("nav"), PAGES, format_func=t, key=nav_key, on_change=select_page, args=(nav_key,)
        )
        source = st.selectbox(
            t("source"), ["live", "demo", "test"], key=source_key, format_func=t,
            on_change=switch, kwargs={"key": source_key},
        )
        flow = st.session_state.flow
        stage = st.empty()
        st.button(t("clear"), on_click=reset)
    if source != "live":
        st.info(t("demo_notice" if source == "demo" else "test_notice"))
    with st.container(key=f"screen_{page}_{language}"):
        render_page(page, flow, source, language, t)
    stage.caption(t(flow.stage))


def render_page(page, flow, source, language, t) -> None:
    if page == "overview":
        overview(t)
    elif page == "resume":
        resume_page(flow, source, language, t)
    elif page == "profile":
        profile_page(flow, language, t)
    elif page == "preferences":
        preferences_page(flow, source, language, t)
    elif page == "matches":
        matches_page(flow, source, t)
    elif page == "gaps":
        gap_page(flow, source, t)
        if flow.expired:
            go(t, "matches", "matches", True)
    elif page == "status":
        status_page(flow, source, t)
    else:
        methodology(t)
