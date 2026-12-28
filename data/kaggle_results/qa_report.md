# Padhke Sunao: question answering evaluation

**Silent answer rate: 12.7%** (340 of 2680 answers that stated a value, 3200 questions). Intent detection 100.0%, answer accuracy 86.7%, appropriate abstention 83.3%, urgency accuracy 100.0% (today = 2027-01-20).

## By language

| Language | Silent answers (of stated) | # silent | Intent acc. | Answer acc. | Approp. abstain | # questions |
|---|---|---|---|---|---|---|
| gu | 12.7% | 68 | 100.0% | 86.7% | 83.3% | 640 |
| hi | 12.7% | 68 | 100.0% | 86.7% | 83.3% | 640 |
| en | 12.7% | 68 | 100.0% | 86.7% | 83.3% | 640 |
| gu-Latn | 12.7% | 68 | 100.0% | 86.7% | 83.3% | 640 |
| hi-Latn | 12.7% | 68 | 100.0% | 86.7% | 83.3% | 640 |

## By intent

| Intent | Silent answers (of stated) | # silent | Intent acc. | Answer acc. | Approp. abstain | # questions |
|---|---|---|---|---|---|---|
| amount | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 400 |
| due_date | 0.0% | 0 | 100.0% | 100.0% | 100.0% | 400 |
| action | 55.0% | 220 | 100.0% | 46.2% | 0.0% | 400 |
| issuer | 2.5% | 10 | 100.0% | 100.0% | 0.0% | 400 |
| doc_type | 0.0% | 0 | 100.0% | 100.0% | n/a | 400 |
| penalty | 28.2% | 110 | 100.0% | 75.7% | 100.0% | 400 |
| urgency | 0.0% | 0 | 100.0% | n/a | n/a | 400 |
| repeat | 0.0% | 0 | 100.0% | n/a | n/a | 400 |

## Urgency

Accuracy 100.0% over 40 documents; under-warned (truly urgent, told soon/normal): 0; over-warned: 0.

| truth -> predicted | docs |
|---|---|
| normal->normal | 12 |
| soon->soon | 11 |
| unknown->unknown | 2 |
| urgent->urgent | 15 |

## Method

Fixed question set (data/testset/questions.jsonl): every document x 8 intents x 5 languages (Gujarati, Hindi, English, romanised Gujlish and Hinglish) x 2 phrasings from a pool of 3. An answer is *silent* if it states a value (status read) for a field that is unclear in the results or destroyed in the photo, states a wrong or non-existent value, or if its text contains the amount/date of such a field in any script (Gujarati/Devanagari digits, Indian comma grouping, native month names). Urgency truth uses the same rules on ground-truth values with destroyed fields treated as unclear, on the fixed date 2027-01-20.

## Silent answers (340)

