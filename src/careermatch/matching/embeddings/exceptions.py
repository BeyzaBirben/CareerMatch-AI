from enum import StrEnum


class EmbeddingErrorCode(StrEnum):
    INVALID_CONFIG = "INVALID_EMBEDDING_CONFIG"
    INVALID_INPUT = "INVALID_EMBEDDING_INPUT"
    RESOURCE_LIMIT = "EMBEDDING_RESOURCE_LIMIT"
    INSUFFICIENT_TEXT = "INSUFFICIENT_TEXT"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    INVALID_MODEL = "INVALID_LOCAL_MODEL"
    ACQUISITION_FAILED = "MODEL_ACQUISITION_FAILED"
    DEVICE_UNAVAILABLE = "EMBEDDING_DEVICE_UNAVAILABLE"
    INVALID_VECTOR = "INVALID_EMBEDDING_VECTOR"
    INCOMPATIBLE_INDEX = "INCOMPATIBLE_SEMANTIC_INDEX"
    DUPLICATE_JOBS = "DUPLICATE_JOB_IDENTITIES"
    INVALID_REPORT = "INCOMPATIBLE_MATCHING_REPORT"
    OUTPUT_EXISTS = "EMBEDDING_OUTPUT_EXISTS"


class EmbeddingError(ValueError):
    def __init__(self, code: EmbeddingErrorCode) -> None:
        self.code = EmbeddingErrorCode(code)
        super().__init__(self.code.value.replace("_", " ").capitalize() + ".")

    def to_public_dict(self) -> dict[str, str]:
        return {"code": self.code.value, "message": str(self)}
