import argparse
import json
import multiprocessing
import time
from contextlib import ExitStack
from unittest.mock import patch

from benchmark_final_performance import OUT, memory

CASES = (
    "single",
    "multiple",
    "columns",
    "unicode",
    "long",
    "at_limit",
    "scan",
    "corrupt",
    "oversize",
)


def document(case):
    import pymupdf

    from scripts.recommendation_demo import resume

    if case in ("unicode", "long"):
        return resume(
            "tr",
            (
                "Python ve SQL kullanarak veri işleme servisleri geliştirdim. "
                * (100 if case == "long" else 1)
            ),
        )
    if case == "corrupt":
        return b"invalid synthetic document", "sample.pdf"
    if case == "oversize":
        return bytes(5 * 1024**2 + 1), "sample.pdf"
    with pymupdf.open() as doc:
        for _ in range(6 if case == "multiple" else 1):
            page = doc.new_page()
            if case == "scan":
                image = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
                image.clear_with(180)
                page.insert_image(pymupdf.Rect(50, 50, 250, 250), pixmap=image)
            else:
                page.insert_text((40, 60), "Synthetic engineer. Built Python and SQL services.")
                if case == "columns":
                    page.insert_text((320, 60), "Projects: Tested APIs using Docker.")
        content = doc.tobytes(no_new_id=True)
    if case == "at_limit":
        start, eof = content.rsplit(b"%%EOF", 1)
        content = start + b" " * (5 * 1024**2 - len(content)) + b"%%EOF" + eof
    return content, "sample.pdf"


def parsing(case, target):
    from careermatch.parsing import service as parsing_service
    from careermatch.services import CandidateService

    content, name = document(case)
    service = CandidateService()
    samples = []
    for _ in range(3):
        stages = {}

        def observe(fn, stages=stages):
            def timed(*args, **kwargs):
                start = time.perf_counter()
                try:
                    return fn(*args, **kwargs)
                finally:
                    stages[fn.__name__] = time.perf_counter() - start

            return timed

        with ExitStack() as stack:
            for k in ("validate_upload", "extract_pdf", "extract_docx", "normalize_text"):
                stack.enter_context(
                    patch.object(parsing_service, k, observe(getattr(parsing_service, k)))
                )
            before = memory()
            cpu = time.process_time()
            result = service.analyze_resume(content, name, "tr" if name.endswith("docx") else "en")
            samples.append(
                {
                    "case": case,
                    "bytes": len(content),
                    "chars": len(result.profile.clean_text) if result.profile else 0,
                    "status": result.status,
                    "warnings": result.warnings,
                    "cpu": time.process_time() - cpu,
                    "before": before,
                    **memory(),
                    **stages,
                    **result.seconds,
                }
            )
            if case == "oversize":
                assert "extract_pdf" not in stages and result.profile is None
            assert (result.profile is None) == (case in ("oversize", "corrupt", "scan"))
    target.write_text(json.dumps(samples), encoding="utf-8")


def run(out):
    from benchmark_storage import benchmark

    folder = out / "diagnostics"
    folder.mkdir()
    for case in CASES:
        p = multiprocessing.get_context("spawn").Process(
            target=parsing, args=(case, folder / (case + ".json"))
        )
        p.start()
        p.join(30)
        if p.is_alive():
            p.kill()
            p.join()
        code = p.exitcode
        p.close()
        if code:
            raise RuntimeError(f"Parse worker {case} exited {code}")
    data = [benchmark(n) for n in (100, 1000)]
    (folder / "storage.json").write_text(json.dumps(data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id")
    args = parser.parse_args()
    target = (OUT / args.run_id).resolve()
    if target.parent != OUT.resolve() or not (target / "benchmark_config.json").is_file():
        parser.error("Select an existing benchmark run.")
    run(target)
