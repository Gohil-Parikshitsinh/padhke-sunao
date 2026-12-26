# HackerEarth submission text (copy-paste)

Fill the `<...>` links before submitting. Numbers in [brackets]: copy from `docs/writeup_final.md` after
running `python docs/fill_writeup.py --metrics data/kaggle_results/metrics.json --strict`.

**Title:** Padhke Sunao

**Tagline (one line):** Photograph an official paper, hear what it says in Gujarati or Hindi - and never hear a guessed value.

**Track:** Track 3 - Zero silent errors

**Short description (about 50 words):**
Padhke Sunao helps people who cannot read understand official papers. Patram 1.5 reads a photo of an electricity bill,
bank letter, scheme notice or legal notice; Sooktam-2 speaks a short summary in Gujarati or Hindi. Any field the system
is not sure about is marked "unclear" and the voice says so, instead of guessing.

**Long description:**
*Problem.* Elderly people, farmers and daily-wage workers receive official papers that ask them to pay something or do
something by a date. If they cannot read, they depend on others. An app that reads aloud could help, but a user who
cannot read cannot catch a wrong answer. A confidently wrong amount or date is dangerous.

*Solution.* Padhke Sunao turns a photo into a short spoken summary: what the paper is, who sent it, the amount, the last
date, what to do and the penalty. Patram 1.5 (BharatGen's open document VLM) is the only reader. Every extracted field
passes format and rule checks; a field that fails is marked UNCLEAR with a reason, and the spoken summary says that part
could not be read and should be checked. Summaries come from templates, so nothing new is invented. Sooktam-2 speaks
them in Gujarati and Hindi.

*Evaluation.* [N_DOCS] synthetic documents (20 clean, 10 mildly damaged, 10 destructively damaged) with exact ground
truth, including which fields were deliberately destroyed. We report coverage, accuracy when read, silent error rate and
how many destroyed fields were caught. Result: silent error rate [SILENT_ERROR_RATE] (vs [BASELINE_SILENT_ERROR_RATE]
without checks), coverage [COVERAGE], destroyed fields marked unclear [UNREADABLE_CAUGHT].

*Reproducibility.* One Kaggle notebook on a free T4 GPU regenerates the data, runs Patram on every document, scores the
results and saves raw outputs and audio. The outputs are committed, so results can be re-scored without a GPU, and a
demo app replays them on any laptop.

*Data policy.* Only synthetic documents with fictional names and organisations. No real personal data.

**Tech stack:** Patram 1.5 (BharatGen, 7.8B document VLM) via Hugging Face transformers + bitsandbytes 4-bit;
Sooktam-2 (BharatGen TTS); Python; Pillow synthetic data generator; Gradio demo app; Kaggle (free T4 GPU).

**Links:**
- Repository: <https://github.com/Gohil-Parikshitsinh/padhke-sunao>
- Video (max 3 min): <VIDEO_LINK>
- Write-up (2 pages): <repo>/docs/writeup_final.md (PDF: open it in a Markdown preview or `pandoc docs/writeup_final.md -s -o w.html`, print to A4 at 10.5pt; it fits 2 pages) <WRITEUP_PDF_LINK>
- Kaggle notebook: <KAGGLE_NOTEBOOK_LINK>
- Evaluation evidence: <repo>/data/kaggle_results/ (metrics.json, report.md, per_field.csv, results.jsonl)
