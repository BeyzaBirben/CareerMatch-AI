from enum import StrEnum


class MatchingErrorCode(StrEnum):
    INVALID_INPUT = "INVALID_MATCHING_INPUT"
    INVALID_CORPUS = "INVALID_TRAINING_CORPUS"
    INVALID_CONFIG = "INVALID_TFIDF_CONFIG"
    RESOURCE_LIMIT = "MATCHING_RESOURCE_LIMIT"
    EMPTY_VOCABULARY = "EMPTY_TRAINING_VOCABULARY"
    NOT_FITTED = "TFIDF_NOT_FITTED"
    ALREADY_FITTED = "TFIDF_ALREADY_FITTED"
    INVALID_STATE = "INVALID_TFIDF_STATE"
    DUPLICATE_JOBS = "DUPLICATE_JOB_IDENTITIES"
    INVALID_ARTIFACT = "INVALID_TFIDF_ARTIFACT"
    ARTIFACT_EXISTS = "TFIDF_ARTIFACT_EXISTS"
    ARTIFACT_UNAVAILABLE = "TFIDF_ARTIFACT_UNAVAILABLE"
    INCOMPATIBLE_VERSION = "INCOMPATIBLE_TFIDF_ARTIFACT"
    INVALID_EVALUATION = "INVALID_RETRIEVAL_EVALUATION"


class MatchingError(ValueError):
    def __init__(self, code: MatchingErrorCode) -> None:
        self.code = MatchingErrorCode(code)
        super().__init__(self.code.value.replace("_", " ").capitalize() + ".")

    def to_public_dict(self) -> dict[str, str]:
        return {"code": self.code.value, "message": str(self)}
