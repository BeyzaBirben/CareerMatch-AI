from scripts.benchmark_final_performance import candidate, listing, stats


def test_performance_samples_report_only_supported_percentiles():
    assert stats([2]) == {
        "n": 1,
        "min": 2,
        "max": 2,
        "median": 2,
        "mean": 2,
        "sd": None,
        "p95": None,
    }
    assert stats(range(1, 21))["p95"] == 19


def test_performance_fixtures_are_stable_nested_and_local():
    small = [listing(i) for i in range(1, 4)]
    assert small == [listing(i) for i in range(1, 6)][:3]
    assert len({row.job.identity for row in small}) == 3
    assert all(row.job.source_state == "demo" for row in small)
    from careermatch.planning import QueryPlanner

    planner = QueryPlanner()
    for i in range(8):
        profile, preferences, _ = candidate(i)
        assert planner.build(planner.prepare(profile, preferences)).status == "ready"
    left, right = candidate(0), candidate(1)
    assert left[0].clean_text != right[0].clean_text
    assert left[2].mode == right[2].mode == "local"
    assert left[2].language == "en" and right[2].language == "tr"
