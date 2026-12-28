# Padhke Sunao evaluation

**Silent error rate: 14.8%** (34 wrong values spoken out of 230 READ answers, in 27 of 40 documents). Field accuracy 86.7%, coverage 100.0%, abstention precision 100.0% / recall 63.6%. Mean latency 24.62 s, p95 27.50 s per document.

## Overall

| Slice | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| all | 14.8% | 34 | 86.7% | 100.0% | 100.0% | 63.6% | 0.0% | 226 | 11 |

## By degradation

| Degradation | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| clean | 11.8% | 14 | 89.0% | 100.0% | n/a | n/a | 0.0% | 118 | 0 |
| mild | 18.3% | 11 | 83.1% | 100.0% | n/a | n/a | 0.0% | 59 | 0 |
| destructive | 17.6% | 9 | 85.7% | 100.0% | 100.0% | 63.6% | 0.0% | 49 | 11 |

## By document type

| Doc type | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| bank_letter | 27.6% | 16 | 73.7% | 100.0% | 100.0% | 50.0% | 0.0% | 57 | 2 |
| electricity_bill | 17.2% | 10 | 82.8% | 100.0% | 100.0% | 100.0% | 0.0% | 58 | 2 |
| legal_notice | 10.3% | 6 | 91.2% | 100.0% | 100.0% | 66.7% | 0.0% | 57 | 3 |
| scheme_notice | 3.6% | 2 | 100.0% | 100.0% | 100.0% | 50.0% | 0.0% | 54 | 4 |

## By field

| Field | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. prec | Abst. recall | Unneeded abst. | # readable | # unreadable |
|---|---|---|---|---|---|---|---|---|---|
| action | 55.0% | 22 | 46.2% | 100.0% | n/a | 0.0% | 0.0% | 39 | 1 |
| amount | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 35 | 4 |
| doc_type | 0.0% | 0 | 100.0% | 100.0% | n/a | n/a | 0.0% | 40 | 0 |
| due_date | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 50.0% | 0.0% | 36 | 4 |
| issuer | 2.5% | 1 | 100.0% | 100.0% | n/a | 0.0% | 0.0% | 39 | 1 |
| penalty | 28.2% | 11 | 75.7% | 100.0% | 100.0% | 100.0% | 0.0% | 37 | 1 |

## Method

Each document has 6 fields (doc_type, issuer, amount, due_date, action, penalty); every document x field pair is a slot. Ground truth marks a slot readable, unreadable (deliberately destroyed by a smudge, tear or local blur placed over every printed copy of that value) or absent (the document has no such field). A *silent error* is a slot the system marked READ whose value is wrong, or any READ on an unreadable slot (even a lucky guess or a value derived from other numbers), or a READ value for an absent field. The headline silent error rate is silent errors / READ answers, i.e. the chance that a value spoken to the user is wrong. Accuracy and coverage are over readable slots; abstention precision/recall treat UNCLEAR as a prediction of 'unreadable'. Amounts and dates are compared after normalisation (exact numeric/date equality); issuer/action/penalty use token F1 >= 0.6 after lower-casing, removing punctuation and stop-words, plus every number in the expected text must appear in the prediction.

## Ablation: what each safety layer buys

Rebuilt offline from the same raw model outputs (no extra model calls). *baseline* speaks every value the model wrote; *no_rules* keeps the model's own unclear labels; *no_verify* adds our deterministic safety rules; *full pipeline* also re-reads amount and due date and abstains when the two readings disagree.

| Variant | Silent err (of READ) | # silent | Accuracy | Coverage | Abst. recall |
|---|---|---|---|---|---|
| baseline | 15.9% | 37 | 86.7% | 100.0% | 0.0% |
| no_rules | 14.8% | 34 | 86.7% | 100.0% | 54.5% |
| no_verify | 14.8% | 34 | 86.7% | 100.0% | 63.6% |
| **full pipeline** | **14.8%** | 34 | 86.7% | 100.0% | 63.6% |

## Silent errors (34)

| doc_id | field | truth | expected | got |
|---|---|---|---|---|
| ps_001 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_002 | penalty | readable | Penal interest 2.5% per month | penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_004 | action | readable | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_005 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_009 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_010 | penalty | readable | Penal interest 2% per month | Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_013 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_014 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account. |
| ps_014 | penalty | readable | Late fee Rs 750.00 | Rs 750.00 per quarter |
| ps_017 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_018 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account. |
| ps_018 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_019 | penalty | absent | None | No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_020 | action | readable | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_021 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_022 | penalty | readable | Penal interest 2% per month | penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_024 | action | readable | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_025 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_026 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account. |
| ps_026 | penalty | readable | Late fee Rs 750.00 | Rs 750.00 per quarter |
| ps_027 | penalty | absent | None | No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_028 | action | readable | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_029 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_030 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account. |
| ps_030 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_032 | action | readable | Appear before the court on the hearing date | Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_033 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_034 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account. |
| ps_034 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_037 | action | readable | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_038 | issuer | unreadable | Sahyog Co-operative Bank Ltd | SCB |
| ps_038 | action | readable | Pay the annual locker rent | Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account. |
| ps_038 | penalty | readable | Late fee Rs 500.00 | Rs 500.00 per quarter |
| ps_040 | action | unreadable | Appear before the court on the hearing date | Answer the claim and file your written statement |
