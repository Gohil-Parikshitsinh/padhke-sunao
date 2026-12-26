# Padhke Sunao (પઢકે સુનાઓ / पढ़के सुनाओ)

**Photograph an official paper, hear what it says in Gujarati or Hindi, and never hear a guessed value.**

Entry for the *BharatGen Patram Innovision Hackathon*, **Track 3: Zero silent errors**.

A person who cannot read (elderly people, farmers, daily-wage workers) takes a photo of an electricity bill, a bank
letter, a government scheme notice or a legal notice. **Patram 1.5** (BharatGen's 7.8B open document vision-language
model) reads it. **Sooktam-2** (BharatGen TTS) speaks a short summary: what it is, who sent it, the amount, the last
date, what to do. Any field we are not sure about is marked **UNCLEAR**, and the voice says that part could not be
read and should be checked. A user who cannot read cannot catch a wrong answer, so abstaining is the product.

Write-up: [docs/writeup.md](docs/writeup.md) (filled version: `docs/writeup_final.md`) | Video script: [docs/video_script.md](docs/video_script.md)

## 60-second quickstart (demo app, no GPU)
```bash
git clone https://github.com/Gohil-Parikshitsinh/padhke-sunao && cd padhke-sunao
pip install -r requirements.txt
python -m app.demo --results data/kaggle_results          # real Patram results (replayed from cache)
# before the real results exist, use the shipped SAMPLE cache (mock model, clearly labelled):
python -m app.demo --results data/kaggle_results_sample
```
Open http://127.0.0.1:7860, pick a document, see the green READ / amber UNCLEAR fields, read the Gujarati and Hindi
summaries and play the audio.

No browser server? Export one self-contained HTML page (images and audio embedded):
```bash
python -m app.static_demo --results data/kaggle_results --out padhke_demo.html
```
Live mode on a machine with a CUDA GPU: `pip install -r requirements-gpu.txt` then add `--live` to the demo command.

## The three screens
For the selected document, in Gujarati, Hindi or English:
1. **Result**: urgency chip (for example "તાત્કાલિક · 3 દિવસ બાકી"), the spoken summary with its audio, and one card per
   field: green **Read** / **✓ Read twice** (amount and last date confirmed by a second reading) or amber
   **Unclear · not guessed**.
2. **Show someone**: turn the phone to a helper. Only the unclear fields are listed, with the zoomable photo and "The app
   could not read this. It did not guess.", plus what was already read clearly.
3. **Ask a question**: a chat. Tap a suggested question or type one; answers say "✓ Read twice from the paper" when the
   value was confirmed, and never give a value that could not be read.

Urgency is counted from the day the results were produced (`today` in `run_info.json`); override with `--today`.

## Use from an AI agent (MCP)
```bash
python -m app.demo --results data/kaggle_results --mcp        # add --live on a GPU machine for read_document
```
This starts Gradio's built-in MCP server at `http://127.0.0.1:7860/gradio_api/mcp/` (streamable HTTP) with four tools
(`app/mcp_tools.py`, also importable as plain Python functions):

| Tool | Returns |
|---|---|
| `list_documents()` | `[{doc_id, doc_type, urgency, unclear_fields, do_not_act_on}]` |
| `get_document(doc_id, lang="en")` | fields with `status`, `value` (null when unclear), `verified_twice`, `reason`; `summary`, `urgency`, `verified_fields`, `do_not_act_on`, `instruction` |
| `ask(doc_id, question, lang="en")` | `{text, intent, field, status, verified_twice, do_not_act_on, instruction}` |
| `read_document(image_path, lang="en")` | like `get_document` for a new photo; only with `--live`, otherwise `{"error": ...}` |

Every result lists the fields that could not be read in `do_not_act_on`, with their value set to null and an
`instruction` telling the agent not to guess or act on them.

Example client config (Claude Desktop, Cursor and other MCP clients that accept a URL):
```json
{
  "mcpServers": {
    "padhke-sunao": { "url": "http://127.0.0.1:7860/gradio_api/mcp/" }
  }
}
```
Clients that only speak stdio can bridge with `npx mcp-remote http://127.0.0.1:7860/gradio_api/mcp/`.

## Reproduce the results on Kaggle (one run, free GPU)
1. Go to kaggle.com -> **Create -> New Notebook -> File -> Import Notebook**, and upload
   `notebooks/kaggle_batch_run.ipynb` from this repo.
