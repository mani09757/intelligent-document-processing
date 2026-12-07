# Benchmarks

All scripts run the real code in a temporary workspace (SQLite, temporary FAISS and upload folders). Production data is only read: the real PDFs are copied from `uploads/`.

| Script | Measures |
|---|---|
| `rag_eval.py` | End to end: ingestion time, **answer correctness**, correct refusals, citation pages, latency. Use `--app-root` to evaluate another checkout (used for the before/after comparison). |
| `eval_corpus.py` | The evaluation data: 4 synthetic documents (finance, legal, manual, research), scanned/rotated/mixed variants, and questions for 4 real uploads. Not used to tune the pipeline's rules. |
| `ocr_eval.py` | OCR word recall and seconds per page for several DPI, orientation and preprocessing settings, on noisy, rotated, low-resolution and handwritten pages. |
| `llm_profile.py` | llama.cpp prompt-processing and generation speed by thread count and prompt length, with a fixed prompt. |

**Scoring in `rag_eval.py`:**
- An answer is correct only if it contains every required fact.
- An unanswerable question is correct only if the system declines.
- A citation is correct if a cited page contains the evidence.

**Splits:**
- Dev (used while tuning the prompt and context size): the 4 synthetic documents and the cloud computing notes.
- Held-out: the VMAX guide, the Smart Bank report, the Human Nature book, the scanned variants and the cross-document questions.

Results are written to `benchmarks/results/`.
