from functools import partial

TEXT = {
    "report": ("Test & Diagnostics Report", "Test ve Tanılama Raporu"),
    "report_id": ("Test ID (no names)", "Test kodu (isim kullanma)"),
    "report_download": ("Download diagnostic report (.zip)", "Tanılama raporunu indir (.zip)"),
    "report_geo": ("Include country and city preferences", "Ülke ve şehir tercihlerini ekle"),
    "report_jobs": ("Include synthetic demo descriptions", "Örnek ilan açıklamalarını ekle"),
    "report_private": (
        "Skills and preferences can identify people. Use fictional data and share privately. "
        "Live descriptions are excluded. Downloaded files cannot be revoked.",
        "Beceriler ve tercihler kişiyi tanımlayabilir. Kurgusal veri kullan ve gizli paylaş. "
        "Canlı ilan metinleri eklenmez. İndirilen dosyalar geri alınamaz.",
    ),
    "report_update": (
        "Export requires Streamlit with on-demand downloads.",
        "Rapor için istek anında indirme destekleyen bir Streamlit sürümü gerekir.",
    ),
    "OCR_REQUIRED": (
        "Scanned pages need text extraction. Upload a searchable PDF or a DOCX with "
        "selectable text.",
        "Taranmış sayfalarda metin çıkarımı gerekiyor. Aranabilir PDF veya seçilebilir metin "
        "içeren DOCX yükle.",
    ),
    "INVALID_TRAINING_CORPUS": (
        "Ask the operator to restore the approved TF-IDF training file.",
        "Yöneticiden onaylı TF-IDF eğitim dosyasını geri yüklemesini iste.",
    ),
    "INVALID_TFIDF_ARTIFACT": (
        "Ask the operator to verify the approved TF-IDF model file.",
        "Yöneticiden onaylı TF-IDF model dosyasını doğrulamasını iste.",
    ),
    "INCOMPATIBLE_TFIDF_ARTIFACT": (
        "Check the TF-IDF model identity and the installed runtime versions.",
        "TF-IDF model kimliğini ve kurulu çalışma ortamı sürümlerini kontrol et.",
    ),
    "TFIDF_ARTIFACT_UNAVAILABLE": (
        "Check read access to the local TF-IDF file.",
        "Yerel TF-IDF dosyasına okuma erişimini kontrol et.",
    ),
    "NO_TEXT_ON_PAGE": (
        "A page contained no readable text.",
        "Bir sayfada okunabilir metin bulunamadı.",
    ),
    "PARTIAL_TEXT_EXTRACTION": (
        "Only part of the document text could be read.",
        "Belge metninin yalnızca bir kısmı okunabildi.",
    ),
    "READING_ORDER_HEURISTIC": (
        "Check the reading order of multi-column text.",
        "Çok sütunlu metinlerde okuma sırasını kontrol et.",
    ),
    "LAYOUT_NOT_FULLY_SUPPORTED": (
        "Some layout elements could not be read.",
        "Bazı yerleşim öğeleri okunamadı.",
    ),
    "PDF_REPAIRED": (
        "The reader repaired the PDF.",
        "PDF okunurken onarıldı.",
    ),
    "EMBEDDED_CONTENT_IGNORED": (
        "Embedded content was excluded.",
        "Gömülü içerik dışarıda bırakıldı.",
    ),
    "EXTERNAL_RESOURCES_IGNORED": (
        "External document resources were excluded.",
        "Harici belge kaynakları dışarıda bırakıldı.",
    ),
    "SPARSE_TEXT": (
        "Very little text was found. Check your extracted skills.",
        "Çok az metin bulundu. Çıkarılan becerileri kontrol et.",
    ),
    "TEXT_ENCODING_ISSUES": (
        "Some characters may have been read incorrectly.",
        "Bazı karakterler yanlış okunmuş olabilir.",
    ),
    "PASSWORD_PROTECTED": (
        "Upload an unencrypted copy.",
        "Şifresiz bir kopya yükle.",
    ),
    "FILE_TOO_LARGE": (
        "Choose a smaller document within the displayed limit.",
        "Gösterilen sınır içinde daha küçük bir belge seç.",
    ),
    "PAGE_LIMIT_EXCEEDED": (
        "Use a shorter version of the document.",
        "Belgenin daha kısa bir sürümünü kullan.",
    ),
    "RESOURCE_LIMIT_EXCEEDED": (
        "Try a shorter, simpler document.",
        "Daha kısa ve sade bir belge kullan.",
    ),
    "filter_hint": (
        "Strict filters exclude jobs with missing or incompatible information. Geographic "
        "coverage does not verify work authorization.",
        "Kesin filtreler, bilgisi eksik veya uyumsuz ilanları eler. Coğrafi kapsam çalışma "
        "iznini doğrulamaz.",
    ),
    "lang_hint": (
        "After changing the explanation language, confirm your preferences and generate "
        "matches again.",
        "Açıklama dilini değiştirdikten sonra tercihlerini onayla ve eşleşmeleri yeniden "
        "oluştur.",
    ),
    "skill_empty": (
        "No catalog skill was detected. You can still confirm a skill or select a role.",
        "Katalogdan beceri tespit edilmedi. Yine de bir beceri onaylayabilir veya rol "
        "seçebilirsin.",
    ),
    "passive_note": (
        "While this page is connected, local job observations are checked every 15 seconds.",
        "Sayfa bağlıyken yerel ilan gözlemleri 15 saniyede bir kontrol edilir.",
    ),
    "alternatives": (
        "Supported alternatives (one option suffices)",
        "Desteklenen alternatifler (bir seçenek yeterli)",
    ),
    "gap_note": (
        "A slash joins alternative skills. A gap means the reviewed profile lacks supporting "
        "evidence. Actual ability remains undetermined.",
        "Eğik çizgi alternatif becerileri birleştirir. Açık, incelenen profilde destekleyici "
        "kanıt bulunmadığını gösterir. Adayın gerçek yetkinliği belirsiz kalır.",
    ),
    "active_profile": (
        "Active matching profile",
        "Etkin eşleştirme profili",
    ),
    "method_study": (
        "Frozen exploratory evaluation",
        "Dondurulmuş keşifsel değerlendirme",
    ),
    "study_note": (
        "RRF led on primary NDCG@5. Legacy led among the hybrids and retained structured "
        "explanations. The project kept legacy for production.",
        "Birincil NDCG@5 ölçümünde RRF öndeydi. Hibrit yöntemler arasında legacy öndeydi ve "
        "yapılandırılmış açıklamaları korudu. Proje üretimde legacy kullanmayı sürdürdü.",
    ),
    "study_limits": (
        "12 synthetic candidate families and 20 shared job families. Authorship and "
        "annotation were AI-assisted. AI review covered 335/335 items and completed human "
        "review covered 0/335. The benchmark lacked independence. Agreement was unmeasured "
        "and real-world hiring effectiveness remains unknown.",
        "12 sentetik aday ailesi ve 20 ortak ilan ailesi kullanıldı. Yazım ve etiketleme "
        "yapay zekâ destekliydi. Yapay zekâ 335/335 öğeyi inceledi. Tamamlanan insan "
        "incelemesi 0/335. Kıyaslama bağımsız değildi. Değerlendiriciler arası uyum "
        "ölçülmedi ve gerçek işe alım etkisi bilinmiyor.",
    ),
    "effective": (
        "Effective weight",
        "Etkin ağırlık",
    ),
    "application": (
        "Application state",
        "Uygulama durumu",
    ),
    "latest_model_failure": (
        "Model initialization failed on the latest request in this session.",
        "Bu oturumun son isteğinde model başlatılamadı.",
    ),
    "steps": (
        "Upload CV → Review skills → Set preferences → Find matches",
        "CV yükle → Becerileri incele → Tercihleri belirle → Eşleşmeleri bul",
    ),
    "feat_cv": ("CV intelligence", "CV analizi"),
    "feat_sem": ("Semantic job matching", "Semantik iş eşleştirme"),
    "feat_exp": ("Explainable recommendations", "Açıklanabilir öneriler"),
    "feat_gap": ("Skill gap insights", "Beceri açığı analizi"),
    "feat_jobs": ("Current remote jobs", "Güncel uzaktan işler"),
    "feat_priv": ("Candidate privacy", "Aday gizliliği"),
    "brief_cv": (
        "Extract skill evidence from English or Turkish PDFs and DOCX files.",
        "Türkçe veya İngilizce PDF ve DOCX belgelerinden beceri kanıtlarını çıkar.",
    ),
    "brief_sem": (
        "Compare job and CV text with TF-IDF and multilingual E5.",
        "İlan ve CV metnini TF-IDF ve çok dilli E5 ile karşılaştır.",
    ),
    "brief_exp": (
        "Inspect the components behind each rank.",
        "Her sıranın dayandığı bileşenleri incele.",
    ),
    "brief_gap": (
        "See which requirements have supporting evidence.",
        "Hangi şartların kanıtla desteklendiğini gör.",
    ),
    "brief_jobs": (
        "Explore recently verified Jobicy listings.",
        "Yakın zamanda açık olduğu doğrulanan Jobicy ilanlarını incele.",
    ),
    "brief_priv": (
        "Keep your profile and decisions in this session.",
        "Profilini ve kararlarını bu oturumda tut.",
    ),
    "NON_POSITIVE_SKILL_MENTIONS": (
        "Review learning, negated or uncertain mentions before confirming skills.",
        "Becerileri onaylamadan önce öğrenilen, olumsuz veya belirsiz ifadeleri incele.",
    ),
    "CONFLICTING_SKILL_MENTIONS": (
        "The document contains conflicting evidence. Review the mentions before choosing.",
        "Belgede çelişen kanıtlar var. Seçim yapmadan önce ifadeleri incele.",
    ),
    "warning_count": ("Analysis warnings", "Analiz uyarıları"),
    "suggested_count": ("Suggested roles", "Önerilen roller"),
    "accepted_count": ("Accepted", "Kabul edilen"),
    "excluded_count": ("Excluded", "Hariç tutulan"),
    "additional_count": ("Additional confirmed", "Ek onaylanan"),
    "categories": ("Detected skills by category", "Kategoriye göre tespit edilen beceriler"),
    "selected_roles": ("Selected roles", "Seçilen roller"),
    "none_selected": ("No role selected yet.", "Henüz rol seçilmedi."),
    "programming_language": ("Programming languages", "Programlama dilleri"),
    "web_development": ("Web development", "Web geliştirme"),
    "database": ("Databases", "Veritabanları"),
    "data_science": ("Data science", "Veri bilimi"),
    "devops_cloud": ("DevOps and cloud", "DevOps ve bulut"),
    "software_engineering": ("Software engineering", "Yazılım mühendisliği"),
    "mobile_vision": ("Mobile and computer vision", "Mobil ve bilgisayarlı görü"),
    "career": ("Career direction", "Kariyer hedefi"),
    "geographic": ("Geographic preferences", "Konum tercihleri"),
    "job_terms": ("Employment preferences", "Çalışma tercihleri"),
    "settings": ("Recommendation settings", "Öneri ayarları"),
    "dirty": (
        "Your choices have changed. Confirm them and generate new matches.",
        "Seçimlerin değişti. Tercihlerini onaylayıp eşleşmeleri yeniden oluştur.",
    ),
    "demo_scope": (
        "Synthetic listings simulate the Jobicy remote feed and its availability checks.",
        "Sentetik ilanlar Jobicy uzaktan çalışma akışını ve açık ilan kontrollerini canlandırır.",
    ),
    "demo_source": ("Synthetic demo", "Sentetik demo"),
    "sim_checked": ("Simulated active check", "Simüle edilen açık ilan kontrolü"),
    "interrupted": ("Interrupted", "Kesintiye uğradı"),
    "running": ("In progress", "Devam ediyor"),
    "sync_empty": ("Completed with no listings", "İlan bulunmadan tamamlandı"),
    "sim_sync": ("Simulated synchronization", "Simüle edilen eşitleme"),
    "sim_attempts": ("Simulated transport attempts", "Simüle edilen istek sayısı"),
    "sim_deferred": (
        "Demo refresh deferred. The isolated local pool is available.",
        "Demo eşitlemesi ertelendi. Ayrı yerel havuz kullanılabilir.",
    ),
    "sim_active": ("Simulated active listings", "Simülasyonda açık ilan"),
    "retrieval_metrics": ("Retrieval scores", "Getirim puanları"),
    "hybrid_parts": ("Hybrid components", "Hibrit bileşenler"),
    "nominal": ("Nominal weights", "Nominal ağırlıklar"),
    "weight_note": (
        "Available weight measures evidence coverage. It is not statistical confidence.",
        "Kullanılabilir ağırlık kanıt kapsamını gösterir. İstatistiksel güveni ölçmez.",
    ),
    "assessed": ("Assessable jobs", "Değerlendirilebilen ilan"),
    "unassessed": ("Insufficient skill evidence", "Beceri kanıtı yetersiz"),
    "storage": ("Storage and availability", "Depo ve ilan durumu"),
    "sync_history": ("Synchronization history", "Eşitleme geçmişi"),
    "job_vectors": ("Job embedding cache", "İlan vektörü önbelleği"),
    "no_request": (
        "No recommendation has been requested in this session.",
        "Bu oturumda henüz öneri istenmedi.",
    ),
    "pipeline": ("Matching pipeline", "Eşleştirme adımları"),
    "pipeline_steps": (
        "PDF/DOCX → Skill evidence → Confirmed roles and preferences → Eligible jobs → "
        "TF-IDF + multilingual E5 → "
        "Weighted reciprocal rank fusion → Hybrid ranking → Explanations and skill gaps",
        "PDF/DOCX → Beceri kanıtları → Onaylı roller ve tercihler → Uygun ilanlar → "
        "TF-IDF + çok dilli E5 → "
        "Ağırlıklı karşılıklı sıra birleşimi → Hibrit sıralama → Açıklamalar ve beceri açıkları",
    ),
    "year_one": ("year", "yıl"),
    "year_many": ("years", "yıl"),
    "hybrid": ("Hybrid", "Hibrit"),
    "onsite": ("On site", "İş yerinde"),
    "sim_permission": ("Demo display permission", "Demo gösterim izni"),
    "sync_state": ("Refresh availability", "Eşitleme durumu"),
    "due": ("Refresh permitted if authorized", "İzin verilirse eşitleme yapılabilir"),
    "complete": ("Completed", "Tamamlandı"),
    "local_only": ("Local only", "Yalnızca yerel"),
    "partial": ("Partially completed", "Kısmen tamamlandı"),
    "permission_denied": ("Access restricted", "Erişim kısıtlı"),
    "ranking_failed": (
        "Ranking failed. Retry or check System status.",
        "Sıralama başarısız. Yeniden dene veya Sistem durumunu incele.",
    ),
    "resource_limit": (
        "Resource limit reached. Review filters and retry.",
        "Kaynak sınırına ulaşıldı. Filtreleri inceleyip yeniden dene.",
    ),
    "role_selection_required": ("Select a target role.", "Bir hedef rol seç."),
    "recognized_role": ("Recognized job role", "Tanınan ilan rolü"),
    "role_status": ("Title recognition", "Başlık tanıma"),
    "role_exact": ("Catalog match", "Katalog eşleşmesi"),
    "role_normalized": ("Interpreted title", "Yorumlanan başlık"),
    "role_ambiguous": ("Ambiguous title", "Belirsiz başlık"),
    "role_unknown": ("Unknown role", "Bilinmeyen rol"),
    "role_comparison": ("Target role comparison", "Hedef rol karşılaştırması"),
    "ROLE_EXACT_MATCH": ("Exact match", "Tam eşleşme"),
    "ROLE_RELATED_MATCH": ("Related role", "İlişkili rol"),
    "ROLE_DIFFERENT": ("Different role", "Farklı rol"),
    "ROLE_UNKNOWN": ("Unavailable comparison", "Karşılaştırma yapılamıyor"),
    "seniority_levels": ("Seniority levels", "Kıdem seviyeleri"),
    "seniority_help": (
        "Leave empty for all levels. Select Unknown seniority to include unresolved jobs. "
        "Jobs with conflicting seniority are excluded when this filter is active.",
        "Tüm seviyeler için boş bırak. Kıdemi bilinmeyen ilanları dahil etmek için "
        "Kıdemi bilinmiyor seç. Filtre etkinken çelişkili ilanlar elenir.",
    ),
    "seniority_info": ("Seniority evidence", "Kıdem kanıtı"),
    "seniority_title": ("Title seniority", "Başlıkta belirtilen kıdem"),
    "seniority_provider": ("Provider label", "Sağlayıcı etiketi"),
    "seniority_employment": ("Employment evidence", "İstihdam türü kanıtı"),
    "seniority_resolved": ("Resolved seniority", "Yorumlanan kıdem"),
    "seniority_internship": ("Internship", "Staj"),
    "seniority_junior": ("Entry-Level / Junior", "Giriş seviyesi / Junior"),
    "seniority_mid": ("Mid-Level", "Orta seviye"),
    "seniority_senior": ("Senior", "Kıdemli"),
    "seniority_staff": ("Staff", "Staff"),
    "seniority_principal": ("Principal", "Baş uzman / Principal"),
    "seniority_lead": ("Lead", "Ekip lideri / Lead"),
    "seniority_manager": ("Manager", "Yönetici"),
    "seniority_director": ("Director", "Direktör"),
    "seniority_unknown": ("Unknown seniority", "Kıdemi bilinmiyor"),
    "seniority_conflicting": ("Conflicting seniority", "Çelişkili kıdem"),
    "seniority_excluded": ("Excluded by seniority", "Kıdem filtresinde elenen"),
    "seniority_unrestricted": ("All levels", "Tüm seviyeler"),
    "seniority_compatibility": ("Seniority filter result", "Kıdem filtresi sonucu"),
    "seniority_matched": ("Selected level", "Seçilen seviye"),
    "seniority_unknown_included": ("Unknown explicitly included", "Bilinmeyen açıkça dahil"),
    "seniority_empty": (
        "No jobs meet your seniority selection. Review the levels in Job preferences.",
        "Kıdem seçimine uyan ilan yok. İş tercihlerindeki seviyeleri gözden geçir.",
    ),
    "insufficient": (
        "Jobs without assessable skill requirements",
        "Beceri şartı değerlendirilemeyen ilanlar",
    ),
    "overview": ("Overview", "Genel bakış"),
    "resume": ("Resume analysis", "CV analizi"),
    "profile": ("Skills & profile", "Beceriler ve profil"),
    "preferences": ("Job preferences", "İş tercihleri"),
    "matches": ("Job matches", "İş eşleşmeleri"),
    "gaps": ("Skill gap analysis", "Beceri açığı analizi"),
    "status": ("System status", "Sistem durumu"),
    "about": ("Methodology", "Yöntem"),
    "nav": ("Workspace", "Çalışma alanı"),
    "language": ("Interface language", "Arayüz dili"),
    "source": ("Job source", "İlan kaynağı"),
    "live": ("Jobicy · local database", "Jobicy · yerel veritabanı"),
    "demo": ("Offline demo · local E5", "Çevrimdışı demo · yerel E5"),
    "test": ("Offline demo · test encoder", "Çevrimdışı demo · test kodlayıcı"),
    "demo_notice": (
        "Demo uses synthetic jobs and a local E5 model.",
        "Demo, sentetik ilanları ve yerel E5 modelini kullanır.",
    ),
    "test_notice": (
        "Synthetic jobs and deterministic test vectors. Scores illustrate the workflow.",
        "Sentetik ilanlar ve test vektörleri kullanılır. Puanlar iş akışını örnekler.",
    ),
    "clear": ("Clear candidate data", "Aday verilerini temizle"),
    "no_resume": ("No resume added", "CV eklenmedi"),
    "replace_resume": ("Choose another document", "Başka bir belge seç"),
    "uploaded": ("Ready to analyze", "Analize hazır"),
    "review": ("Profile ready for review", "Profil incelemeye hazır"),
    "prepared": ("Preferences confirmed", "Tercihler onaylandı"),
    "working": ("Preparing recommendations", "Öneriler hazırlanıyor"),
    "empty": ("Review the latest result", "Son sonucu incele"),
    "expired": ("Snapshot expired", "Sonucun güncellik süresi doldu"),
    "start": ("Analyze a resume", "CV analizine başla"),
    "try_demo": ("Explore offline demo", "Çevrimdışı demoyu aç"),
    "hero": ("Find work that fits your skills.", "Becerilerine uygun işleri keşfet."),
    "intro": (
        "Review the evidence in your resume, select your target roles and explore ranked "
        "remote jobs.",
        "CV’ndeki beceri kanıtlarını incele, hedef rollerini seç ve sıralanmış uzaktan "
        "çalışma ilanlarını keşfet.",
    ),
    "route": ("Your matching workflow", "Eşleşme sürecin"),
    "parse": ("Read your resume", "CV’ni analiz et"),
    "parse_body": (
        "Upload an English or Turkish PDF or DOCX. Review detected skills and their context.",
        "Türkçe veya İngilizce PDF ya da DOCX yükle. Bulunan becerileri bağlamlarıyla incele.",
    ),
    "choose": ("Set your direction", "Tercihlerini belirle"),
    "choose_body": (
        "Confirm your skills, select roles and set geographic or employment constraints.",
        "Becerilerini onayla, rolleri seç ve konum ya da çalışma türü koşullarını belirle.",
    ),
    "examine": ("Inspect each match", "Her eşleşmeyi incele"),
    "examine_body": (
        "Compare relative scores, assessed requirements and the last availability check.",
        "Göreli puanları, değerlendirilen şartları ve son açık ilan kontrolünü karşılaştır.",
    ),
    "private": ("Your candidate session", "Aday oturumun"),
    "privacy": (
        "Processing takes place on the application host. Candidate data stays in session "
        "memory and is not sent to Jobicy. Refreshing or disconnecting may reset this "
        "session.",
        "İşlem uygulamanın çalıştığı sunucuda gerçekleşir. Aday verileri oturum "
        "belleğinde tutulur ve Jobicy’ye gönderilmez. Yenileme veya bağlantının "
        "kesilmesi oturumu sıfırlayabilir.",
    ),
    "scope": ("Available jobs", "İlan kapsamı"),
    "scope_body": (
        "Jobicy remote listings from the Türkiye, Anywhere and EMEA engineering feeds. A "
        "recent active observation and your hard filters determine the eligible pool.",
        "Jobicy’nin Türkiye, Anywhere ve EMEA mühendislik akışlarındaki uzaktan çalışma "
        "ilanları kullanılır. Havuzu son açık ilan gözlemi ve kesin filtrelerin belirler.",
    ),
    "upload": ("Choose a PDF or DOCX", "PDF veya DOCX seç"),
    "upload_too_large": (
        "The file exceeds the {mb} MiB application limit.",
        "Dosya, uygulamanın {mb} MiB sınırını aşıyor.",
    ),
    "limit": (
        "One English or Turkish resume, up to {mb} MiB.",
        "Türkçe veya İngilizce tek bir CV, en fazla {mb} MiB.",
    ),
    "sample": ("Use a synthetic resume", "Sentetik CV kullan"),
    "selected": ("Selected document", "Seçilen belge"),
    "analyze": ("Analyze resume", "CV’yi analiz et"),
    "analyzing": (
        "Reading the document and extracting skill evidence…",
        "Belge okunuyor ve beceri kanıtları çıkarılıyor…",
    ),
    "ready": (
        "Analysis complete. Review the detected skills before choosing roles.",
        "Analiz tamamlandı. Rol seçiminden önce tespit edilen becerileri incele.",
    ),
    "invalid_resume": (
        "This document could not be read. Upload a valid, unencrypted PDF or DOCX.",
        "Belge okunamadı. Geçerli, şifresiz bir PDF veya DOCX yükle.",
    ),
    "insufficient_resume_text": (
        "The document has insufficient readable text. Upload a text-based PDF or DOCX.",
        "Belgede yeterli okunabilir metin yok. Metin içeren bir PDF veya DOCX yükle.",
    ),
    "need_resume": ("Analyze a resume to unlock this step.", "Bu adım için önce bir CV analiz et."),
    "need_prefs": (
        "Confirm a role and your job preferences to generate matches.",
        "Eşleşmeleri oluşturmak için bir rol seç ve iş tercihlerini onayla.",
    ),
    "detected": ("Detected skills", "Tespit edilen beceriler"),
    "accepted": ("Accept detected skills", "Tespit edilen becerileri kabul et"),
    "excluded": ("Exclude skills", "Becerileri hariç tut"),
    "additional": ("Confirm additional skills", "Başka becerileri onayla"),
    "skill_hint": (
        "Acceptance and exclusion are separate decisions. An unselected skill keeps its "
        "observed evidence state.",
        "Kabul ve hariç tutma ayrı kararlardır. Seçilmemiş becerinin gözlenen kanıt "
        "durumu korunur.",
    ),
    "mentions": ("Evidence in the document", "Belgedeki kanıtlar"),
    "positive": ("Positive mention", "Olumlu ifade"),
    "negated": ("Negated mention", "Olumsuz ifade"),
    "learning": ("Learning", "Öğrenme aşamasında"),
    "ambiguous": ("Ambiguous", "Belirsiz"),
    "suggested": ("Suggested roles", "Önerilen roller"),
    "no_suggestion": (
        "No catalog role was suggested. You can still select a role.",
        "Katalogdan bir rol önerilemedi. Kendin bir rol seçebilirsin.",
    ),
    "roles": ("Target roles", "Hedef roller"),
    "years": ("Years of experience (optional)", "Deneyim yılı (isteğe bağlı)"),
    "country": ("Country or geographic preference", "Ülke veya coğrafi tercih"),
    "city": ("City (optional)", "Şehir (isteğe bağlı)"),
    "remote": ("Remote only", "Yalnızca uzaktan"),
    "employment": ("Employment types", "İstihdam türleri"),
    "age": (
        "Maximum publication age in days (optional)",
        "İlan yaşı üst sınırı, gün (isteğe bağlı)",
    ),
    "top_k": ("Number of recommendations", "Öneri sayısı"),
    "explanation_language": ("Explanation language", "Açıklama dili"),
    "refresh": ("Authorize Jobicy refresh if due", "Süresi geldiyse Jobicy eşitlemesine izin ver"),
    "local_note": (
        "Local-only by default. Enabling refresh authorizes a bounded sync only when you "
        "generate matches and the provider permits it.",
        "Varsayılan olarak yerel ilanlar kullanılır. Eşitleme izni yalnızca öneri "
        "istediğinde ve sağlayıcı izin verdiğinde sınırlı bir güncelleme başlatır.",
    ),
    "save": ("Confirm preferences", "Tercihleri onayla"),
    "role_needed": ("Select at least one target role.", "En az bir hedef rol seç."),
    "skill_conflict": (
        "Remove overlapping skills from acceptance or exclusion.",
        "Aynı beceriyi hem onaylı hem hariç tutulan listede bırakma.",
    ),
    "invalid_preferences": (
        "Review roles, skills and filter values.",
        "Rol, beceri ve filtre değerlerini gözden geçir.",
    ),
    "generate": ("Generate matches", "Eşleşmeleri oluştur"),
    "wait": (
        "Preparing local resources and ranking eligible jobs. Initial model loading may "
        "take longer.",
        "Yerel kaynaklar hazırlanıyor ve uygun ilanlar sıralanıyor. İlk model yüklemesi "
        "daha uzun sürebilir.",
    ),
    "no_result": (
        "Generate matches to see evidence from the returned jobs.",
        "Dönen ilanların kanıtlarını görmek için eşleşmeleri oluştur.",
    ),
    "historical": (
        "The saved ranking is no longer current. Generate matches again to check the "
        "eligible pool.",
        "Kayıtlı sıralama güncel değil. Uygun havuzu kontrol etmek için eşleşmeleri "
        "yeniden oluştur.",
    ),
    "snapshot": ("Ranking generated", "Sıralama zamanı"),
    "score": ("Relative ranking score", "Göreli sıralama puanı"),
    "weight": ("Available component weight", "Kullanılabilir bileşen ağırlığı"),
    "details": ("Match details", "Eşleşme ayrıntıları"),
    "original": ("View original listing", "Özgün ilanı aç"),
    "unknown_value": ("Not assessable", "Değerlendirilemedi"),
    "checked": ("Last verified active", "Açık olduğu son kontrol"),
    "published": ("Published", "Yayın tarihi"),
    "geo": ("Geographic evidence", "Coğrafi kanıt"),
    "relative_note": (
        "The score orders this pool. It does not estimate the probability of hiring or "
        "qualification.",
        "Puan bu havuzdaki sırayı gösterir. İşe alınma veya yeterlilik olasılığını ölçmez.",
    ),
    "retrieval_only": (
        "Only textual relevance supports this rank. Qualification compatibility could "
        "not be established.",
        "Sırayı yalnızca metinsel benzerlik destekliyor. Mesleki yeterlilik uyumu belirlenemedi.",
    ),
    "positive_observed": ("Positive requirement evidence", "Olumlu gereksinim kanıtı"),
    "insufficient_positive_evidence": ("Insufficient positive evidence", "Olumlu kanıt yetersiz"),
    "not_assessable": ("Requirements not assessable", "Şartlar değerlendirilemedi"),
    "ordering_policy": ("Ordering policy", "Sıralama politikası"),
    "ordering_policy_legacy": ("Legacy (default)", "Legacy (varsayılan)"),
    "ordering_policy_evidence_aware": (
        "Evidence-aware shrinkage (experimental)",
        "Kanıt duyarlı düzeltme (deneysel)",
    ),
    "ordering_policy_coverage_adjusted": (
        "Coverage-adjusted (experimental)",
        "Kapsam uyarlı (deneysel)",
    ),
    "ordering_policy_evidence_grouped": (
        "Evidence-grouped (experimental)",
        "Kanıt gruplu (deneysel)",
    ),
    "ordering_policy_help": (
        "Legacy preserves the production ordering. Experimental policies adjust or group "
        "ordering when qualification evidence is incomplete without changing the hybrid score.",
        "Legacy üretim sıralamasını korur. Deneysel politikalar, hibrit puanı değiştirmeden "
        "eksik yeterlilik kanıtı durumunda sıralamayı düzenler veya gruplar.",
    ),
    "ordering_score_label": ("Ordering score", "Sıralama politikası puanı"),
    "legacy_rank_label": ("Legacy rank", "Legacy sırası"),
    "ordering_reasons_label": ("Ordering policy reasons", "Sıralama politikası nedenleri"),
    "qualification_tier": ("Qualification evidence level", "Yeterlilik kanıtı düzeyi"),
    "qualification_tier_structured_qualification_evidence": (
        "Structured qualification evidence available",
        "Yapılandırılmış yeterlilik kanıtı mevcut",
    ),
    "qualification_tier_limited_qualification_evidence": (
        "Limited qualification evidence",
        "Sınırlı yeterlilik kanıtı",
    ),
    "qualification_tier_text_and_role_only": (
        "Text and role relevance only",
        "Yalnızca metin ve rol uyumu",
    ),
    "qualification_tier_retrieval_only": (
        "Textual retrieval evidence only",
        "Yalnızca metinsel getirim kanıtı",
    ),
    "qualification_tier_unscorable": (
        "Unscorable recommendation",
        "Puanlanamayan öneri",
    ),
    "experience_shortfall_label": (
        "Explicit experience shortfall below stated minimum.",
        "Bildirilen deneyim belirtilen asgari sürenin altında.",
    ),
    "experience_unassessable_label": (
        "Experience requirement not assessable.",
        "Deneyim şartı değerlendirilemedi.",
    ),
    "required_skills_unsupported_label": (
        "Required skills without supporting candidate evidence.",
        "Aday profilinde destekleyici kanıt bulunmayan zorunlu beceriler var.",
    ),
    "lexical": ("TF-IDF lexical relevance", "TF-IDF sözcüksel benzerliği"),
    "semantic": ("E5 semantic similarity", "E5 semantik benzerliği"),
    "retrieval": ("Retrieval fusion", "Getirim birleşimi"),
    "skills": ("Skills", "Beceriler"),
    "experience": ("Experience", "Deneyim"),
    "role": ("Role", "Rol"),
    "minimum": ("Recognized minimum years", "Belirlenen asgari yıl"),
    "requirement_experience_mandatory": (
        "Mandatory experience", "Zorunlu deneyim",
    ),
    "requirement_experience_preferred": (
        "Preferred experience", "Tercih edilen deneyim",
    ),
    "requirement_experience_not_required": (
        "No experience required", "Deneyim şartı yok",
    ),
    "requirement_experience_uncertain": (
        "Uncertain experience requirement", "Belirsiz deneyim şartı",
    ),
    "requirement_experience_specific": (
        "Technology experience", "Teknolojiye özgü deneyim",
    ),
    "requirement_tenure_unknown": (
        "Technology-specific experience could not be assessed from the candidate profile.",
        "Aday profilinden teknolojiye özgü deneyim süresi değerlendirilemedi.",
    ),
    "uncertain_skill_evidence": ("Uncertain skill evidence", "Belirsiz beceri kanıtı"),
    "experience_up_to": ("Up to {value}", "En fazla {value}"),
    "month_one": ("month", "ay"),
    "month_many": ("months", "ay"),
    "CONTRADICTORY_EXPERIENCE": (
        "Experience evidence in the listing is conflicting.",
        "İlandaki deneyim kanıtları çelişkili.",
    ),
    "CONTRADICTORY_REQUIREMENTS": (
        "Skill requirement evidence in the listing is conflicting.",
        "İlandaki beceri gereksinimi kanıtları çelişkili.",
    ),
    "quality": ("Description coverage", "Açıklama kapsamı"),
    "matched_required": ("Matched required skills", "Eşleşen zorunlu beceriler"),
    "matched_preferred": ("Matched preferred skills", "Eşleşen tercih edilen beceriler"),
    "missing_required": ("Required skills without evidence", "Kanıt bulunamayan zorunlu beceriler"),
    "missing_preferred": (
        "Preferred skills without evidence",
        "Kanıt bulunamayan tercih edilen beceriler",
    ),
    "explanation": ("Service explanation", "Servis açıklaması"),
    "codes": ("Reason and warning codes", "Neden ve uyarı kodları"),
    "pool": ("Ranking pool", "Sıralama havuzu"),
    "stored": ("Stored jobs", "Kayıtlı ilan"),
    "fresh_active": ("Recently verified active", "Güncel açık ilan"),
    "compatible": ("Geographically compatible", "Coğrafi uyumlu"),
    "incompatible": ("Geographically incompatible", "Coğrafi uyumsuz"),
    "unknown": ("Unverified", "Doğrulanamadı"),
    "eligible": ("Eligible jobs", "Uygun ilan"),
    "ranked": ("Jobs ranked", "Sıralanan ilan"),
    "omitted": ("Omitted by budget", "Bütçe dışında kalan"),
    "returned": ("Returned jobs", "Dönen ilan"),
    "truncated": (
        "The ranking covers only the selected part of the eligible pool.",
        "Sıralama uygun havuzun yalnızca seçilen kısmını kapsıyor.",
    ),
    "coverage": (
        "Skill requirements could be assessed for {n} of {total} returned jobs. Counts "
        "below refer to these jobs only.",
        "Dönen {total} ilanın {n} tanesinde beceri şartları değerlendirilebildi. "
        "Aşağıdaki sayılar yalnızca bu ilanlara aittir.",
    ),
    "no_assessment": (
        "No assessable skill requirements were found in these results.",
        "Bu sonuçlarda değerlendirilebilir beceri şartı bulunamadı.",
    ),
    "none_observed": ("No observations in this group.", "Bu grupta gözlem yok."),
    "closed": ("Closed", "Kapalı"),
    "stale": ("Expired observation", "Süresi dolmuş gözlem"),
    "unchecked": ("Never checked", "Kontrol edilmedi"),
    "latest_sync": ("Latest sync outcome", "Son eşitleme sonucu"),
    "attempted": ("Last attempt", "Son deneme"),
    "successful": ("Last successful sync", "Son başarılı eşitleme"),
    "next_allowed": ("Next allowed sync", "Sonraki izinli eşitleme"),
    "cache": ("Stored job vectors", "Kayıtlı ilan vektörleri"),
    "resources": ("Local AI resources", "Yerel model kaynakları"),
    "permission": ("Jobicy display permission", "Jobicy gösterim izni"),
    "allowed": ("Allowed", "İzinli"),
    "disabled": ("Disabled", "Devre dışı"),
    "unavailable": ("Unavailable", "Bilgi yok"),
    "installed": ("Local model files present", "Yerel model dosyaları mevcut"),
    "yes": ("Yes", "Evet"),
    "no": ("No", "Hayır"),
    "loaded": ("Initialized", "Başlatıldı"),
    "idle": ("Not initialized", "Başlatılmadı"),
    "diagnostics": ("Latest request diagnostics", "Son istek tanı bilgileri"),
    "seconds": ("Service runtime (s)", "Servis süresi (sn)"),
    "hits": ("Job vector cache hits", "Vektör önbellek isabeti"),
    "misses": ("Job vector cache misses", "Önbellekte bulunmayan vektör"),
    "attempts": ("Provider transport attempts", "Sağlayıcı istek denemesi"),
    "e5_initializations": ("E5 initializations", "E5 başlatma sayısı"),
    "tfidf_initializations": ("TF-IDF initializations", "TF-IDF başlatma sayısı"),
    "storage_unavailable": (
        "Local storage is unavailable. Check setup and initialize the job database.",
        "Yerel depoya erişilemedi. Kurulumu denetle ve ilan veritabanını hazırla.",
    ),
    "init": ("Initialize local job storage", "Yerel ilan deposunu hazırla"),
    "model_unavailable": (
        "The approved model is unavailable. Check the local model setup in docs/SETUP.md.",
        "Onaylı modele erişilemedi. docs/SETUP.md içindeki yerel model kurulumunu kontrol et.",
    ),
    "pool_changed": (
        "The pool changed during ranking. Generate a new ranking.",
        "Sıralama sırasında havuz değişti. Yeni bir sıralama oluştur.",
    ),
    "empty_local_pool": (
        "The local pool is empty. You may authorize a refresh if due.",
        "Yerel havuz boş. Süresi gelen eşitlemeye izin verebilirsin.",
    ),
    "no_fresh_active_jobs": (
        "No fresh active observations. Check the next allowed sync time.",
        "Güncel açık ilan gözlemi yok. Sonraki eşitleme zamanını kontrol et.",
    ),
    "no_geographically_eligible_jobs": (
        "No verified geographic matches. Review the geographic filters.",
        "Coğrafi uyumu doğrulanmış ilan yok. Konum filtrelerini gözden geçir.",
    ),
    "no_jobs_matching_filters": (
        "No verified jobs meet these filters. Review your preferences.",
        "Bu filtrelere uyan doğrulanmış ilan yok. Tercihlerini gözden geçir.",
    ),
    "internal_error": (
        "This operation could not be completed. Check System status and retry.",
        "İşlem tamamlanamadı. Sistem durumunu kontrol edip yeniden dene.",
    ),
    "partial_success": (
        "The provider reported a problem. The results use verified local records.",
        "Sağlayıcı sorun bildirdi. Sonuçlar doğrulanmış yerel kayıtlardan oluşturuldu.",
    ),
    "deferred": (
        "Refresh deferred until the permitted time.",
        "Eşitleme izin verilen zamana ertelendi.",
    ),
    "already_running": ("Another sync is already running.", "Başka bir eşitleme sürüyor."),
    "failed": (
        "Provider unavailable. Check local freshness and retry when permitted.",
        "Sağlayıcıya erişilemedi. Yerel güncelliği kontrol edip izin verilen zamanda yeniden dene.",
    ),
    "rate_limited": ("Provider rate limit reached.", "Sağlayıcı istek sınırına ulaşıldı."),
    "method_parse": (
        "PDF and DOCX text is normalized. Taxonomy rules distinguish observed, learning, "
        "negated and ambiguous mentions. You control acceptance and exclusion.",
        "PDF ve DOCX metni normalleştirilir. Taksonomi kuralları olumlu, öğrenilen, "
        "olumsuz ve belirsiz ifadeleri ayırır. Kabul ve hariç tutma kararları sana "
        "aittir.",
    ),
    "method_models": (
        "TF-IDF uses cosine similarity and an approved training corpus. The pretrained "
        "multilingual E5 model produces 384-dimensional vectors locally, using query "
        "representations for candidates and passage representations for jobs.",
        "TF-IDF onaylı eğitim korpusu ve kosinüs benzerliği kullanır. Önceden eğitilmiş "
        "çok dilli E5, adayları sorgu ve ilanları pasaj olarak yerelde 384 boyutlu "
        "vektörlere dönüştürür.",
    ),
    "method_rank": (
        "Weighted reciprocal rank fusion combines lexical and semantic retrieval. The "
        "hybrid score uses the available components and renormalizes their weights.",
        "Ağırlıklı karşılıklı sıra birleşimi sözcüksel ve semantik getirimi birleştirir. "
        "Hibrit puan mevcut bileşenleri kullanır ve ağırlıklarını yeniden normalleştirir.",
    ),
    "method_limits": (
        "SQLite stores permitted public jobs and job vectors. Geography can be "
        "uncertain, and the interpreter may miss role titles or requirements. "
        "Only fresh, eligible observations enter the ranking and skill gap summary.",
        "SQLite izinli herkese açık ilanları ve ilan vektörlerini saklar. Coğrafi kapsam "
        "belirsiz olabilir. Sıralama ve beceri açığı özeti güncel ve uygun ilanları kullanır.",
    ),
    "full_time": ("Full time", "Tam zamanlı"),
    "part_time": ("Part time", "Yarı zamanlı"),
    "contract": ("Contract", "Sözleşmeli"),
    "internship": ("Internship", "Staj"),
    "remote_mode": ("Remote", "Uzaktan"),
    "job_interpretation_cache": ("Job interpretation cache", "İlan yorumlama önbelleği"),
    "interp_hits": ("Job interpretation cache hits", "Yorumlama önbelleği isabeti"),
    "interp_misses": ("Job interpretation cache misses", "Önbellekte bulunmayan yorumlama"),
    "interp_calls": ("Actual job interpretations", "Gerçek ilan yorumlama çağrısı"),
    "interp_seconds": ("Job interpretation seconds", "İlan yorumlama süresi"),
    "interp_entries": (
        "Shared cached interpretations (read-time)",
        "Paylaşımlı yorumlama önbelleği kaydı (okuma anı)",
    ),
    "interp_payload": (
        "Interpretation cache payload (bytes)",
        "Yorumlama önbelleği boyutu (bayt)",
    ),
    "interp_evictions": ("Interpretation cache evictions", "Yorumlama önbelleği tahliyesi"),
    "full": ("Full description", "Tam açıklama"),
    "snippet": ("Partial description", "Kısmi açıklama"),
    "missing": ("Missing description", "Açıklama yok"),
}


def translate(language: str, key: str, **values) -> str:
    return TEXT[key][language == "tr"].format(**values)


def translator(language: str):
    return partial(translate, language)
