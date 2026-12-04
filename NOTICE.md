# Third-party notices

## ParseRx
- Apache License 2.0, Copyright 2023 CodeRx, LLC. https://github.com/coderxio/parserx
- Status: **not vendored.** `src/signa_reader/schema.py` uses a field layout inspired by the ParseRx sig schema. No ParseRx code is copied.
- If you copy any ParseRx code or schema files into this repo: put its `LICENSE` file at `third_party/parserx/LICENSE`, keep its copyright headers, mark modified files as changed, and keep this entry.

## Pharma-safe Index Dataset (UKDW)
- Mendeley Data, Creative Commons Attribution 4.0 (CC BY 4.0).
- Over-the-counter drug data in CSV and JSON, English and Indonesian, collected from three pharmacies in Yogyakarta.
- Status: **not bundled.** Used only as input to `signa-reader tts-names` for TTS pronunciation tests.
- Credit the dataset authors and the Mendeley Data DOI wherever results based on it are published.
- The accompanying journal article is licensed CC BY-NC 4.0. Do not copy its text into this project.

## Roboflow Prescription-OCR
- Creative Commons Attribution 4.0 (CC BY 4.0).
- Status: **not used yet.** Reserved for a future label OCR step. Credit the dataset if it is used.
