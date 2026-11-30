import hashlib
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from careermatch.evaluation.reference import FIXTURES, load
from careermatch.matching.metrics import retrieval_metrics


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(min_length=1, max_length=100)
    family: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=100000)


class Job(Record):
    language: Literal["en", "tr"]
    title: str = Field(min_length=1)


class Candidate(Record):
    language: Literal["en", "tr"]
    role: str = Field(min_length=1)
    years: float | None = Field(ge=0, allow_inf_nan=False)
    grades: dict[str, int]


class Dataset(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: str = Field(min_length=1)
    split: Literal["development", "holdout"]
    provenance: str = Field(min_length=1)
    candidates: list[Candidate] = Field(min_length=1, max_length=200)
    jobs: list[Job] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def complete(self):
        if not self.provenance.strip() or not self.version.strip():
            raise ValueError("Blank provenance or data version")
        ids = {job.id for job in self.jobs}
        for records in (self.jobs, self.candidates):
            if len(records) != len({r.id for r in records}):
                raise ValueError("Duplicate record identifier")
            seen = {}
            for record in records:
                key = normalized(record.text)
                if not record.id.strip() or not record.family.strip() or not key or key in seen:
                    raise ValueError("Empty or duplicate normalized text")
                seen[key] = record.family
        if any(
            set(c.grades) != ids or any(v not in range(4) for v in c.grades.values())
            for c in self.candidates
        ):
            raise ValueError("Every job must have an explicit grade from 0 through 3")
        return self


def normalized(text):
    text = re.sub(r"(?im)^\s*(?:name|ad soyad|email|e-posta|phone|telefon|link)\s*:.*$", "", text)
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def distinct(left, right):
    if {r.id for r in left} & {r.id for r in right} or {r.family for r in left} & {
        r.family for r in right
    }:
        raise ValueError("Overlapping IDs or families")
    for a in left:
        first = normalized(a.text)
        for b in right:
            second = normalized(b.text)
            if (
                first == second
                or SequenceMatcher(None, first, second, autojunk=False).ratio() >= 0.85
            ):
                raise ValueError("Cross-split duplicate or near duplicate")


def dataset(path, split):
    return validate_dataset(load(path), split)


def validate_dataset(raw, split):
    obj = Dataset.model_validate(raw)
    if obj.split != split:
        raise ValueError("Unexpected split")
    if split == "holdout":
        development = Dataset.model_validate(load(FIXTURES / "development.json"))
        if development.split != "development":
            raise ValueError("Invalid reference split")
        distinct(development.jobs, obj.jobs)
        distinct(development.candidates, obj.candidates)
    return obj.model_dump()


def metrics(order, grades):
    if not grades or len(order) != len(grades) or set(order) != set(grades):
        raise ValueError("Prediction pool and graded pool differ")
    binary = {k: int(v >= 2) for k, v in grades.items()}
    result = {}
    for k in (1, 3, 5, 10):
        hits = retrieval_metrics(order, binary, k=k)
        result[f"p{k}"] = hits.precision_at_k
        if k != 1:
            result[f"r{k}"] = hits.recall_at_k
            result[f"ndcg{k}"] = retrieval_metrics(order, grades, k=k).ndcg_at_k
        result["mrr"] = hits.mrr
    return result


def check_holdout_sources(data, labels):
    from types import SimpleNamespace

    def records(bundle, keys):
        return [
            SimpleNamespace(id=r["id"], family=r["family"], text=r["text"])
            for key in keys
            for r in bundle[key]
        ]

    ranking_keys = ("jobs", "candidates")
    extraction_keys = ("requirements", "roles", "experience")
    inspected = records(load(FIXTURES / "development.json"), ranking_keys)
    inspected += records(load(FIXTURES / "annotations.json"), extraction_keys)
    diagnostics = load(FIXTURES / "diagnostics-1.2.json")
    inspected += records(diagnostics, ("requirements", "experience"))
    held = records(data, ranking_keys) + records(labels, extraction_keys)
    historical = FIXTURES.parent
    texts = list(load(historical / "tfidf/training.json")["documents"])
    for c in load(historical / "tfidf/evaluation.json")["cases"]:
        texts.append(c["candidate_text"])
        texts.extend(j["description"] for j in c["jobs"])
    prior = load(historical / "hybrid/development.json")
    texts.extend(c["text"] for c in prior["cases"])
    texts.extend(j[lang]["description"] for j in prior["jobs"] for lang in ("en", "tr"))
    inspected.extend(
        SimpleNamespace(id=f"historical-{i}", family=f"historical-{i}", text=t)
        for i, t in enumerate(texts)
        if t.strip()
    )
    distinct(inspected, held)
