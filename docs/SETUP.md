# Local installation and operations

Use a trusted checkout containing the final hardening changes. The normal application needs the repository configuration and synthetic lexical training fixture. Private evaluation inputs are required only for owner-side historical verification. Use a new Python 3.11 venv for each configuration. All commands below run from the checkout root.

## Choose an environment

On Windows run `py -3.11 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`. On Linux run `python3.11 -m venv .venv` and `. .venv/bin/activate`. For the real model use a separate directory, for example .venv-cpu outside the checkout. Confirm the selected interpreter with `python -V` and `python -m pip --version`. Bootstrap each new environment:

```text
python -m pip install --index-url https://pypi.org/simple pip==26.3 setuptools==84.2.1 wheel
```

| Purpose | Install and verify |
|---|---|
| Core Overview and document analysis | `python -m pip install -e .`, then `python -m pip check`. Start Streamlit below. Overview needs neither provider synchronization nor model files. |
| Lightweight development, synthetic reporting and rehearsals | `python -m pip install -c constraints/lexical.txt -e ".[dev,baseline,evaluation]"`. Run pip check, Ruff and the guarded suite. Use the test encoder for model-free demo results. |
| Approved CPU recommendations | In the separate CPU venv run the four setup commands below. The approved Python patch on the demonstration machine was 3.11.9. Linux 3.11.18 has separate 16-F evidence. |
| Historical verification | Use the restored historical interpreter, detached source and owner-controlled inputs. The current venv is for the application. |

```text
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
python -m pip install -c constraints/windows-cpu-py311.txt -e ".[baseline,embeddings]"
python -m pip check
python scripts/download_embedding_model.py
```

Acquisition requires explicit network access to the reviewed public model revision. With approved assets available, run `python scripts/smoke_embedding_model.py`. The loader verifies the local files at startup. Run `python -m streamlit run app.py --server.address 127.0.0.1` and open the displayed loopback address. Choose the source explicitly. Each offline demo uses temporary job storage and mocked discovery.

```text
python scripts/check_recommendations.py --demo --verify-equivalence
python scripts/check_recommendations.py --demo --real-model --verify-equivalence --language en
python scripts/check_recommendations.py --demo --real-model --verify-equivalence --language tr
```

The first command works in the lightweight environment. The latter two require the real model. The approved lexical fallback prepares TF-IDF from the fixed training-only fixture and verifies its identity. It never needs a private candidate. These constraints pin identity-sensitive components. Fully resolved versions differ by platform. [Version inventory](FINAL_DEPENDENCY_SECURITY.md) · [Validated installation matrix](FINAL_REPRODUCIBILITY_CI.md)

## Testing and historical verification

In the lightweight venv run `python -m pip check`, `python -m ruff check .`, `python -m scripts.run_offline_tests --collect-only -q`, `python -m scripts.run_offline_tests -q` and `python scripts/evaluate_exploratory.py self-test`. The last command runs synthetic tests. To authenticate existing historical results use the four preserved verification commands. For relocated inputs, run the active wrapper with explicit trusted paths:

```powershell
& $historicalPython -I -B scripts/verify_restored_result.py --checkout $historicalCheckout --package $restoredInputs --result $restoredResult
```

The variables identify owner-supplied resources. Keep them outside public configuration. [Recovery procedure](HISTORICAL_REPRODUCIBILITY.md)

## Troubleshooting

| Symptom | Operator action |
|---|---|
| Missing imports or wrong library versions | Verify the active interpreter, reinstall the appropriate declared extras and constraints in a fresh environment, and run pip check. Preserve the historical venv. |
| Local E5 unavailable | Check the approved dependency versions, run explicit acquisition for the pinned revision, then run the smoke test. Use the lightweight test encoder for rehearsal while repairing the real environment. |
| Invalid TF-IDF artifact or training corpus | Restore the approved artifact or the original public training fixture and numerical versions. Rerun the isolated demo and check its model identity. |
| Storage cannot initialize | Check that the selected local directory is writable and the schema is compatible. Try the isolated temporary demo. Back up operator data before maintenance. |
| Port occupied | Add `--server.port 8502` or another unused local port, keeping `--server.address 127.0.0.1`. |
| Invalid, oversized or scanned upload | Use a supported text-bearing PDF/DOCX within the displayed limit. Re-export a searchable copy or provide DOCX. |
| No jobs or stale results | Inspect filters, geographic eligibility, authorization and last status observation. Reconfirm and regenerate when a fresh pool is available. |
| Provider unavailable | Inspect System status and retry after the configured interval. Local eligibility and permission checks still apply. Use the synthetic source for an offline presentation. |

