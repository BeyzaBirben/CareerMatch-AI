from time import perf_counter
from typing import BinaryIO

from careermatch.parsing import create_candidate_profile, parse_resume
from careermatch.parsing.exceptions import ResumeParsingError
from careermatch.planning import QueryPlanner, SearchPreferences
from careermatch.services.models import Language, ResumeAnalysis
from careermatch.skills import SkillExtractionError, SkillExtractor
from careermatch.skills.service import extract_profile_skills


class CandidateService:
    def __init__(self) -> None:
        self.planner = QueryPlanner()
        self.extractor = SkillExtractor(self.planner.taxonomy)

    def analyze_resume(
        self, content: bytes | BinaryIO, filename: str, language: Language = "en"
    ) -> ResumeAnalysis:
        if language not in ("en", "tr"):
            raise ValueError("Unsupported presentation language.")
        start = perf_counter()
        times = {}
        try:
            profile = create_candidate_profile(parse_resume(content, filename))
            times["parse"] = perf_counter() - start
            step = perf_counter()
            profile, extraction = extract_profile_skills(profile, extractor=self.extractor)
            times["skills"] = perf_counter() - step
            plan = self.planner.prepare(profile, SearchPreferences(query_language=language))
            return ResumeAnalysis(
                status="ready",
                message="Tercihleri gözden geçirin." if language == "tr" else "Review preferences.",
                profile=profile,
                extraction=extraction,
                suggested_roles=plan.suggested_roles,
                missing=("role_selection", "experience"),
                warnings=profile.extraction_warnings,
                seconds=times | {"analysis": perf_counter() - start},
            )
        except (ResumeParsingError, SkillExtractionError) as exc:
            code = exc.code.value
            return ResumeAnalysis(
                status="insufficient_resume_text"
                if code == "NO_EXTRACTABLE_TEXT"
                else "invalid_resume",
                message="Belge okunamadı." if language == "tr" else "Unable to read the resume.",
                warnings=(code, *(w.value for w in exc.warnings))
                if isinstance(exc, ResumeParsingError)
                else (code,),
                seconds={"analysis": perf_counter() - start},
            )
