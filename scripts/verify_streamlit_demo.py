import ipaddress
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import streamlit as st

from careermatch.services import RecommendationService
from careermatch.storage.repository import JobRepository
from careermatch.ui import resources
from careermatch.ui.app import main

ROOT = Path(__file__).resolve().parents[1]
CLOCK = ROOT / "artifacts/final-ui/clock.txt"


@st.cache_resource(show_spinner=False)
def network_guard():
    denied = []

    def guard(event, args):
        if event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
            if not isinstance(args[-1], tuple):
                return
            host = args[-1][0]
        elif event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
            host = args[0]
        else:
            return
        if host in (None, "localhost", "localhost."):
            return
        try:
            if ipaddress.ip_address(host).is_loopback:
                return
        except ValueError:
            pass
        denied.append(event)
        raise PermissionError("External connections disabled for local UI verification.")

    sys.addaudithook(guard)
    return denied


def now():
    return datetime(2026, 12, 1, tzinfo=UTC) + timedelta(seconds=int(CLOCK.read_text()))


class DemoRepository(JobRepository):
    def __init__(self, db):
        if db.config.mode != "demo":
            raise ValueError("Browser verification requires demo storage.")
        super().__init__(db, now=now)


class DemoService(RecommendationService):
    def __init__(self, repo=None, **kwargs):
        if repo is None or repo.db.config.mode != "demo":
            raise ValueError("Browser verification requires demo storage.")
        super().__init__(repo, **kwargs)

    def recommend(self, *args, **kwargs):
        result = super().recommend(*args, **kwargs)
        with self.repo.db.connection() as conn:
            job_only = not conn.execute(
                "SELECT 1 FROM embeddings WHERE job NOT LIKE 'jobicy:%' LIMIT 1"
            ).fetchone()
            dump = "\n".join(conn.iterdump())
        rows = result.recommendations
        record = {
            "profile": result.model_ids.get("matching_profile"),
            "backend": result.model_ids.get("backend"),
            "revision": result.model_ids.get("revision"),
            "titles": [f"{r.rank}. {r.title}" for r in rows],
            "metrics": [f"{v:.4f}" for r in rows for v in
                        (r.relative_score, r.quality.available_weight) if v is not None],
            "job_only": job_only,
            "private_markers_absent": all(s not in dump for s in ("Orchid-demo", "Cedar-demo")),
            "external_events": len(network_guard()),
        }
        CLOCK.with_name("last-request.json").write_text(json.dumps(record), encoding="utf-8")
        return result


if __name__ == "__main__":
    if not CLOCK.is_file() or not os.environ.get("CM_UI_CLOCK"):
        raise SystemExit("Initialize the verification clock before starting the demo.")
    network_guard()
    resources.JobRepository = DemoRepository
    resources.RecommendationService = DemoService
    main()
