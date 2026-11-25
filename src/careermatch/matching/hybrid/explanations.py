from careermatch.matching.hybrid.models import Components, SkillMatch

SKILL_CODES = {
    "matched_required": "REQUIRED_SKILL_MATCH",
    "matched_preferred": "PREFERRED_SKILL_MATCH",
    "missing_required": "REQUIRED_SKILL_NOT_EVIDENCED",
    "missing_preferred": "PREFERRED_SKILL_NOT_EVIDENCED",
    "learning": "LEARNING_ONLY_SKILL",
    "uncertain": "SKILL_EVIDENCE_UNCERTAIN",
    "satisfied_alternatives": "ALTERNATIVE_SATISFIED",
}

TEXT = {
    "en": {
        "user_confirmed": "Confirmed by the user",
        "user_accepted": "Accepted detection",
        "detected_positive": "Automatically detected",
        "missing_required": "Required, no evidence",
        "missing_preferred": "Preferred, no evidence",
        "learning": "Learning",
        "uncertain": "Uncertain evidence",
        "satisfied_alternatives": "Alternative supported",
        "EXPERIENCE_UNKNOWN": "Experience could not be assessed.",
        "SKILL_SPECIFIC_EXPERIENCE_UNKNOWN": "Technology-specific tenure is unknown.",
        "EXPERIENCE_REQUIREMENT_MET": "Reported experience meets the stated minimum.",
        "EXPERIENCE_BELOW_REQUIREMENT": "Reported experience is below the stated minimum.",
        "ROLE_UNKNOWN": "Role preference or job role is unknown.",
        "ROLE_EXACT_MATCH": "The role matches an explicit preference.",
        "ROLE_RELATED_MATCH": "The catalog lists a related role.",
        "ROLE_DIFFERENT": "The role differs from the selected roles.",
        "TITLE_ONLY_JOB": "The job description is missing. The title is the only posting text.",
        "tied_pool": "Text scores could not distinguish jobs in this pool.",
        "RETRIEVAL_ONLY_RANKING": "Only text comparisons supplied evidence for this ranking. "
        "The score describes the order within this pool.",
        "REQUIREMENTS_NOT_ASSESSABLE": "Information is insufficient to assess skill requirements "
        "or a positive minimum experience requirement.",
        "INSUFFICIENT_POSITIVE_EVIDENCE": "The available profile does not establish a match "
        "for the evaluated requirements.",
        "STRUCTURED_REQUIREMENT_EVIDENCE": "The profile supports at least one stated requirement.",
        "OBSERVED_WEIGHTS_ONLY": "Only observed components contribute at their original weights.",
        "negated": "Explicitly negated in the profile",
        "excluded": "Excluded by the user",
        "SNIPPET_JOB": "The description is partial.",
        "LOW_INFORMATION_COVERAGE": "Some weighted components lack information.",
        "MISSING_NEUTRAL_IMPUTATION": "Unavailable weighted components use the neutral value 0.5.",
        "UNSCORABLE": "No weighted component can be assessed.",
        "retrieval": "Relative retrieval",
        "skills": "Skill evidence",
        "experience": "Experience",
        "role": "Role preference",
        "contributions": "Ranking contributions",
    },
    "tr": {
        "user_confirmed": "Kullanıcı onayı",
        "user_accepted": "Kabul edilen tespit",
        "detected_positive": "Otomatik tespit",
        "missing_required": "Zorunlu, profilde kanıt yok",
        "missing_preferred": "Tercih edilen, profilde kanıt yok",
        "learning": "Öğrenme aşamasında",
        "uncertain": "Belirsiz kanıt",
        "satisfied_alternatives": "Karşılanan alternatif",
        "EXPERIENCE_UNKNOWN": "Deneyim uyumu değerlendirilemedi.",
        "SKILL_SPECIFIC_EXPERIENCE_UNKNOWN": "Teknolojiye özgü deneyim süresi bilinmiyor.",
        "EXPERIENCE_REQUIREMENT_MET": "Bildirilen deneyim ilandaki asgari süreyi karşılıyor.",
        "EXPERIENCE_BELOW_REQUIREMENT": "Bildirilen deneyim asgari sürenin altında.",
        "ROLE_UNKNOWN": "Rol tercihi veya ilan rolü bilinmiyor.",
        "ROLE_EXACT_MATCH": "İlan rolü açık tercihle eşleşiyor.",
        "ROLE_RELATED_MATCH": "Katalogda ilişkili bir rol bulunuyor.",
        "ROLE_DIFFERENT": "İlan rolü seçilen rollerden farklı.",
        "TITLE_ONLY_JOB": "İlan açıklaması eksik. İlan metni yalnızca başlıktan oluşuyor.",
        "tied_pool": "Metin puanları bu havuzda göreli bir sıra belirleyemedi.",
        "RETRIEVAL_ONLY_RANKING": "Bu ilanın sıralamasına yalnızca metin benzerliği katkı sağladı. "
        "Puan bu havuzdaki göreli sırayı gösterir.",
        "REQUIREMENTS_NOT_ASSESSABLE": "Beceri gereksinimlerini veya sıfırdan büyük bir asgari "
        "deneyim şartını değerlendirmeye yetecek bilgi yok.",
        "INSUFFICIENT_POSITIVE_EVIDENCE": "Mevcut profil, değerlendirilen gereksinimler için "
        "olumlu eşleşme kanıtı sunmuyor.",
        "STRUCTURED_REQUIREMENT_EVIDENCE": "Profil, belirtilen en az bir gereksinimi destekliyor.",
        "OBSERVED_WEIGHTS_ONLY": "Mevcut bileşenler özgün ağırlıklarıyla katkı sağladı.",
        "negated": "Profilde açıkça olumsuzlanan",
        "excluded": "Kullanıcının hariç tuttuğu",
        "SNIPPET_JOB": "İlan açıklaması kısmi.",
        "LOW_INFORMATION_COVERAGE": "Bazı ağırlıklı bileşenler için bilgi eksik.",
        "MISSING_NEUTRAL_IMPUTATION": "Eksik ağırlıklı bileşenlere nötr 0,5 değeri uygulandı.",
        "UNSCORABLE": "Değerlendirilebilir ağırlıklı bileşen yok.",
        "retrieval": "Göreli metin sırası",
        "skills": "Beceri kanıtı",
        "experience": "Deneyim",
        "role": "Rol tercihi",
        "contributions": "Sıralama katkıları",
    },
}


