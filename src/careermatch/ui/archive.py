import csv
import hashlib
import json
import re
from io import BytesIO, StringIO
from zipfile import ZIP_DEFLATED, ZipFile

MAX_BYTES = 8 * 1024 * 1024
PAYLOADS = (
    "candidate_analysis.json",
    "preferences.json",
    "recommendations.json",
    "skill_gaps.json",
    "diagnostics.json",
    "system_status.json",
    "job_descriptions.json",
)
COLUMNS = (
    "rank",
    "identity",
    "title",
    "employer",
    "provider",
    "url",
    "relative_score",
    "quality.available_weight",
    "retrieval.lexical",
    "retrieval.semantic",
    "retrieval.score",
    "components.skills",
    "components.experience",
    "components.role",
    "skills.category_coverage",
    "evidence.ranking_basis",
    "evidence.requirement_evidence",
    "evidence.description_quality",
    "recognized_role",
    "role_code",
    "seniority_compatibility",
    "requirements.minimum_years",
    "requirements.experience_scope",
    "requirements.warnings",
    "retrieval.warnings",
    "reason_codes",
    "ordering_policy",
    "ordering_score",
    "legacy_rank",
    "qualification_evidence.tier",
)


def identifier(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value)[:48].strip("_-") or "test"


def cell(value):
    if isinstance(value, list):
        value = " | ".join(value)
    if isinstance(value, str) and (
        value.startswith(("\t", "\n", "\r"))
        or value.lstrip()
        .lstrip("\ufeff")
        .lstrip()
        .startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
    ):
        return "'" + value
    return value


def comparison(rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(COLUMNS)
    for row in rows:
        values = []
        for column in COLUMNS:
            value = row
            for part in column.split("."):
                value = value.get(part) if isinstance(value, dict) else None
            values.append(cell(value))
        writer.writerow(values)
    return stream.getvalue()


def summary(report_id, details):
    candidate = details["candidate_analysis.json"]
    p = details["preferences.json"]
    gap = details["skill_gaps.json"]
    d = details["diagnostics.json"]
    system = details["system_status.json"]
    models = d["model_ids"]
    pool = d["pool"] or {}
    roles = ", ".join(role["title"] for role in candidate["suggested_roles"])
    counts = ", ".join(
        f"{key} {len({m['skill_id'] for m in group})}"
        for key, group in candidate["mentions"].items()
    )
    cache = d["cache"]
    icache = d.get("interpretation_cache") or {}
    sys_icache = system.get("interpretation_cache") or {}
    warnings = candidate["warning_codes"] + d["warning_codes"]
    if d["ranking"] == "failed":
        warnings.append(d["status"])
    sync = d["sync"] or {}
    jobs = details["recommendations.json"]
    if any(job["evidence"]["ranking_basis"] == "retrieval_only" for job in jobs):
        warnings.append("RETRIEVAL_ONLY")
    top = [
        f"- {j['rank']}. {j['identity']} · {j['relative_score']} · {j['evidence']['ranking_basis']}"
        for j in jobs
    ]
    lines = [
        f"# CareerMatch AI · {report_id}",
        "## Candidate",
        f"Analysis · {candidate['status']} ({candidate['format']})",
        f"Parsing · {candidate['parsing']} · Skill extraction · {candidate['skill_extraction']}",
        f"Distinct skills · {counts if candidate['taxonomy_version'] else 'unavailable'}",
        f"Suggested roles · {roles or 'none'}",
        f"Selected roles · {', '.join(p['selected_roles'] or []) or 'unconfirmed'}",
        "## Preferences",
        f"Source · {p['source']} / {p['request_mode']} · Language · {p['language']}",
        f"Experience (years) · {p['years_experience']} · Remote only · {p['remote_only']}",
        f"Employment · {', '.join(p['employment_types'] or []) or 'unspecified'}"
        f" · Maximum age (days) · {p['max_age_days']}"
        f" · Requested · {p['top_k']}",
        f"Seniority levels · {', '.join(p['seniority_levels'] or []) or 'unrestricted'}",
        "## Recommendations",
        f"Ranking · {d['ranking']} ({d['status']})",
        f"Stored · {pool.get('stored')} · Fresh · {pool.get('fresh_active')}"
        f" · Eligible · {pool.get('eligible')}"
        f" · Ranked · {d['ranked']} · Returned · {d['returned']}",
        *top,
        "## Skill gaps",
        f"Assessable · {gap['assessable']} of {gap['returned']}"
        f" · Insufficient evidence · {gap['insufficient_evidence']}",
        *[
            f"- {key} · "
            + (
                ", ".join(
                    f"{skill} ({v['numerator']}/{v['denominator']})" for skill, v in values.items()
                )
                or "none observed"
            )
            for key, values in gap["frequencies"].items()
        ],
        "## Runtime",
        f"Profile · {system['matching_profile']} · Policy · {d.get('ordering_policy', 'legacy')}"
        f" · Backend · {models['backend']}"
        f" · Revision · {models['revision']}",
        f"TF-IDF · {models['tfidf']} · Semantic · {models['semantic']}",
        f"Service seconds · {d['seconds']['recommendation_total']}"
        f" · Cache hits / misses · {cache['hits']} / {cache['misses']}",
        f"Interpretation cache hits / misses / calls · {icache.get('hits')} / "
        f"{icache.get('misses')} / {icache.get('interpreter_calls')}"
        f" · Shared entries (read-time) · "
        f"{sys_icache.get('entries')}/{sys_icache.get('max_entries')}",
        f"Sync · {sync.get('outcome')} · Transport attempts · {sync.get('attempts')}",
        f"Warnings · {', '.join(warnings) or 'none recorded'}",
        "None means unavailable or unspecified. Scores show relative order within this pool. "
        "Text similarity alone cannot establish qualification. Missing evidence cannot establish "
        "absence of a skill. Frequencies use assessable returned jobs only.",
        "This snapshot can expire. Skills and preferences may identify a person. Share privately.",
    ]
    return "\n\n".join(lines) + "\n"


def archive(report_id, manifest, details):
    report_id = identifier(report_id)
    buffer = BytesIO()
    hashes = {}
    remaining = MAX_BYTES
    encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, indent=2)
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as output:

        def add(name, value):
            nonlocal remaining
            chunks = encoder.iterencode(value) if name.endswith(".json") else (value,)
            digest = hashlib.sha256()
            with output.open(name, "w") as target:
                for chunk in chunks:
                    payload = chunk.encode("utf-8")
                    remaining -= len(payload)
                    if remaining < 0:
                        raise ValueError("Report size limit exceeded")
                    target.write(payload)
                    digest.update(payload)
            if name != "manifest.json":
                hashes[name] = digest.hexdigest()

        for name in PAYLOADS:
            if name in details:
                add(name, details[name])
        add("recommendations.csv", comparison(details["recommendations.json"]))
        add("summary.md", summary(report_id, details))
        add(
            "manifest.json",
            manifest | {"report_id": report_id, "included": list(hashes), "sha256": hashes},
        )
    if buffer.tell() > MAX_BYTES:
        raise ValueError("Report size limit exceeded")
    return buffer.getvalue()
