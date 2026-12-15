import math
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import UnitScore

OrderingPolicy = Literal["legacy", "coverage_adjusted", "evidence_aware", "evidence_grouped"]


class Weights(ContractModel):
    retrieval: UnitScore = 0.50
    skills: UnitScore = 0.35
    experience: UnitScore = 0.10
    role: UnitScore = 0.05

    @model_validator(mode="after")
    def unit_total(self) -> Self:
        if not math.isclose(math.fsum(self.model_dump().values()), 1, rel_tol=0, abs_tol=1e-12):
            raise ValueError("Component weights must sum to one.")
        return self


class HybridRankingConfig(ContractModel):
    version: Literal["hybrid_rrf_v1"] = "hybrid_rrf_v1"
    weights: Weights = Field(default_factory=Weights)
    lexical: UnitScore = 0.40
    semantic: UnitScore = 0.60
    rrf_k: Annotated[int, Field(strict=True, ge=1, le=1000)] = 10
    required: UnitScore = 0.80
    preferred: UnitScore = 0.20
    confirmed: UnitScore = 1.0
    accepted: UnitScore = 1.0
    positive: UnitScore = 0.75
    related: UnitScore = 0.50
    max_jobs: Annotated[int, Field(strict=True, ge=1, le=5000)] = 1000
    max_returned: Annotated[int, Field(strict=True, ge=1, le=5000)] = 100
    language: Literal["en", "tr"] = "en"
    missing_policy: Literal["available", "neutral_half", "observed_weight"] = "available"
    ordering_policy: OrderingPolicy = "legacy"

    @model_validator(mode="after")
    def check_groups(self) -> Self:
        for total in (self.lexical + self.semantic, self.required + self.preferred):
            if not math.isclose(total, 1, rel_tol=0, abs_tol=1e-12):
                raise ValueError("Group weights must sum to one.")
        if self.max_returned > self.max_jobs:
            raise ValueError("Return limit exceeds pool limit.")
        return self
