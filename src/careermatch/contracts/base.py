from collections.abc import Mapping
from typing import Any, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    ModelWrapValidatorHandler,
    ValidationError,
    model_validator,
)
from pydantic_core import InitErrorDetails, PydanticCustomError

SAFE_FIELDS = frozenset(
    {
        "profile_id",
        "source_file_type",
        "clean_text",
        "detected_skills",
        "confirmed_skills",
        "target_roles",
        "years_experience",
        "education_summary",
        "language",
        "extraction_warnings",
        "evidence_spans",
        "field",
        "start",
        "end",
        "source",
        "external_id",
        "title",
        "company",
        "description",
        "url",
        "location_text",
        "country",
        "city",
        "work_mode",
        "employment_type",
        "posted_at",
        "updated_at",
        "fetched_at",
        "source_state",
        "description_quality",
        "required_skills",
        "preferred_skills",
        "years_required",
        "job",
        "rank",
        "final_score",
        "semantic_score",
        "skill_score",
        "experience_score",
        "role_score",
        "matched_skills",
        "missing_skills",
        "unknown_skills",
        "reason_codes",
        "explanation",
        "score_interpretation",
        "keywords",
        "remote_only",
        "work_modes",
        "employment_types",
        "providers",
        "max_results",
        "max_age_days",
        "provider",
        "status",
        "result_count",
        "from_cache",
        "error_code",
        "message",
    }
)


def safe_validation_error(name: str, error: ValidationError) -> ValidationError:
    details: list[InitErrorDetails] = []
    for entry in error.errors(include_input=False, include_context=False, include_url=False):
        location = tuple(
            part if isinstance(part, int) or part in SAFE_FIELDS else "field"
            for part in entry["loc"]
        )
        details.append(
            {
                "type": PydanticCustomError(
                    entry["type"], "Invalid value for this contract field."
                ),
                "loc": location,
                "input": "[redacted]",
            }
        )
    return ValidationError.from_exception_data(name, details, hide_input=True)


class ContractModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        validate_default=True,
        revalidate_instances="always",
        hide_input_in_errors=True,
        allow_inf_nan=False,
    )

    def __init__(self, **data: Any) -> None:
        try:
            super().__init__(**data)
        except ValidationError as error:
            raise safe_validation_error(type(self).__name__, error) from None

    @model_validator(mode="wrap")
    @classmethod
    def protect_validation_inputs(
        cls, value: Any, handler: ModelWrapValidatorHandler[Self]
    ) -> Self:
        try:
            return handler(value)
        except ValidationError as error:
            raise safe_validation_error(cls.__name__, error) from None

    def __setattr__(self, name: str, value: Any) -> None:
        try:
            super().__setattr__(name, value)
        except ValidationError as error:
            raise safe_validation_error(type(self).__name__, error) from None

    @classmethod
    def model_validate(cls, obj: Any, **kwargs: Any) -> Self:
        try:
            return super().model_validate(obj, **kwargs)
        except ValidationError as error:
            raise safe_validation_error(cls.__name__, error) from None

    @classmethod
    def model_validate_json(cls, json_data: str | bytes | bytearray, **kwargs: Any) -> Self:
        try:
            return super().model_validate_json(json_data, **kwargs)
        except ValidationError as error:
            raise safe_validation_error(cls.__name__, error) from None

    @model_validator(mode="before")
    @classmethod
    def reject_extra_fields(cls, value: Any) -> Any:
        if isinstance(value, Mapping) and any(key not in cls.model_fields for key in value):
            raise PydanticCustomError("contract_extra", "Unexpected fields are not accepted.")
        return value
