from datetime import timedelta
from io import BytesIO

import httpx
import pymupdf
from docx import Document

from careermatch.providers import BoardCatalog, JobDiscoveryService, ProviderRegistry


def resume(language="en", text=None):
    paragraphs = (
        (
            "Fictional backend developer",
            "Built Python and FastAPI services. Wrote SQL queries and used "
            "PostgreSQL, Git and Docker.",
        )
        if language == "en"
        else (
            "Kurgusal yazılım geliştirici",
            "Python ve FastAPI ile servis geliştirdim.",
            "SQL sorguları yazdım. PostgreSQL, Git ve Docker kullandım.",
        )
    )
    if text:
        paragraphs = (text,)
    if language == "en":
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_textbox(page.rect + (36, 36, -36, -36), "\n".join(paragraphs))
            return document.tobytes(), "synthetic.pdf"
    document = Document()
    for paragraph in paragraphs:
        document.add_paragraph(paragraph)
    out = BytesIO()
    document.save(out)
    return out.getvalue(), "synthetic.docx"


def demo_discovery(now, *, capture=None, fail=False, failed_geo=None):
    published = now()
    tick = [0.0]

    async def sleep(delay):
        tick[0] += delay

    def respond(request):
        if capture is not None:
            capture.append(str(request.url))
        params = dict(request.url.params)
        if fail or (failed_geo is not None and params.get("geo") == failed_geo):
            raise httpx.ReadTimeout("simulated timeout")
        common = {"apiVersion": "2.2.19", "success": True, "statusCode": 200}
        if "ids" in params:
            ids = [int(i) for i in params["ids"].split(",")]
            return httpx.Response(
                200,
                json=common
                | {
                    "checkedAt": now().isoformat(),
                    "count": len(ids),
                    "jobs": [{"id": i, "status": "closed" if i == 6 else "active"} for i in ids],
                },
            )
        specimens = (
            ("Backend Developer", "Anywhere", "Requirements: Python, FastAPI and SQL."),
            ("Platform Engineer", "Türkiye", "Required: Docker. Preferred: Kubernetes."),
            ("Editorial Assistant", "Anywhere", "Support our weekly editorial meetings."),
            ("Data Engineer", "United States", "Required: Python and SQL."),
            ("Analyst", "Unspecified", "Build reports with SQL."),
            ("Database Developer", "Anywhere", "Required: PostgreSQL."),
        )
        jobs = [
            {
                "id": i,
                "jobTitle": title,
                "companyName": "Synthetic Studio",
                "jobGeo": geo,
                "jobDescription": desc,
                "jobType": ["Full-Time"],
                "pubDate": (published - timedelta(days=20 if i == 1 else 1)).isoformat(),
                "url": f"https://jobicy.com/jobs/{i}-synthetic",
            }
            for i, (title, geo, desc) in enumerate(specimens, 1)
        ]
        return httpx.Response(
            200,
            json=common
            | {
                "documentationUrl": "https://jobicy.com/jobs-rss-feed",
                "jobCount": len(jobs),
                "lastUpdate": "",
                "nextCursor": None,
                "hasMore": False,
                "appliedFilters": params | {"count": int(params["count"])},
                "jobs": jobs,
            },
        )

    return JobDiscoveryService(
        ProviderRegistry(BoardCatalog(boards=[])),
        transport=httpx.MockTransport(respond),
        clock=lambda: tick[0],
        sleeper=sleep,
        now=now,
    )
