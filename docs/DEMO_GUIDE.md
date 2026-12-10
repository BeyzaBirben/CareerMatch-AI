# Six-minute academic demonstration

Use a loopback-only server, the approved CPU environment and **Offline demo · local E5**. This mode generates fictional provider responses and uses a temporary SQLite repository. The deterministic test-encoder mode is useful for rehearsing UI steps without model weights. Keep live storage out of the demonstration. [Operator setup](SETUP.md)

## Prepare the two documents

From the repository root, run this command in the demo environment. It writes only the repository's fictional fixture documents to an ignored directory. Use a fresh directory for a new rehearsal.

```text
python -c "from pathlib import Path; from scripts.recommendation_demo import resume; p=Path('artifacts/demo-inputs'); p.mkdir(parents=True,exist_ok=True); [(p/name).write_bytes(data) for data,name in (resume('en'),resume('tr'))]"
```

For a repeatable scanned-file case, create a blank image-only page or use the exact fixture in the [connected browser driver](../scripts/verify_streamlit_ui.cjs). The driver generates both uploads in memory and includes an invalid replacement and a scan. For an evidence run, use a disposable checkout or a separate copy of the browser harness and its artifacts directory to preserve earlier captures. Its original two-terminal reproduction instructions are in [browser validation](FINAL_BROWSER_TEST_RESULTS.md).

## Presenter sequence

| Time | Action | Observed on the demonstration machine |
|---|---|---|
| 0:00–0:40 | Open Overview, show data boundaries, select **Explore offline demo**. Explain which source and encoder are active. | Loopback-only Chrome session opened without external HTTP requests. |
| 0:40–2:10 | In English, upload the fictional backend PDF and analyze it. Accept Python, FastAPI and SQL. Select Backend Developer, enter two years and Türkiye, confirm preferences and generate. | Three items appeared. In the English case Backend Developer ranked first, followed by Platform Engineer and Editorial Assistant. |
| 2:10–3:00 | Expand the first card. Compare relative score with available weight, look at retrieval and component evidence, then open Skill gap analysis. | Browser values matched the service values. Jobs with limited structured evidence were distinguishable. |
| 3:00–4:15 | Open a separate browser context, choose Türkçe, analyze the fictional DOCX and accept SQL. Select Backend Geliştirici. Demonstrate geographic preferences and confirm the requested count. Generate one job, then change the count to two and reconfirm. | The two Turkish requests returned one and two items with Turkish explanations. The separate TR CLI demo explicitly used Türkiye and remote-only filters. |
| 4:15–5:10 | Show the warning for a scanned or invalid upload, then analyze a valid file. Clear or replace one candidate and revisit the other context. | A scan produced OCR guidance and the subsequent valid English PDF succeeded. Invalid replacement and clearing removed the affected session's results. The other session retained its own results. |
| 5:10–6:00 | Explain why an unchanged job vector can be reused. Show the cache counts from the following command and close the server. | In each language the first request computed three job vectors. Its repeat hit all three with zero job encoder calls. Forced recomputation yielded equivalent items. |

```text
python scripts/check_recommendations.py --demo --real-model --language en --verify-equivalence
python scripts/check_recommendations.py --demo --real-model --language tr --verify-equivalence
```

Inspect `first.cache`, `repeat.cache`, `repeat_equivalent`, `uncached_equivalent` and `first.model_ids`. Each command starts its own isolated database. For the lightweight rehearsal omit `--real-model`. The UI's controlled-clock acceptance harness additionally advanced time seven hours, observed stale results disappear in two connected contexts, and required explicit regeneration. Ordinary wall-clock use need not wait seven hours for this demo.

The two-browser walkthrough, the headless AppTests and the CLI are separate evidence. AppTest checks navigation in both languages. The CLI independently checks model IDs and fresh/repeated/recomputed records. For a live presentation stop Streamlit with Ctrl+C and close the demo contexts. These three jobs demonstrate integration and privacy controls. Ranking quality is evaluated separately. [Observed acceptance](FINAL_DELIVERY_CHECKLIST.md)
