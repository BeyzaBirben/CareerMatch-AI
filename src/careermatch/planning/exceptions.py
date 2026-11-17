from enum import StrEnum


class PlanningErrorCode(StrEnum):
    INVALID_CATALOG = "INVALID_ROLE_CATALOG"
    CATALOG_UNAVAILABLE = "ROLE_CATALOG_UNAVAILABLE"
    INVALID_PREFERENCES = "INVALID_SEARCH_PREFERENCES"
    INVALID_CANDIDATE = "INVALID_CANDIDATE_PROFILE"
    INVALID_LIMITS = "INVALID_PLANNING_LIMITS"
    UNSAFE_PLAN = "UNSAFE_SEARCH_PLAN"
    VERSION_MISMATCH = "PLANNING_VERSION_MISMATCH"
    PLAN_NOT_READY = "SEARCH_PLAN_NOT_READY"


MESSAGES = {
    PlanningErrorCode.INVALID_CATALOG: "The role catalog is invalid or contradictory.",
    PlanningErrorCode.CATALOG_UNAVAILABLE: "The role catalog could not be loaded.",
    PlanningErrorCode.INVALID_PREFERENCES: "Search preferences are unsupported or conflicting.",
    PlanningErrorCode.INVALID_CANDIDATE: "A validated candidate profile is required.",
    PlanningErrorCode.INVALID_LIMITS: "Planning limits are outside their supported bounds.",
    PlanningErrorCode.UNSAFE_PLAN: "The search plan does not match approved catalog components.",
    PlanningErrorCode.VERSION_MISMATCH: "Planning catalog versions do not match.",
    PlanningErrorCode.PLAN_NOT_READY: "Explicit role selection is required before discovery.",
}


class PlanningError(ValueError):
    def __init__(self, code: PlanningErrorCode) -> None:
        self.code = PlanningErrorCode(code)
        super().__init__(MESSAGES[self.code])

    def to_public_dict(self) -> dict[str, str]:
        return {"code": self.code.value, "message": MESSAGES[self.code]}