## Earlier setup records

### Original setup record

Python 3.11 ile temiz kurulum, onaylı CPU sürümleri, çevrimdışı testler ve tarihsel sonuç doğrulaması için [16-F kurulum rehberini](FINAL_REPRODUCIBILITY_CI.md) kullanın.


## Task 14 arayüzünü çalıştırma

Depo kökünde Python 3.11 sanal ortamını kullanın. `.[dev,baseline]` kurulumu test kodlayıcılı demo için yeterlidir. Gerçek E5 kullanımı `.[dev,baseline,embeddings]` ve onaylı yerel model dosyalarını gerektirir.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Tarayıcıdan `http://127.0.0.1:8501` adresini açın. [Adım adım arayüz kontrolü](STREAMLIT_UI.md) · [Onaylı modeli hazırlama](../README.md)

## Görev 01 — Proje kurulumu

Tarih: 17 Kasım 2026. Dal: `chore/project-setup`.
Mevcut dal başlangıçta `main` ile aynı commit üzerindeydi.

## Yapılanlar

Python 3.11 paket yapısı, Streamlit başlangıç sayfası, ortam ayarları,
bağımlılık grupları, pytest, Ruff ve GitHub Actions CI hazırlandı.
Kaynak koduna yorum satırı eklenmedi.

## Değişen dosyalar

`app.py`, `pyproject.toml`, `.python-version`, `.env.example`, `.gitignore`,
`.gitattributes`, `.streamlit/config.toml`, `README.md`, `src/careermatch/`,
`tests/`, `configs/`, `scripts/README.md`, `data/`, `docs/`,
`.github/workflows/ci.yml`.

## Doğrulama

Yerel ortam: Python 3.11.9, Windows, Streamlit 1.67.0, pytest 9.2.0, Ruff 0.17.5.

Kurulum: `py -3.11 -m venv .venv` ve `python -m pip install -e ".[dev]"` başarıyla çalıştırıldı.

Komut: `python -m pytest -q`; çıkış kodu: 0.

```text
.......                                                                  [100%]
7 passed in 2.02s
```

Komut: `python -m ruff check .`; çıkış kodu: 0.

```text
All checks passed!
```

Komut: `python -m pip check`; çıkış kodu: 0.

```text
No broken requirements found.
```

Sunucu kontrolü: Streamlit health endpoint HTTP 200 (ok), root page HTTP 200.

9 Python dosyasında AST ve token kontrolü yapıldı; yorum satırı bulunmadı. İki TOML dosyası ayrıştırıldı. Git dışlama kuralları ve `git diff --check` başarılı. `.env.example` paylaşılabilir durumda.

Tarayıcıda elle etkileşim kontrolü yapılmadı. AppTest başlangıç sayfasını API anahtarı olmadan çalıştırdı; HTTP kontrolü ayrıca gerçek yerel sunucuyu başlatıp durdurdu.

