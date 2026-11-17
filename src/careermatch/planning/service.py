from careermatch.planning.exceptions import PlanningError, PlanningErrorCode
from careermatch.planning.models import (
    CandidateSearchProfile,
    JobSearchPlan,
    PlanningLimits,
    PlanningWarning,
    PlanStatus,
    SearchPreferences,
)
from careermatch.planning.profile import prepare_search_profile
from careermatch.planning.query_builder import build_search_plan
from careermatch.planning.role_catalog import RoleCatalog, load_role_catalog
from careermatch.schemas import CandidateProfile, SearchFilters
from careermatch.skills import SkillExtractor, SkillTaxonomy, enrich_candidate_skills, load_taxonomy


class QueryPlanner:
    def __init__(
        self,
        *,
        taxonomy: SkillTaxonomy | None = None,
        role_catalog: RoleCatalog | None = None,
        limits: PlanningLimits | None = None,
    ) -> None:
        self.taxonomy = taxonomy if taxonomy is not None else load_taxonomy()
        self.role_catalog = (
            role_catalog if role_catalog is not None else load_role_catalog(taxonomy=self.taxonomy)
        )
        self.role_catalog.validate_taxonomy(self.taxonomy)
        self.limits = limits if limits is not None else PlanningLimits()

    def prepare(
        self,
        candidate: CandidateProfile,
        preferences: SearchPreferences | None = None,
        *,
        filters: SearchFilters | None = None,
    ) -> CandidateSearchProfile:
        return prepare_search_profile(
            candidate,
            preferences,
            filters=filters,
            role_catalog=self.role_catalog,
            taxonomy=self.taxonomy,
            limits=self.limits,
        )

    def build(self, profile: CandidateSearchProfile) -> JobSearchPlan:
        return build_search_plan(
            profile,
            role_catalog=self.role_catalog,
            taxonomy=self.taxonomy,
            limits=self.limits,
        )

    def plan(
        self,
        candidate: CandidateProfile,
        preferences: SearchPreferences | None = None,
        *,
        filters: SearchFilters | None = None,
        refresh_skills: bool = False,
    ) -> JobSearchPlan:
        if type(refresh_skills) is not bool:
            raise PlanningError(PlanningErrorCode.INVALID_PREFERENCES)
        if refresh_skills:
            candidate = enrich_candidate_skills(candidate, extractor=SkillExtractor(self.taxonomy))
        try:
            return self.build(self.prepare(candidate, preferences, filters=filters))
        except PlanningError as error:
            if error.code != PlanningErrorCode.INVALID_PREFERENCES:
                raise
            return JobSearchPlan(
                status=PlanStatus.INVALID_PREFERENCES,
                warnings=(PlanningWarning.UNSAFE_PREFERENCES,),
                taxonomy_version=self.taxonomy.version,
                role_catalog_version=self.role_catalog.version,
            )


def plan_candidate_search(
    candidate: CandidateProfile,
    preferences: SearchPreferences | None = None,
    *,
    filters: SearchFilters | None = None,
    refresh_skills: bool = False,
    planner: QueryPlanner | None = None,
) -> JobSearchPlan:
    service = planner if planner is not None else QueryPlanner()
    return service.plan(candidate, preferences, filters=filters, refresh_skills=refresh_skills)