def explain(
    language: str,
    skills: SkillMatch,
    codes: tuple[str, ...],
    components: Components,
    effective: Components,
) -> str:
    phrases = TEXT[language]
    parts = [phrases[code] for code in codes if code in phrases]
    if {"LEXICAL_CHANNEL_UNINFORMATIVE", "SEMANTIC_CHANNEL_UNINFORMATIVE"} <= set(codes):
        parts.append(phrases["tied_pool"])
    contributions = []
    for key, weight in effective.model_dump().items():
        score = getattr(components, key)
        if weight and score is not None:
            contributions.append(f"{phrases[key]} {weight * score:.3f}")
    if contributions:
        parts.append(phrases["contributions"] + " — " + ", ".join(contributions) + ".")
    for kind in (
        "user_confirmed",
        "user_accepted",
        "detected_positive",
        "negated",
        "excluded",
        "missing_required",
        "missing_preferred",
        "learning",
        "uncertain",
        "satisfied_alternatives",
    ):
        names = getattr(skills, kind, None)
        if names is None:
            names = [item.name for item in skills.observations if item.evidence == kind]
        if names:
            parts.append(phrases[kind] + " — " + ", ".join(names[:4]) + ".")
    text = " ".join(parts)
    return text if len(text) <= 1400 else text[:1399] + "…"