Resmî referanslar: [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest), [setup-python](https://github.com/actions/setup-python/tree/v7), [checkout](https://github.com/actions/checkout/tree/v7).

## Açık işler

GitHub üzerindeki CI bu oturumda çalıştırılmadı. CV parsing, dataset denetimi,
sağlayıcılar ve sıralama henüz uygulanmadı. Ham veri, gerçek CV, model ve API
anahtarı kullanılmadı. Bağımlılıklar sürüm aralıklarıyla tanımlıdır; lock dosyası yoktur.

## İnceleme bilgileri

Önerilen PR başlığı: `chore: set up Python project, Streamlit and CI`.

Önerilen commit: `chore: bootstrap CareerMatch AI project`.

Bu çalışma commit, push veya merge yapmaz. Sonraki bağımlı adım Görev 02:
veri seti denetimi ve lisans kontrolüdür; ayrıca talep edilmeden başlatılmaz.

## Task 10 sağlayıcı doğrulaması

Mevcut temel `httpx` bağımlılığı kullanılır. Standart `.[dev,baseline]` ortamında `python scripts/check_job_providers.py` kataloğu çevrimdışı kontrol eder. Canlı doğrulama, kullanım izinleri belgelenmiş bir panoyu ve açık `--live` bayrağını gerektirir. Varsayılan katalog kapalı dört pano içerir. [Kullanım ve sınırlar](PUBLIC_JOB_PROVIDERS.md)

Python 3.11.9 ile `python -m pytest -q` 26,09 saniyede 1.037 testi geçti. Bunların 102'si Task 10 kapsamındadır. `python -m ruff check .` ve `python -m pip check` geçti.

## Task 11 doğrulaması

`python scripts/check_jobicy.py` ayarları ağsız doğrular. Ücretsiz API için anahtar gerekmez. Canlı veri ve yerel E5 doğrulaması için `python scripts/smoke_jobicy_matching.py --live --preset turkey-tech --check-count 20` kullanıldı. Mevcut onaylı model ve `embeddings` paketi gerekir. [Ayrıntılar](JOBICY_INTEGRATION.md)

Python 3.11.9 ile `python -m pytest -q` 27,20 saniyede 1.103 testi geçti. Bunun 1.037’si önceki, 66’sı yeni testtir. `python -m ruff check .` ve `python -m pip check` başarılı.

## Task 12 yerel depolama

`configs/storage.json` içindeki `target_seconds`, `minimum_seconds`, `active_ttl_seconds` ve `max_status_batches` varsayılanları sırasıyla 14.400, 3.600, 21.600 saniye ve 3 pakettir. Her durum paketi en fazla 100 kimlik içerir ve akışla aynı istek bütçesini kullanır. Mevcut dosyadaki sonraki izinli zamanı `python scripts/check_storage.py --stats` ile görebilirsiniz. Ayar değişikliği kayıtlı bekleme süresini korur.

Python 3.11 ve mevcut `.[dev,baseline]` ortamında `python scripts/check_storage.py --init` ile yapılandırılmış dosyayı oluşturun. `python scripts/sync_jobs.py --dry-run` ağ kullanmadan kapsamı ve zaman durumunu gösterir. İzinli zamanda `python scripts/sync_jobs.py --live --preset turkey-tech` senkronizasyonu başlatır. `python scripts/check_storage.py --integrity-check` dosyayı denetler. Gerçek model doğrulaması ayrıca mevcut `embeddings` bağımlılıkları ve onaylı yerel ağırlıkları kullanır. [Komutlar ve bakım](JOB_STORAGE.md) · [E5 doğrulaması](EMBEDDING_CACHE.md)

26 Kasım 2026 yerel doğrulamasında Python 3.11.9 ile `python -m pytest -q` 29,44 saniyede 1.144 testi geçti. Önceki 1.105 teste 39 depolama testi eklendi. Dış bağlantıları süreç düzeyinde engelleyen ikinci koşu aynı 1.144 testi geçti ve sıfır dış ağ girişimi kaydetti. `python -m ruff check .`, `python -m pip check` ve `git diff --check` başarılıydı.

Commit öncesi güncellik incelemesinde önceki 1.144 test ve 11 yeni regresyon geçti. Tam koşu 1.155 testi 43,06 saniyede tamamladı. Dış bağlantıları engelleyen ikinci koşuda 1.155 test geçti ve sıfır dış ağ girişimi kaydedildi. Bu inceleme gerçek Jobicy isteği kullanmadı.

## Task 13

İlk kurulumda `RecommendationService.initialize_storage()` çağrısı şemayı hazırlar. `python scripts/check_recommendations.py --demo` geçici bir depoyla çalışır. Yerel E5 kuruluysa `--demo --real-model --language tr` Türkçe DOCX gösterimini çalıştırır. `--local --top-k 10` mevcut izinli depoyu okur. `--live-if-due --preset turkey-tech` için kullanıcıdan açık eşitleme seçimi alınır. [Komutlar ve doğrulama](RECOMMENDATION_SERVICE.md)
