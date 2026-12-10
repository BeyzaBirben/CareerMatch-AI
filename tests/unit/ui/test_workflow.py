from types import SimpleNamespace

import pytest

from careermatch.ui.i18n import translator
from careermatch.ui.results import gaps, original_url, sync_label
from careermatch.ui.session import Workflow


def test_explicit_authorization_and_reset():
    flow = Workflow()
    flow.edit("roles", ["Backend Developer"])
    flow.confirm(language="tr", default_k=10, demo=False)
    assert flow.options.mode == "local" and flow.options.years_experience is None
    flow.edit("refresh", True)
    assert flow.options is None
    flow.confirm(language="tr", default_k=10, demo=False)
    assert flow.options.mode == "live_if_due"
    assert flow.replace().edits == {} and flow.replace().generation == 1


def test_confirm_preserves_evidence_distinctions():
    flow = Workflow(
        edits={"roles": ["Backend Developer"], "accepted": ["SQL"], "excluded": ["SQL"]}
    )
    with pytest.raises(ValueError, match="skill_conflict"):
        flow.confirm(language="en", default_k=10, demo=False)
    flow.edit("excluded", ["Docker"])
    flow.edit("additional", ["Python"])
    flow.edit("top_k", 50)
    flow.confirm(language="en", default_k=10, demo=False)
    assert flow.preferences.accepted_detected_skills == ("SQL",)
    assert flow.preferences.excluded_skills == ("Docker",)
    assert flow.preferences.additional_confirmed_skills == ("Python",)
    assert flow.options.top_k == 50


def test_gap_scope_excludes_unknown_and_counts_jobs():
    def item(assessed):
        return SimpleNamespace(
            skills=SimpleNamespace(
                required=0.0 if assessed else None,
                preferred=None,
                matched_required=(),
                matched_preferred=(),
                missing_preferred=(),
                missing_required=("SQL", "SQL") if assessed else ("uninterpreted",),
            )
        )

    assessed, counts = gaps([item(True), item(False), item(True)])
    assert assessed == 2 and counts["missing_required"] == {"SQL": 2}


def test_external_images_and_embedded_usernames_cannot_be_source_links():
    assert original_url("![image](https://private.example/image.png)") is None
    assert original_url("https://jobicy.com@evil.example/jobs/1-a") is None


def test_sync_history_uses_operation_specific_labels():
    tr = translator("tr")
    assert sync_label("empty", True, tr) == "İlan bulunmadan tamamlandı"
    assert sync_label("running", False, tr) == "Devam ediyor"
    assert sync_label("deferred", True, tr) == tr("sim_deferred")
    assert sync_label("deferred", False, tr) == tr("deferred")
    assert sync_label("interrupted", False, translator("en")) == "Interrupted"


def test_gap_counts_supported_alternatives_as_one_requirement():
    item = SimpleNamespace(
        requirements=SimpleNamespace(units=(
            SimpleNamespace(category="required", skills=("Python", "Java")),
            SimpleNamespace(category="preferred", skills=("SQL",)),
        )),
        skills=SimpleNamespace(
            required=1.0, preferred=1.0, satisfied_alternatives=("Python / Java",),
            matched_required=("Python", "Java"), matched_preferred=("SQL",),
            missing_required=(), missing_preferred=(),
        ),
    )
    assessed, counts = gaps([item])
    assert assessed == 1
    assert counts["matched_required"] == {"Python / Java": 1}
    assert counts["matched_preferred"] == {"SQL": 1}
    assert not counts["missing_required"] and gaps(())[0] == 0
