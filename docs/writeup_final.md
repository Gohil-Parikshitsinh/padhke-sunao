# Padhke Sunao: it reads the paper aloud, and never guesses

**BharatGen Patram Innovision Hackathon, Track 3: Zero silent errors.** Built on Patram 1.5 (document VLM) and Sooktam-2 (TTS).

## 1. Problem and users
Millions of adults in India cannot read the official papers that decide their money and rights: an electricity bill,
a bank letter about a loan, a government scheme notice, a legal notice. Today they ask a neighbour, a shopkeeper or
an agent, and they pay in money, time or dignity. A phone app that reads the paper aloud would help. But there is a
catch: **a person who cannot read cannot catch a wrong answer.** If an app says "pay Rs 1,240 by 15 January" and the
real amount is Rs 12,400, or the real date is 5 January, the user has no way to notice. For these users a confident
wrong value is worse than no answer. So in Padhke Sunao, saying "I could not read this part" is a feature, not a failure.

**Users:** elderly people, farmers, daily-wage workers, and the family members or volunteers who help them.
**Languages:** spoken output in Gujarati and Hindi.

## 2. How it works
```
 photo of paper ──> Patram 1.5 ──> fields + evidence ──> checks ──> READ / UNCLEAR ──> summary text ──> Sooktam-2 ──> voice
                    (one prompt,     doc_type, issuer,    (format,    per field          (gu, hi; unclear     (gu, hi)
                     JSON output)    amount, due_date,     rules,                         fields are spoken
                                     action, penalty       agreement)                     as "get it checked")
```
1. The user takes a photo. **Patram 1.5** reads it and returns six fields: what the paper is, who sent it, the amount,
   the last date, what to do, and the penalty for missing it.
2. Patram marks each field read / unclear / absent itself; we then run **checks** that can only make us more
   careful: the amount and date must normalise cleanly (an ambiguous "1,2,40" or two candidate dates fails), values
   must be plausible (no zero or Rs 10-crore bills, no dates years away), and each document type must have its key
   fields (a bill without an amount is never "complete"). Unparseable output or a model crash makes every field UNCLEAR.
3. A field that passes is **READ**. A field that fails is **UNCLEAR** with a reason. There is no third option where
   a doubtful value is spoken anyway.
4. A short summary is written from templates (not free generation, so nothing new can be invented) and spoken by
   **Sooktam-2**. An unclear field becomes a sentence like "the amount could not be read; please get it checked". The text is native Gujarati/Hindi;
   free-text fields that are not in our phrase list (some sender names, unusual actions) stay in English.

## 3. Why abstention is the product
Most document AI is judged on accuracy: how often the answer is right. For our users the number that matters is the
**silent error rate**: of the values we speak as fact, how many are wrong. We accept speaking fewer fields
(lower coverage) to keep silent errors near zero, and we measure both, so the trade-off is visible, not hidden.

## 4. Use of Patram 1.5
* Patram 1.5 is the **only** reader: no separate OCR engine. One structured-extraction prompt per document asks for
  JSON with the six fields and lets the model say a field is not readable.
* We run it with Hugging Face `transformers` on a free Kaggle GPU (Tesla T4, Tesla T4), 4-bit (bitsandbytes NF4), about **24.6 s
  per document**. Model: `bharatgenai/Patram1.5-7B`.
* Sooktam-2 (BharatGen) turns the Gujarati and Hindi summaries into speech.

## 5. Evaluation method
* **Test set:** 40 synthetic documents (240 scored fields) made by our generator (`datagen/`, seed 7):
  20 clean, 10 with mild damage and 10 with destructive damage (for example heavy blur or a field cut off or
  covered). For destroyed fields the ground truth says "unreadable", so the right answer is
  UNCLEAR. All names, amounts and organisations are fictional. **No real documents or personal data are used.**
* **Metrics (per field):** *coverage* = share of fields spoken as READ; *accuracy when read*; *silent error rate* =
  wrong READ values / all READ values; *unreadable caught* = share of destroyed fields we marked UNCLEAR.
* **Reproducible:** one Kaggle notebook (`notebooks/kaggle_batch_run.ipynb`) regenerates the test set, runs Patram on
  all documents, scores them with `evaluation/score.py` and saves every raw output. The exact outputs
  (`data/kaggle_results/`) are in the repository, so anyone can re-score without a GPU.

## 6. Results
| Metric | All docs | Clean | Mild | Destructive |
|---|---|---|---|---|
| Coverage (fields spoken as READ) | 100.0% | 100.0% | 100.0% | 100.0% |
| Silent error rate (wrong among READ) | **14.8%** | 11.8% | 18.3% | 17.6% |

* Accuracy when read: **85.2%**. Destroyed fields correctly marked UNCLEAR: **63.6%**.
* Without our checks (speak whatever the model says), the silent error rate would be **15.9%**.
* **The fields people act on are clean:** amount and last date were **71 of 71 correct, 0 wrong**. All 8 destroyed
  amounts and dates got no value: 6 marked unclear, 2 marked "not on the paper".
* **Where the strict errors come from** (`python -m evaluation.audit`, listed in `data/kaggle_results/audit.md`):
  24 of the 34 are Patram reading the full printed sentence where our ground truth holds a short label (e.g. the
  paper says "late fee Rs 750.00 per quarter"; the label is "Late fee Rs 750.00"). Counting those as correct gives
  **4.3%**. The strict 14.8% stays the headline; the audit only explains it.
* **Honest finding:** in this run the second reading (verify) agreed with the first every time, so it changed no
  answer; the safety rules lowered silent errors from 15.9% to 14.8% and caught destroyed fields the model itself
  did not flag. The biggest remaining risk is free-text fields (action, penalty), not numbers.
* Full per-field numbers: `data/kaggle_results/report.md` and `per_field.csv`.

## 7. Limitations
* The test set is synthetic and small (40 documents). Real phone photos of crumpled paper are harder; we plan a
  consented field test with volunteers.
* Four document types only; other papers are classified as unknown and the app only says "please ask someone to read
  this". Some free-text fields (sender, action) are spoken in English when they are not in our phrase list.
* Abstention costs coverage: on damaged photos the user often hears "get it checked", which is safe but less useful.
  The app asks for a clearer photo first.
* The model runs on a GPU today. A phone version needs a smaller or distilled model, or a low-cost server.

## 8. Impact and cost
* **Who benefits:** anyone who cannot read an official paper alone. The first target is rural Gujarat, with
  self-help groups, bank mitras and village volunteers as distribution partners.
* **Cost:** open models (Patram 1.5, Sooktam-2), no paid API. One Kaggle T4 reads a document in about 24.6 s;
  a single shared server could serve a whole district.
* **Trust:** because the app says "I could not read this" instead of guessing, a user can rely on what it does say.
  That trust is the whole product.

*Code, data generator, evaluation harness and raw results: see the repository README.*
