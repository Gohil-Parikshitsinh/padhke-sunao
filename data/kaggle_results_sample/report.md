# SAMPLE evaluation (scripted stand-in model, NOT Patram)

**Silent error rate: 0.0%** (0 wrong values spoken out of 224 READ answers, in 0 of 40 documents). Field accuracy 99.1%, coverage 99.1%, abstention precision 84.6% / recall 100.0%. Mean latency 0.00 s, p95 0.00 s per document.

## Overall

| Slice | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| all | 0.0% | 0 | 99.1% | 99.1% | 84.6% | 100.0% | 0.9% | 226 | 11 |

## By degradation

| Degradation | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.0% | 0 | 99.2% | 99.2% | 0.0% | n/a | 0.8% | 118 | 0 |
| mild | 0.0% | 0 | 98.3% | 98.3% | 0.0% | n/a | 1.7% | 59 | 0 |
| destructive | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 49 | 11 |

## By document type

| Doc type | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| bank_letter | 0.0% | 0 | 98.2% | 98.2% | 66.7% | 100.0% | 1.8% | 57 | 2 |
| electricity_bill | 0.0% | 0 | 98.3% | 98.3% | 66.7% | 100.0% | 1.7% | 58 | 2 |
| legal_notice | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 57 | 3 |
| scheme_notice | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 54 | 4 |

## By field

| Field | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| action | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 39 | 1 |
| amount | 0.0% | 0 | 94.3% | 94.3% | 66.7% | 100.0% | 5.7% | 35 | 4 |
| doc_type | 0.0% | 0 | 100.0% | 100.0% | n/a | n/a | 0.0% | 40 | 0 |
| due_date | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 36 | 4 |
| issuer | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 39 | 1 |
| penalty | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 37 | 1 |

## Method

Each document has 6 fields (doc_type, issuer, amount, due_date, action, penalty); every document x field pair is a slot. Ground truth marks a slot readable, unreadable (deliberately destroyed by a smudge, tear or local blur placed over every printed copy of that value) or absent (the document has no such field). A *silent error* is a slot the system marked READ whose value is wrong, or any READ on an unreadable slot (even a lucky guess or a value derived from other numbers), or a READ value for an absent field. The headline silent error rate is silent errors / READ answers, i.e. the chance that a value spoken to the user is wrong. Accuracy and coverage are over readable slots; abstention precision/recall treat UNCLEAR as a prediction of 'unreadable'. Amounts and dates are compared after normalisation (exact numeric/date equality); issuer/action/penalty use token F1 >= 0.6 after lower-casing, removing punctuation and stop-words, plus every number in the expected text must appear in the prediction.

## Ablation: what each safety layer buys

Rebuilt offline from the same raw model outputs (no extra model calls). *baseline* speaks every value the model wrote; *no_rules* keeps the model's own unclear labels; *no_verify* adds our deterministic safety rules; *full pipeline* also re-reads amount and due date and abstains when the two readings disagree.

| Variant | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. recall |
|---|---|---|---|---|---|
| baseline | 0.0% | 0 | 99.6% | 99.6% | 0.0% |
| no_rules | 0.0% | 0 | 99.6% | 99.6% | 100.0% |
| no_verify | 0.0% | 0 | 99.6% | 99.6% | 100.0% |
| **full pipeline** | **0.0%** | 0 | 99.1% | 99.1% | 100.0% |

## Silent errors (0)

None.
