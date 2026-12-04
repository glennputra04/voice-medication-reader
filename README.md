# Signa Reader

An accessibility tool that reads Latin prescription instructions (signa) such as `S 3 dd 1 tab pc` and turns them into structured dosing data. It reads the result aloud in Indonesian and can create reminders.

## Safety design
- **Template-only speech.** Spoken text comes only from fixed Indonesian templates filled with validated schema values (`speech.py`). LLM free text is never spoken.
- **Low-confidence fallback.** If a parse is not accepted, the app says only: *"Maaf, aturan pakai obat ini tidak dapat dibaca dengan yakin. Mohon tanyakan langsung kepada apoteker atau dokter Anda."* No reminders are created.
- **Hybrid parser** (`hybrid.py`):
  1. The rule parser runs first. Its result is accepted only if every token was understood, no token was ambiguous (`od`, `os`, `ad`, `c`), nothing contradicted, and all required fields are set.
  2. Contradictions or out-of-range values cause an immediate fallback. The LLM is not consulted.
  3. Otherwise the LLM is asked. Its output is accepted only if it passes strict schema validation, meets the confidence threshold, agrees with every field the rules found, and grounds each new field in a substring of the input. The route and unit may also be implied by the unit, site, or label form.

## Install
```powershell
pip install -e .            # core, no dependencies
pip install -e ".[tts]"     # + gTTS (online) and pyttsx3 (offline)
```

## Usage
```powershell
signa-reader parse "S 3 dd 1 tab pc" --drug "Amoksisilin 500 mg"
signa-reader speak "3 dd gtt II o.d.s." --form eye_drops --out instruksi.mp3
signa-reader remind "3 dd 1 tab pc" --start 07:00 --ics obat.ics --drug "Amoksisilin"
signa-reader eval data/gold_sample.jsonl --out out/report.json
signa-reader tts-names path\to\pharma_safe_index.csv --column <name column> --limit 50
```
Exit code 2 means the instruction fell back and was not accepted.

## LLM configuration (any OpenAI-compatible API)
```powershell
$env:SIGNA_LLM_MODEL = "gpt-4o-mini"            # or e.g. "llama3.1" for Ollama
$env:SIGNA_LLM_BASE_URL = "https://api.openai.com/v1"   # Ollama: http://localhost:11434/v1
$env:SIGNA_LLM_API_KEY = "..."                   # keep it out of the repo
$env:SIGNA_LLM_CACHE = "llm_cache.json"          # makes evaluation reproducible
```
Without `SIGNA_LLM_MODEL`, the app uses rules only and falls back on anything the rules cannot accept.

## Evaluation (the X% / Y% / N numbers)
`signa-reader eval` compares `rule`, `llm` (LLM-only baseline) and `hybrid` on a JSONL gold set.

- **Critical dosing error:** an accepted parse (one that would be spoken and scheduled) where any of dose, unit, frequency, interval, as-needed, route, or site differs from gold.
- Fallbacks are not errors. They are reported as lost **coverage**, so report both numbers.
- `data/gold_sample.jsonl` holds 12 examples written for development. **None of them are pharmacist-validated.** The CLI warns while any item has `"validated_by": null`.

To get publishable numbers, build a gold set of N real instructions, have a pharmacist confirm each `gold` entry and fill in `validated_by`, then run `eval` with a fixed model and the cache enabled. Report the model name, the threshold, and both critical error rate and coverage. No results have been measured yet.

## Not implemented yet
- OCR of printed labels. Input is currently signa text. The Roboflow Prescription-OCR dataset (CC BY 4.0) is a candidate for this step.
- Instructions like `3 dd 1 tab pagi siang malam` currently fall back, which is safe but loses coverage.

## Licenses and attribution
See [NOTICE.md](NOTICE.md) for ParseRx (Apache-2.0), the Pharma-safe Index Dataset (CC BY 4.0, data only), and Roboflow Prescription-OCR (CC BY 4.0).
