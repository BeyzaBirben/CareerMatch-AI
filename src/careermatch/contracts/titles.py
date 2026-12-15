from typing import Literal

from careermatch.contracts.base import ContractModel
from careermatch.contracts.validation import MachineCode

SeniorityLevel = Literal[
    "internship", "junior", "mid", "senior", "staff", "principal", "lead", "manager", "director"
]
SeniorityChoice = SeniorityLevel | Literal["unknown"]
SeniorityCompatibility = Literal["unrestricted", "matched", "unknown_included"]


class RoleEvidence(ContractModel):
    original_title: str
    role_id: str | None = None
    display_name: str | None = None
    display_name_tr: str | None = None
    status: Literal["exact", "normalized", "ambiguous", "unknown"]
    method: Literal["catalog", "title_rules", "experimental_title_rules"]
    reason_codes: tuple[MachineCode, ...]
    source: Literal["title"] = "title"


class SeniorityEvidence(ContractModel):
    provider_label: str | None = None
    title_levels: tuple[SeniorityLevel, ...] = ()
    title_level: SeniorityLevel | None = None
    provider_level: SeniorityLevel | None = None
    employment_level: Literal["internship"] | None = None
    level: SeniorityLevel | None = None
    status: Literal["known", "unknown", "conflicting"]
    source: Literal["title", "provider", "employment_type", "multiple"] | None = None