2. Right panel -> **Settings**: **Accelerator = GPU T4 x2**, **Internet = On**.
   Patram 1.5 is gated: on huggingface.co accept the conditions for `bharatgenai/Patram1.5-7B` and
   `bharatgenai/sooktam2`, create a read token, and add it in Kaggle under Add-ons -> Secrets as **`HF_TOKEN`**.
   For audio, Sooktam-2 clones a short reference voice. The notebook downloads one pinned clip per language from
   openly licensed, consented speech data (see [Voice credits](#voice-credits)). Optional: use your own voice instead
   (3-10 s per language reading the sentence in `padhke_sunao/tts.py`, `ref_gu.wav` / `ref_hi.wav`, uploaded as a
   Kaggle dataset, set `REF_VOICE_DIR`).
   If no voice is available, everything else still runs; audio is skipped.
3. In the first code cell check `REPO_URL` (default: this repository) and `REF_VOICE_DIR`. Leave the rest as is.
4. **Run -> Run all.** The notebook installs dependencies, clones the repo, generates the 40-document test set
   (`python -m datagen.generate --out data/testset --seed 7`), loads Patram once (4-bit), reads every document with a
   progress bar, scores with `evaluation.score`, frees the GPU, builds a separate venv for Sooktam-2 (`requirements-tts.txt`:
   it pins transformers 4.41.2, Patram needs 4.57.6) and speaks a 6-document demo subset there, and
   writes `/kaggle/working/padhke_results.zip`. The last cell prints a timing summary.
5. If the session stops, just **Run all** again: finished documents are skipped (results are saved after every document).
6. Download `padhke_results.zip` from the **Output** panel and unzip it into the repo:
   ```bash
   mkdir -p data/kaggle_results && unzip padhke_results.zip -d data/kaggle_results
   python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json --strict   # -> docs/writeup_final.md
   python -m app.demo --results data/kaggle_results
   ```

Re-score the committed outputs without a GPU:
```bash
python -m evaluation.score --results data/kaggle_results/results.jsonl --gt data/testset/ground_truth.jsonl --out /tmp/rescore
```

## Repository map
| Path | What |
|---|---|
| `padhke_sunao/` | Pipeline: Patram client (`patram_client.py`), shared schema (`schema.py`), prompt, parser, checks, summary templates, TTS (`tts.py`), `pipeline.run_document` |
| `datagen/` | Synthetic document generator (clean / mild / destructive damage) |
| `evaluation/` | Scorer: coverage, accuracy when read, silent error rate, unreadable caught |
| `data/testset/` | The 40 synthetic test documents + `ground_truth.jsonl` |
| `data/kaggle_results/` | Raw outputs of the real Patram run: `results.jsonl`, `summaries.json`, `metrics.json`, `report.md`, `per_field.csv`, audio |
| `data/kaggle_results_sample/` | SAMPLE cache built with a mock model so the demo runs anywhere (not real results) |
| `notebooks/` | `kaggle_batch_run.ipynb` (generated by `build_notebook.py`) |
| `app/` | Demo app (`demo.py`: three phone screens, `screens.py`, `docview.py`), agent tools (`mcp_tools.py`), static HTML export (`static_demo.py`), batch helpers used by the notebook (`batch.py`, `tts_worker.py`) |
| `docs/` | Write-up, video script, submission text, `fill_writeup.py` |
| `tests/` | `python -m pytest -q` (no GPU, no network) |

## Voice credits
Sooktam-2 speaks in the voice of a short reference clip. We never use recordings of people who did not consent to
speech synthesis; the notebook (step f0, `padhke_sunao/refvoice.py`) downloads exactly one pinned, sha256-checked clip
per language, resamples it to 24 kHz mono and records these credits in `voice_credits.json` next to the audio.

| Language | Clip | Source | License | Speaker / attribution |
|---|---|---|---|---|
| Hindi | `ref.wav` (10.5 s), transcript from the repo's `test.py` | [bharatgenai/sooktam2](https://huggingface.co/bharatgenai/sooktam2) (Sooktam-2's own sample reference prompt), revision `6e5dd62f` | BharatGen Research License (non-commercial research use) | Reference prompt published by BharatGen with Sooktam-2. "Licensed by BharatGen under the BharatGen Research License." |
| Gujarati | `guf_02898_00398133886.wav` (5.4 s): "તેના મૂળની ગાંઠોની ચટની બનાવીને પણ ભાત સાથે ખવાય છે" | [Crowdsourced high-quality Gujarati multi-speaker speech data set, OpenSLR SLR78](https://www.openslr.org/78/), fetched from the byte-identical Parquet copy [1rsh/gujarati-f-openslr](https://huggingface.co/datasets/1rsh/gujarati-f-openslr) (revision `177b4160`, validation split, row 211) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (license of the original corpus; the copy's "apache-2.0" tag does not change it) | Anonymous volunteer female speaker 02898. Copyright 2018, 2019 Google, Inc. F. He et al., *Open-source Multi-speaker Speech Corpora for Building Gujarati, Kannada, Malayalam, Marathi, Tamil and Telugu Speech Synthesis Systems*, LREC 2020. Changes: resampled 48 kHz to 24 kHz. |

If the Gujarati clip cannot be fetched, the Hindi clip is used for Gujarati as well (cross-lingual voice cloning).
Generated audio is made with Sooktam-2 and is subject to the BharatGen Research License; audio cloned from the
Gujarati clip is a derivative of CC BY-SA 4.0 material and is shared under the same license.

## Data policy
All documents in this repository are **synthetic**: generated by `datagen/` with fictional people, organisations,
account details and amounts. No real bills, letters, notices or personal data (Aadhaar, PAN, bank, medical) are used
anywhere, including the demo and the video. Do not add real documents to this repository.

## Development
```bash
pip install -r requirements.txt
python -m pytest -q
python notebooks/build_notebook.py        # regenerate the Kaggle notebook after editing it
python -m app.build_sample                # regenerate the SAMPLE cache
```
Team workflow: see [CONTRIBUTING.md](CONTRIBUTING.md).

## License
TBD. Model weights (Patram 1.5, Sooktam-2) are under their own BharatGen licenses.