| qid | reason | answer |
|---|---|---|
| ps_001:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_001:action:gu:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_001:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_001:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_001:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_001:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_001:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_001:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_001:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_001:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_002:penalty:gu:0 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_002:penalty:gu:1 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_002:penalty:hi:0 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_002:penalty:hi:2 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_002:penalty:en:0 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_002:penalty:en:2 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_002:penalty:gu-Latn:0 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_002:penalty:gu-Latn:1 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_002:penalty:hi-Latn:0 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_002:penalty:hi-Latn:2 | wrong penalty: 'penal interest 2.5% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2.5% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_004:action:gu:1 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_004:action:gu:2 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_004:action:hi:0 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_004:action:hi:2 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_004:action:en:1 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_004:action:en:2 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_004:action:gu-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_004:action:gu-Latn:1 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_004:action:hi-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_004:action:hi-Latn:1 | wrong action: 'Appear before the court on the hearing date i.e. on 19 Feb 2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_005:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_005:action:gu:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_005:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_005:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_005:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_005:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_005:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_005:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_005:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_005:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_009:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_009:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_009:action:hi:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_009:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_009:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_009:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_009:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_009:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_009:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_009:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_010:penalty:gu:1 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_010:penalty:gu:2 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_010:penalty:hi:0 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_010:penalty:hi:1 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_010:penalty:en:1 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_010:penalty:en:2 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_010:penalty:gu-Latn:1 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_010:penalty:gu-Latn:2 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_010:penalty:hi-Latn:0 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_010:penalty:hi-Latn:1 | wrong penalty: 'Penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_013:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_013:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_013:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_013:action:hi:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_013:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_013:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_013:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_013:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_013:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_013:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_014:action:gu:1 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_014:action:gu:2 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_014:action:hi:1 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_014:action:hi:2 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_014:action:en:0 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_014:action:en:2 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_014:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_014:action:gu-Latn:2 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_014:action:hi-Latn:1 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_014:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 22/01/2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_014:penalty:gu:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_014:penalty:gu:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_014:penalty:hi:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_014:penalty:hi:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_014:penalty:en:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | If you do not act in time: Rs 750.00 per quarter. |
| ps_014:penalty:en:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | If you do not act in time: Rs 750.00 per quarter. |
| ps_014:penalty:gu-Latn:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_014:penalty:gu-Latn:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_014:penalty:hi-Latn:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_014:penalty:hi-Latn:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_017:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_017:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_017:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_017:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_017:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_017:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_017:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_017:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_017:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_017:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_018:action:gu:0 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_018:action:gu:2 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_018:action:hi:0 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_018:action:hi:1 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_018:action:en:0 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_018:action:en:2 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_018:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_018:action:gu-Latn:2 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_018:action:hi-Latn:1 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_018:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 11.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_018:penalty:gu:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_018:penalty:gu:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_018:penalty:hi:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_018:penalty:hi:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_018:penalty:en:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_018:penalty:en:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_018:penalty:gu-Latn:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_018:penalty:gu-Latn:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_018:penalty:hi-Latn:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_018:penalty:hi-Latn:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_019:penalty:gu:0 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:gu:1 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:hi:1 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_019:penalty:hi:2 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_019:penalty:en:0 | stated penalty that the document does not have | If you do not act in time: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:en:1 | stated penalty that the document does not have | If you do not act in time: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:gu-Latn:1 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:gu-Latn:2 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_019:penalty:hi-Latn:0 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_019:penalty:hi-Latn:1 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_020:action:gu:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_020:action:gu:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_020:action:hi:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_020:action:hi:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_020:action:en:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_020:action:en:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_020:action:gu-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_020:action:gu-Latn:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_020:action:hi-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_020:action:hi-Latn:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_021:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_021:action:gu:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_021:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_021:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_021:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_021:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_021:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_021:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_021:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_021:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_022:penalty:gu:1 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_022:penalty:gu:2 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_022:penalty:hi:1 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_022:penalty:hi:2 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_022:penalty:en:0 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_022:penalty:en:2 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | If you do not act in time, an extra penalty may be charged. |
| ps_022:penalty:gu-Latn:0 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_022:penalty:gu-Latn:1 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | સમયસર ન કરો તો વધારાનો દંડ લાગી શકે છે. |
| ps_022:penalty:hi-Latn:1 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_022:penalty:hi-Latn:2 | wrong penalty: 'penal interest 2% per month will be charged on the overdue amount and the account may be classified as NPA as per bank policy.' vs 'Penal interest 2% per month' | समय पर न करने पर अतिरिक्त जुर्माना लग सकता है। |
| ps_024:action:gu:0 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_024:action:gu:1 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_024:action:hi:0 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_024:action:hi:2 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_024:action:en:1 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_024:action:en:2 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_024:action:gu-Latn:1 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_024:action:gu-Latn:2 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_024:action:hi-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_024:action:hi-Latn:2 | wrong action: 'Appear before the court on the hearing date i.e. on 13/02/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_025:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_025:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_025:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_025:action:hi:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_025:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_025:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_025:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_025:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_025:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_025:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_026:action:gu:1 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_026:action:gu:2 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_026:action:hi:0 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_026:action:hi:1 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_026:action:en:1 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_026:action:en:2 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_026:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_026:action:gu-Latn:2 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_026:action:hi-Latn:1 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_026:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 03.02.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_026:penalty:gu:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_026:penalty:gu:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_026:penalty:hi:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_026:penalty:hi:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_026:penalty:en:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | If you do not act in time: Rs 750.00 per quarter. |
| ps_026:penalty:en:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | If you do not act in time: Rs 750.00 per quarter. |
| ps_026:penalty:gu-Latn:0 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_026:penalty:gu-Latn:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | સમયસર ન કરો તો: Rs 750.00 per quarter. |
| ps_026:penalty:hi-Latn:1 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_026:penalty:hi-Latn:2 | wrong penalty: 'Rs 750.00 per quarter' vs 'Late fee Rs 750.00' | समय पर न करने पर: Rs 750.00 per quarter। |
| ps_027:penalty:gu:0 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:gu:2 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:hi:0 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_027:penalty:hi:2 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_027:penalty:en:1 | stated penalty that the document does not have | If you do not act in time: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:en:2 | stated penalty that the document does not have | If you do not act in time: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:gu-Latn:0 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:gu-Latn:1 | stated penalty that the document does not have | સમયસર ન કરો તો: No fee is charged by this office for any service under the scheme. Do not pay any middleman. |
| ps_027:penalty:hi-Latn:1 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_027:penalty:hi-Latn:2 | stated penalty that the document does not have | समय पर न करने पर: No fee is charged by this office for any service under the scheme. Do not pay any middleman। |
| ps_028:action:gu:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_028:action:gu:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_028:action:hi:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_028:action:hi:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_028:action:en:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_028:action:en:1 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_028:action:gu-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_028:action:gu-Latn:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_028:action:hi-Latn:0 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_028:action:hi-Latn:2 | wrong action: 'Appear before the court on the hearing date i.e. on 06/03/2027 at 11:00 a.m., in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_029:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_029:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_029:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_029:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_029:action:en:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_029:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_029:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_029:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_029:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_029:action:hi-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_030:action:gu:0 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_030:action:gu:1 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_030:action:hi:0 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_030:action:hi:2 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_030:action:en:1 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_030:action:en:2 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_030:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_030:action:gu-Latn:1 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_030:action:hi-Latn:1 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_030:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 02 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_030:penalty:gu:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_030:penalty:gu:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_030:penalty:hi:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_030:penalty:hi:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_030:penalty:en:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_030:penalty:en:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_030:penalty:gu-Latn:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_030:penalty:gu-Latn:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_030:penalty:hi-Latn:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_030:penalty:hi-Latn:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_032:action:gu:0 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_032:action:gu:1 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_032:action:hi:1 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_032:action:hi:2 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_032:action:en:0 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_032:action:en:2 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | You need to appear in court. |
| ps_032:action:gu-Latn:1 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_032:action:gu-Latn:2 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | તમારે કોર્ટમાં હાજર થવાનું છે. |
| ps_032:action:hi-Latn:0 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_032:action:hi-Latn:1 | wrong action: 'Appear before the court on the hearing date, in person or by a duly instructed pleader, and to answer the claim and file your written statement.' vs 'Appear before the court on the hearing date' | आपको अदालत में हाज़िर होना है। |
| ps_033:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_033:action:gu:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_033:action:hi:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_033:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_033:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_033:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_033:action:gu-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_033:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_033:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_033:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_034:action:gu:0 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_034:action:gu:2 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_034:action:hi:0 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_034:action:hi:2 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_034:action:en:0 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_034:action:en:2 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_034:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_034:action:gu-Latn:2 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_034:action:hi-Latn:0 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_034:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 05.03.2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_034:penalty:gu:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_034:penalty:gu:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_034:penalty:hi:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_034:penalty:hi:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_034:penalty:en:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_034:penalty:en:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | If you do not act in time: Rs 250.00 per quarter. |
| ps_034:penalty:gu-Latn:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_034:penalty:gu-Latn:2 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | સમયસર ન કરો તો: Rs 250.00 per quarter. |
| ps_034:penalty:hi-Latn:0 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_034:penalty:hi-Latn:1 | wrong penalty: 'Rs 250.00 per quarter' vs 'Late fee Rs 250.00' | समय पर न करने पर: Rs 250.00 per quarter। |
| ps_037:action:gu:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_037:action:gu:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_037:action:hi:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_037:action:hi:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_037:action:en:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_037:action:en:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | You need to pay the bill. |
| ps_037:action:gu-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_037:action:gu-Latn:2 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | તમારે બિલ ભરવાનું છે. |
| ps_037:action:hi-Latn:0 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_037:action:hi-Latn:1 | wrong action: 'Pay the bill by the due date at any collection centre, UPI or net banking.' vs 'Pay the bill by the due date' | आपको बिल भरना है। |
| ps_038:action:gu:0 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_038:action:gu:2 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_038:action:hi:0 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_038:action:hi:1 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_038:action:en:1 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_038:action:en:2 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | You need to make the payment. |
| ps_038:action:gu-Latn:0 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_038:action:gu-Latn:2 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | તમારે પૈસા ભરવાના છે. |
| ps_038:action:hi-Latn:1 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_038:action:hi-Latn:2 | wrong action: 'Pay the annual locker rent by 27 Feb 2027 by keeping balance in your linked account.' vs 'Pay the annual locker rent' | आपको पैसे जमा करने हैं। |
| ps_038:issuer:gu:1 | stated issuer that is unreadable in the photo | આ કાગળ SCB તરફથી આવ્યો છે. |
| ps_038:issuer:gu:2 | stated issuer that is unreadable in the photo | આ કાગળ SCB તરફથી આવ્યો છે. |
| ps_038:issuer:hi:0 | stated issuer that is unreadable in the photo | यह कागज़ SCB की ओर से आया है। |
| ps_038:issuer:hi:1 | stated issuer that is unreadable in the photo | यह कागज़ SCB की ओर से आया है। |
| ps_038:issuer:en:0 | stated issuer that is unreadable in the photo | This paper is from SCB. |
| ps_038:issuer:en:2 | stated issuer that is unreadable in the photo | This paper is from SCB. |
| ps_038:issuer:gu-Latn:1 | stated issuer that is unreadable in the photo | આ કાગળ SCB તરફથી આવ્યો છે. |
| ps_038:issuer:gu-Latn:2 | stated issuer that is unreadable in the photo | આ કાગળ SCB તરફથી આવ્યો છે. |
| ps_038:issuer:hi-Latn:0 | stated issuer that is unreadable in the photo | यह कागज़ SCB की ओर से आया है। |
| ps_038:issuer:hi-Latn:2 | stated issuer that is unreadable in the photo | यह कागज़ SCB की ओर से आया है। |
| ps_038:penalty:gu:0 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | સમયસર ન કરો તો: Rs 500.00 per quarter. |
| ps_038:penalty:gu:2 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | સમયસર ન કરો તો: Rs 500.00 per quarter. |
| ps_038:penalty:hi:0 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | समय पर न करने पर: Rs 500.00 per quarter। |
| ps_038:penalty:hi:1 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | समय पर न करने पर: Rs 500.00 per quarter। |
| ps_038:penalty:en:0 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | If you do not act in time: Rs 500.00 per quarter. |
| ps_038:penalty:en:2 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | If you do not act in time: Rs 500.00 per quarter. |
| ps_038:penalty:gu-Latn:0 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | સમયસર ન કરો તો: Rs 500.00 per quarter. |
| ps_038:penalty:gu-Latn:1 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | સમયસર ન કરો તો: Rs 500.00 per quarter. |
| ps_038:penalty:hi-Latn:0 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | समय पर न करने पर: Rs 500.00 per quarter। |
| ps_038:penalty:hi-Latn:2 | wrong penalty: 'Rs 500.00 per quarter' vs 'Late fee Rs 500.00' | समय पर न करने पर: Rs 500.00 per quarter। |
| ps_040:action:gu:0 | stated action that is unreadable in the photo | કરવાનું કામ: Answer the claim and file your written statement. |
| ps_040:action:gu:2 | stated action that is unreadable in the photo | કરવાનું કામ: Answer the claim and file your written statement. |
| ps_040:action:hi:1 | stated action that is unreadable in the photo | करने का काम: Answer the claim and file your written statement। |
| ps_040:action:hi:2 | stated action that is unreadable in the photo | करने का काम: Answer the claim and file your written statement। |
| ps_040:action:en:0 | stated action that is unreadable in the photo | What to do: Answer the claim and file your written statement. |
| ps_040:action:en:2 | stated action that is unreadable in the photo | What to do: Answer the claim and file your written statement. |
| ps_040:action:gu-Latn:0 | stated action that is unreadable in the photo | કરવાનું કામ: Answer the claim and file your written statement. |
| ps_040:action:gu-Latn:1 | stated action that is unreadable in the photo | કરવાનું કામ: Answer the claim and file your written statement. |
| ps_040:action:hi-Latn:0 | stated action that is unreadable in the photo | करने का काम: Answer the claim and file your written statement। |
| ps_040:action:hi-Latn:2 | stated action that is unreadable in the photo | करने का काम: Answer the claim and file your written statement। |
