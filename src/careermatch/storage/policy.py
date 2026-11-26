from dataclasses import dataclass


@dataclass(frozen=True)
class Permissions:
    retrieve: bool = False
    process: bool = False
    persist: bool = False
    embeddings: bool = False
    display: bool = False


def permissions(provider: str) -> Permissions:
    if provider == "jobicy":
        return Permissions(True, True, True, True, True)
    return Permissions()
