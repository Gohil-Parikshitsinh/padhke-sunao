# Audit of silent errors

- Strict silent error rate (headline, unchanged): **14.8%** (34 of 230 READ answers)
- Critical fields (amount, last date): **0 wrong of 71 spoken**; destroyed critical fields: 6 of 8 marked unclear, 2 marked 'not on the paper', 0 given a value
- After re-labelling verbatim readings: **4.3%** (10 of 230)

## Strict silent errors that are verbatim readings of the printed sentence

| doc_id | field | expected label | Patram read |
|---|---|---|---|
| ps_001 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_002 | penalty | Penal interest 2.5% per month | penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_004 | action | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_005 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_009 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_010 | penalty | Penal interest 2% per month | Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_013 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_014 | action | Pay the annual locker rent | Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account. |
| ps_017 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_018 | action | Pay the annual locker rent | Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account. |
| ps_020 | action | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_021 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_022 | penalty | Penal interest 2% per month | penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy. |
| ps_024 | action | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_025 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_026 | action | Pay the annual locker rent | Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account. |
| ps_028 | action | Appear before the court on the hearing date | Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_029 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_030 | action | Pay the annual locker rent | Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account. |
| ps_032 | action | Appear before the court on the hearing date | Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement. |
| ps_033 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_034 | action | Pay the annual locker rent | Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account. |
| ps_037 | action | Pay the bill by the due date | Pay the bill by the due date at any collection centre, UPI or net banking. |
| ps_038 | action | Pay the annual locker rent | Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account. |

## Remaining silent errors (need a human look)

| doc_id | field | truth | expected | Patram read |
|---|---|---|---|---|
| ps_014 | penalty | readable | Late fee Rs 750.00 | Rs 750.00 per quarter |
| ps_018 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_019 | penalty | absent |  | No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_026 | penalty | readable | Late fee Rs 750.00 | Rs 750.00 per quarter |
| ps_027 | penalty | absent |  | No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_030 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_034 | penalty | readable | Late fee Rs 250.00 | Rs 250.00 per quarter |
| ps_038 | issuer | unreadable | Sahyog Co-operative Bank Ltd | SCB |
| ps_038 | penalty | readable | Late fee Rs 500.00 | Rs 500.00 per quarter |
| ps_040 | action | unreadable | Appear before the court on the hearing date | Answer the claim and file your written statement |
