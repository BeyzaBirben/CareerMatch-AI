import json
from datetime import UTC, datetime
from pathlib import Path

from careermatch.matching.embeddings import SemanticEncoder
from careermatch.matching.embeddings.validation import offline_inference
from careermatch.matching.evaluation import load_evaluation_fixtures
from careermatch.matching.hybrid import HybridRanker
from careermatch.matching.hybrid.requirements import ResearchRequirementInterpreter
from careermatch.matching.tfidf_baseline import TfidfBaseline
from careermatch.planning import PlanningError, SearchPreferences, load_role_catalog
from careermatch.schemas import CandidateProfile, CanonicalJob
from careermatch.skills import SkillExtractor

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests/fixtures/quality"
OUTPUT = ROOT / "artifacts/model-evaluation"


def parse_json(raw):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return result

    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique)


def load(path):
    return parse_json(path.read_bytes())


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", "utf-8")


def job(text, title="Evaluation", identifier="example"):
    return CanonicalJob(
        source="demo",
        source_state="demo",
        fetched_at=datetime(2026, 11, 26, tzinfo=UTC),
        external_id=identifier,
        title=title,
        description=text,
        work_mode="remote",
        description_quality="full" if text else "missing",
    )


def profile(case, variant=False):
    header = (
        "Email: pine@example.invalid\nName: Olive Grove\nPhone: +1 202 555 0142"
        if variant
        else "Name: Rowan Lake\nPhone: +1 202 555 0117\nEmail: fern@example.invalid"
    )
    return CandidateProfile(
        source_file_type="docx",
        clean_text=header + "\n" + case["text"],
        years_experience=case["years"],
    )


def legacy_title(catalog, title):
    try:
        return catalog.resolve(title).id
    except PlanningError:
        return None


def prepare_baseline():
    from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline, save_baseline
    from careermatch.services.resources import BASELINE_ID

    target = DEFAULT_ARTIFACT_ROOT / (BASELINE_ID + ".json")
    model = (
        load_baseline(target)
        if target.exists()
        else TfidfBaseline().fit(load_evaluation_fixtures()[0])
    )
    if model.metadata.model_id != BASELINE_ID:
        raise ValueError("Unexpected reference TF-IDF fingerprint")
    if not target.exists():
        save_baseline(model)
    return target


def reference():
    annotations = load(FIXTURES / "annotations.json")
    data = load(FIXTURES / "development.json")
    extractor = SkillExtractor()
    interpreter = ResearchRequirementInterpreter(extractor)
    catalog = load_role_catalog(taxonomy=extractor.taxonomy)
    observed = {}
    for key in ("requirements", "experience"):
        observed[key] = {
            entry["id"]: interpreter.interpret(job(entry["text"])).model_dump()
            for entry in annotations[key]
        }
    observed["roles"] = {
        entry["id"]: legacy_title(catalog, entry["text"]) for entry in annotations["roles"]
    }
    with offline_inference():
        baseline = TfidfBaseline().fit(load_evaluation_fixtures()[0])
        ranker = HybridRanker(baseline, SemanticEncoder())
        ranker.interpreter = interpreter
        index = ranker.build_index([job(j["text"], j["title"], j["id"]) for j in data["jobs"]])
        observed["ranking"] = {}
        for case in data["candidates"]:
            rows = ranker.rank(
                profile(case),
                index,
                top_k=len(index.jobs),
                preferences=SearchPreferences(selected_roles=[case["role"]]),
            )
            observed["ranking"][case["id"]] = [r.job.external_id for r in rows]
        observed["model"] = baseline.metadata.model_dump(mode="json")
    save(OUTPUT / "legacy_errors.json", observed)


if __name__ == "__main__":
    reference()
