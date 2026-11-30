import json
import sys
from dataclasses import asdict
from pathlib import Path


def check_resources(baseline, encoder, binding, revision):
    if not (
        encoder.real_model
        and encoder.config.device == "cpu"
        and encoder.config.model_revision == revision
        and encoder.model_id == binding["semantic"]
        and baseline.metadata.model_id == binding["tfidf"]
        and baseline.metadata.corpus.fingerprint == binding["training_corpus"]
    ):
        raise ValueError("Unapproved scoring resources")


def extract(ranker, rows, mode):
    from careermatch.evaluation.reference import job, legacy_title
    from careermatch.matching.hybrid.enhanced import Experience, title_info

    groups = {}
    for r in rows["requirements"]:
        groups[r["id"]] = [
            dict(category=u.category, skills=sorted(u.skills))
            for u in ranker.interpreter.interpret(job(r["text"])).units
        ]
    roles, years = {}, {}
    for r in rows["roles"]:
        roles[r["id"]] = (
            legacy_title(ranker.catalog, r["text"])
            if mode == "legacy"
            else title_info(ranker.catalog, r["text"])[0]
        )
    for r in rows["experience"]:
        if mode == "legacy":
            parsed = ranker.interpreter.interpret(job(r["text"]))
            value = Experience(
                parsed.experience_scope if parsed.minimum_years is not None else "unknown",
                parsed.minimum_years,
            )
        elif mode == "experimental-1.1.0":
            from careermatch.matching.hybrid.enhanced import experience

            value = experience(r["text"], ranker.extractor)
        else:
            value = ranker.interpreter.experience(r["text"], ranker.extractor)
        years[r["id"]] = asdict(value)
    return dict(requirements=groups, roles=roles, experience=years)


def predict(source, binding, root):
    from careermatch.evaluation.experiment import configured, ordering
    from careermatch.evaluation.reference import job, profile
    from careermatch.matching.embeddings import SemanticEncoder
    from careermatch.matching.embeddings.config import MODEL_REVISION
    from careermatch.matching.hybrid import HybridRanker
    from careermatch.matching.hybrid.enhanced import VERSION, EnhancedRanker
    from careermatch.matching.persistence import DEFAULT_ARTIFACT_ROOT, load_baseline
    from careermatch.planning import SearchPreferences

    baseline = load_baseline(DEFAULT_ARTIFACT_ROOT / (binding["tfidf"] + ".json"))
    encoder = SemanticEncoder()
    check_resources(baseline, encoder, binding, MODEL_REVISION)
    mode = binding["profile"]
    if mode == VERSION:
        rankers = {
            "legacy": HybridRanker(baseline, encoder),
            mode: EnhancedRanker(baseline, encoder, configured(binding["weights"])),
        }
    else:
        from careermatch.matching.hybrid.revised import VERSION as REVISED
        from careermatch.matching.hybrid.revised import RevisedRanker

        if mode != REVISED:
            raise ValueError("Unrecognized profile")
        rankers = {mode: RevisedRanker(baseline, encoder, configured(binding["weights"]))}
    jobs = [job(j["text"], j["title"], j["id"]) for j in source["jobs"]]
    rankings, annotations = {}, {}
    for name, ranker in rankers.items():
        index = ranker.build_index(jobs)
        annotations[name] = extract(ranker, source["annotations"], name)
        for case in source["candidates"]:
            rows = ranker.rank(
                profile(case),
                index,
                top_k=len(jobs),
                preferences=SearchPreferences(selected_roles=[case["role"]]),
            )
            if len(rows) != len(jobs) or len({r.job.external_id for r in rows}) != len(jobs):
                raise ValueError("Incomplete frozen ranking")
            methods = {name: {}}
            if name == "legacy":
                methods.update({k: {} for k in ("TF-IDF", "E5", "RRF")})
            for r in rows:
                uid = r.job.external_id
                methods[name][uid] = dict(
                    id=uid,
                    score=r.final_score,
                    components=r.components.model_dump(),
                    weight=r.quality.available_weight,
                    basis=r.evidence_assessment.ranking_basis,
                    evaluated=list(r.evidence_assessment.evaluated_requirements),
                )
                if name == "legacy":
                    for k, s in (
                        ("TF-IDF", r.retrieval.lexical),
                        ("E5", r.retrieval.semantic),
                        ("RRF", r.retrieval.score),
                    ):
                        methods[k][uid] = dict(id=uid, score=s)
            for k, values in methods.items():
                order = ordering({uid: r["score"] for uid, r in values.items()})
                rankings.setdefault(k, {})[case["id"]] = [values[uid] for uid in order]
    for name, module in sys.modules.items():
        if name.startswith("careermatch") and getattr(module, "__file__", None):
            if not Path(module.__file__).resolve().is_relative_to(root / "src"):
                raise ValueError("Frozen module isolation failed")
    return dict(profile=mode, rankings=rankings, extraction=annotations)


def main():
    def offline(event, args):
        if event in {
            "socket.connect",
            "socket.getaddrinfo",
            "socket.gethostbyname",
            "socket.gethostbyaddr",
            "socket.sendto",
            "socket.sendmsg",
        }:
            raise RuntimeError("Offline scoring process")

    sys.addaudithook(offline)
    root = Path(sys.argv[1]).resolve()
    sys.path[:0] = [str(root / "src"), str(root)]
    from careermatch.matching.embeddings.validation import offline_inference

    with offline_inference():
        request = json.load(sys.stdin.buffer)
        result = predict(request["source"], request["binding"], root)
        sys.stdout.buffer.write(json.dumps(result, allow_nan=False).encode())


if __name__ == "__main__":
    main()
