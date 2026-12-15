from dataclasses import dataclass, field
from datetime import datetime

from careermatch.planning import SearchPreferences
from careermatch.schemas import SearchFilters
from careermatch.services import RecommendationOptions, RecommendationResult, ResumeAnalysis


@dataclass(repr=False)
class Workflow:
    generation: int = 0
    upload: tuple[bytes, str] | None = None
    upload_too_large: bool = False
    analysis: ResumeAnalysis | None = None
    edits: dict = field(default_factory=dict)
    preferences: SearchPreferences | None = None
    options: RecommendationOptions | None = None
    result: RecommendationResult | None = None
    generated: datetime | None = None
    expired: bool = False
    busy: bool = False
    needs_confirmation: bool = False
    analysis_failed: bool = False
    request_failed: bool = False
    report_epoch: int = 0

    def invalidate(self) -> None:
        self.report_epoch += 1
        self.result = self.generated = None
        self.expired = self.request_failed = False

    def replace(self, upload: tuple[bytes, str] | None = None) -> "Workflow":
        self.report_epoch += 1
        return Workflow(generation=self.generation + 1, upload=upload)

    def edit(self, key: str, value: object) -> None:
        if self.edits.get(key) != value:
            self.needs_confirmation |= self.preferences is not None
            self.edits[key] = value
            self.preferences = self.options = None
            self.invalidate()

    def confirm(self, *, language: str, default_k: int, demo: bool) -> None:
        v = self.edits
        if not v.get("roles"):
            raise ValueError("role_needed")
        if set(v.get("excluded", ())) & (set(v.get("accepted", ())) | set(v.get("additional", ()))):
            raise ValueError("skill_conflict")
        prefs = SearchPreferences(
            selected_roles=v["roles"],
            accepted_detected_skills=v.get("accepted", ()),
            excluded_skills=v.get("excluded", ()),
            additional_confirmed_skills=v.get("additional", ()),
            query_language=v.get("explanation_language", language),
            filters=SearchFilters(
                country=v.get("country") or None,
                city=v.get("city") or None,
                remote_only=v.get("remote", True),
                employment_types=v.get("employment") or None,
                max_age_days=v.get("age"),
                seniority_levels=v.get("seniority_levels", ()),
                providers=("jobicy",),
                max_results=v.get("top_k", default_k),
            ),
        )
        options = RecommendationOptions(
            top_k=prefs.filters.max_results,
            years_experience=v.get("years"),
            mode="live_if_due" if demo or v.get("refresh") else "local",
            language=prefs.query_language,
            ordering_policy=v.get("ordering_policy", "legacy"),
        )
        if (prefs, options) != (self.preferences, self.options):
            self.invalidate()
        self.preferences, self.options = prefs, options
        self.needs_confirmation = False

    @property
    def stage(self) -> str:
        if self.busy:
            return "working"
        if self.expired:
            return "expired"
        if self.result:
            return "matches" if self.result.recommendations else "empty"
        if self.preferences:
            return "prepared"
        if self.analysis:
            return "review" if self.analysis.profile else "replace_resume"
        if self.upload_too_large or self.analysis_failed:
            return "replace_resume"
        return "uploaded" if self.upload else "no_resume"
