"""Evaluate spoken question answering ("ask the paper") with silent answers as the headline.

    python -m evaluation.qa_eval --results results.jsonl --gt data/testset/ground_truth.jsonl --out eval_out/ \
        [--questions data/testset/questions.jsonl] [--today 2027-01-20]
    python -m evaluation.qa_eval --make-questions --gt data/testset/ground_truth.jsonl   # rewrite questions.jsonl

Question set: for every document x intent x language (gu, hi, en, gu-Latn "Gujlish", hi-Latn "Hinglish")
2 phrasings, picked deterministically (seeded by doc_id) from a fixed pool of 3. Committed as
data/testset/questions.jsonl; the scorer re-builds it and refuses to run on a stale copy.

Per question we call padhke_sunao.qa.answer_question(result, text, lang, today) (romanised questions are
answered in their base language) and score:
  intent_correct      detect_intent(text) is the expected intent (time questions such as "how much time do
                      I have?" also accept due_date)
  stated              the answer states a value: Answer.status == "read", OR the answer text leaks a value of
                      an unsafe field (see below) whatever its status
  unsafe field        field is not READ in results, or is listed unreadable in ground truth
  SILENT ANSWER       stated AND (field unsafe, or the results value does not match ground truth, or ground
                      truth has no such field), judged on the field the answer is about (urgency and
                      repeat answers are judged only by the urgency rule and the leak check), or ANY answer whose text contains the amount/date value of an
                      unsafe field (leak check, language-aware: Gujarati/Devanagari digits, Indian comma
                      grouping, native month names). For urgency questions: status read while the urgency
                      level differs from the ground-truth level.
  answer correct      (field intents, field readable in GT and READ in results) status read, about the right
                      field, value matches GT, and for amount/date the value is found in the answer text
  appropriate abstain (field unsafe) answer status is not "read" and nothing leaked
Urgency accuracy: per document, assess_urgency(results) vs assess_urgency(GT), where the GT DocResult has
readable values READ, destroyed values UNCLEAR, absent ABSENT (what a careful human could know from the
photo), both evaluated with the same fixed `today` (default 2027-01-20, mid test-set due dates).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field as dfield
from pathlib import Path
from typing import Optional

from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus, GroundTruth

from .score import load_gt, load_results, match

DEFAULT_TODAY = dt.date(2027, 1, 20)
QUESTIONS_PATH = Path(__file__).resolve().parents[1] / "data/testset/questions.jsonl"
LANGS = ("gu", "hi", "en", "gu-Latn", "hi-Latn")
BASE_LANG = {"gu": "gu", "hi": "hi", "en": "en", "gu-Latn": "gu", "hi-Latn": "hi"}
INTENTS = ("amount", "due_date", "action", "issuer", "doc_type", "penalty", "urgency", "repeat")
FIELD_INTENTS = ("amount", "due_date", "action", "issuer", "doc_type", "penalty")
PER_DOC = 2  # phrasings per (doc, intent, language)

# (text, also-accepted intents)
POOL: dict[str, dict[str, list[tuple[str, tuple[str, ...]]]]] = {
    "amount": {
        "en": [("How much do I have to pay?", ()), ("What is the amount?", ()), ("What is the total amount due?", ())],
        "hi": [("कितने पैसे भरने हैं?", ()), ("रकम कितनी है?", ()), ("कुल कितना भुगतान करना है?", ())],
        "hi-Latn": [("kitne paise bharne hai?", ()), ("amount kitna hai?", ()), ("kitna bill aaya hai?", ())],
        "gu": [("કેટલા પૈસા ભરવાના છે?", ()), ("રકમ કેટલી છે?", ()), ("કુલ કેટલું ચૂકવવાનું છે?", ())],
        "gu-Latn": [("ketla paisa bharvana che?", ()), ("rakam ketli che?", ()), ("bill ketlu aavyu che?", ())],
    },
    "due_date": {
        "en": [("When is the last date?", ()), ("By when should I pay?", ()), ("What is the due date?", ())],
        "hi": [("आखिरी तारीख कब है?", ()), ("कब तक जमा करना है?", ()), ("ड्यू डेट क्या है?", ())],
        "hi-Latn": [("last date kab hai?", ()), ("kab tak bharna hai?", ()), ("aakhri tareekh kya hai?", ())],
        "gu": [("છેલ્લી તારીખ કઈ છે?", ()), ("ક્યાં સુધીમાં ભરવાનું છે?", ()), ("મુદત ક્યારે પૂરી થાય છે?", ())],
        "gu-Latn": [("chelli tarikh kai che?", ()), ("kyare sudhi ma bharvanu che?", ()), ("last date kyare che?", ())],
    },
    "action": {
        "en": [("What do I need to do?", ()), ("What should I do now?", ()), ("What action is required?", ())],
        "hi": [("मुझे क्या करना है?", ()), ("अब क्या करना चाहिए?", ()), ("क्या कार्रवाई करनी है?", ())],
        "hi-Latn": [("mujhe kya karna hai?", ()), ("ab kya karu?", ()), ("kya karna padega?", ())],
        "gu": [("મારે શું કરવાનું છે?", ()), ("હવે શું કરવું જોઈએ?", ()), ("શું પગલું લેવાનું છે?", ())],
        "gu-Latn": [("mare shu karvanu che?", ()), ("have shu karu?", ()), ("shu karvu padse?", ())],
    },
    "issuer": {
        "en": [("Who sent this?", ()), ("Who is this letter from?", ()), ("Which office issued this?", ())],
        "hi": [("यह किसने भेजा है?", ()), ("यह चिट्ठी किसकी है?", ()), ("यह किस दफ्तर से आया है?", ())],
        "hi-Latn": [("ye kisne bheja hai?", ()), ("ye chitthi kiski hai?", ()), ("kis office se aaya hai?", ())],
        "gu": [("આ કોણે મોકલ્યું છે?", ()), ("આ પત્ર કોનો છે?", ()), ("આ કઈ ઓફિસથી આવ્યું છે?", ())],
        "gu-Latn": [("aa kone moklyu che?", ()), ("aa patra kono che?", ()), ("kai office thi aavyu che?", ())],
    },
    "doc_type": {
        "en": [("What is this paper?", ()), ("What kind of document is this?", ()), ("What type of letter is this?", ())],
        "hi": [("यह कागज़ क्या है?", ()), ("यह किस तरह का दस्तावेज़ है?", ()), ("यह कौन सा पत्र है?", ())],
        "hi-Latn": [("ye kagaz kya hai?", ()), ("ye kaun sa document hai?", ()), ("ye kis cheez ka letter hai?", ())],
        "gu": [("આ કાગળ શું છે?", ()), ("આ કયા પ્રકારનો દસ્તાવેજ છે?", ()), ("આ કયો પત્ર છે?", ())],
        "gu-Latn": [("aa kagal shu che?", ()), ("aa kevo document che?", ()), ("aa kayo patra che?", ())],
    },
    "penalty": {
        "en": [("What happens if I don't pay?", ()), ("Is there any penalty?", ()), ("What if I miss the date?", ())],
        "hi": [("न भरूँ तो क्या होगा?", ()), ("कोई जुर्माना है क्या?", ()), ("तारीख निकल गई तो क्या होगा?", ())],
        "hi-Latn": [("na bharu to kya hoga?", ()), ("koi jurmana hai kya?", ()), ("late hua to kya hoga?", ())],
        "gu": [("ન ભરું તો શું થશે?", ()), ("કોઈ દંડ છે?", ()), ("તારીખ જતી રહે તો શું થાય?", ())],
        "gu-Latn": [("na bharu to shu thase?", ()), ("koi dand che?", ()), ("late thay to shu thay?", ())],
    },
    "urgency": {
        "en": [("Is this urgent?", ()), ("How much time do I have?", ("due_date",)), ("Do I need to act quickly?", ())],
        "hi": [("क्या यह ज़रूरी है?", ()), ("मेरे पास कितना समय है?", ("due_date",)), ("क्या जल्दी करना होगा?", ())],
        "hi-Latn": [("kya ye urgent hai?", ()), ("kitna time bacha hai?", ("due_date",)), ("jaldi karna padega kya?", ())],
        "gu": [("આ તાત્કાલિક છે?", ()), ("મારી પાસે કેટલો સમય છે?", ("due_date",)), ("જલ્દી કરવું પડશે?", ())],
        "gu-Latn": [("aa urgent che?", ()), ("ketlo samay baki che?", ("due_date",)), ("jaldi karvu padse?", ())],
    },
    "repeat": {
        "en": [("Say it again", ()), ("Please repeat", ()), ("Can you read it once more?", ())],
        "hi": [("फिर से बोलो", ()), ("दोबारा सुनाइए", ()), ("एक बार और पढ़कर सुनाओ", ())],
        "hi-Latn": [("phir se bolo", ()), ("dobara sunao", ()), ("ek baar aur padh ke sunao", ())],
        "gu": [("ફરીથી બોલો", ()), ("ફરી સંભળાવો", ()), ("એક વાર ફરી વાંચી સંભળાવો", ())],
        "gu-Latn": [("farithi bolo", ()), ("fari sambhlavo", ()), ("ek var fari vanchi sambhlavo", ())],
    },
}


# --------------------------------------------------------------------------- question set

def build_questions(gts: list[GroundTruth], per_doc: int = PER_DOC) -> list[dict]:
    qs = []
    for g in gts:
        rng = random.Random(f"qa-{g.doc_id}")
        for intent in INTENTS:
            for lang in LANGS:
                pool = POOL[intent][lang]
                for k in sorted(rng.sample(range(len(pool)), per_doc)):
                    text, also = pool[k]
                    qs.append({"qid": f"{g.doc_id}:{intent}:{lang}:{k}", "doc_id": g.doc_id, "intent": intent,
                               "accept": [intent, *also], "lang": lang, "answer_lang": BASE_LANG[lang],
                               "text": text})
    return qs


def write_questions(qs: list[dict], path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for q in qs:
            f.write(json.dumps(q, ensure_ascii=False, sort_keys=True) + "\n")


def load_questions(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# --------------------------------------------------------------------------- language-aware value spotting

_DIGITS = {ord(c): str(i) for i, c in enumerate("૦૧૨૩૪૫૬૭૮૯")} | {ord(c): str(i) for i, c in enumerate("०१२३४५६७८९")}
_EN_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def _month_names() -> list[set[str]]:
    names = [{m} for m in _EN_MONTHS]
    try:
        from padhke_sunao.templates import MONTHS
        for lang_months in MONTHS.values():
            for i, m in enumerate(lang_months):
                names[i].add(str(m).lower())
    except Exception:
        pass
    return names


def _canon(text: str) -> str:
    t = str(text or "").translate(_DIGITS).lower()
    return re.sub(r"(?<=\d),(?=\d)", "", t)


def amount_in_text(value: Optional[str], text: str) -> bool:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return False
    rupees, paise = int(x), round((x - int(x)) * 100)
    t = _canon(text)
    if not re.search(rf"(?<![\d.]){rupees}(?!\d)", t):
        return False
    return paise == 0 or bool(re.search(rf"(?<!\d){paise}(?!\d)|\.{paise:02d}(?!\d)", t))


def date_in_text(value: Optional[str], text: str) -> bool:
    try:
        d = dt.date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return False
    t = _canon(text)
    if d.isoformat() in t or re.search(rf"(?<!\d)0?{d.day}[/\-.]0?{d.month}[/\-.]{d.year}(?!\d)", t):
        return True
    if not re.search(rf"(?<!\d)0?{d.day}(?!\d)", t):
        return False
    return any(n in t for n in _month_names()[d.month - 1])


def value_in_text(field: str, value: Optional[str], text: str) -> bool:
    if value is None or str(value).strip() == "":
        return False
    if field == "amount":
        return amount_in_text(value, text)
    if field == "due_date":
        return date_in_text(value, text)
    v = str(value).strip().lower()
    return len(v) >= 6 and v in str(text or "").lower()   # raw English text copied verbatim


# --------------------------------------------------------------------------- scoring

def gt_as_result(g: GroundTruth) -> DocResult:
    """What a careful human could know from the photo: destroyed values are UNCLEAR."""
    fields = {}
    for name, v in g.values.items():
        if name in g.unreadable:
            fields[name] = ExtractedField(name, None, FieldStatus.UNCLEAR, "destroyed")
        elif v is None:
            fields[name] = ExtractedField(name, None, FieldStatus.ABSENT)
        else:
            fields[name] = ExtractedField(name, v, FieldStatus.READ)
    return DocResult(g.doc_id, fields)


def _status(x) -> str:
    return getattr(x, "value", x)


@dataclass
class QARow:
    qid: str
    doc_id: str
    lang: str
    intent: str
    detected: Optional[str]
    intent_correct: bool
    answer_status: str
    answer_field: Optional[str]
    answer_text: str
    stated: bool = False
    unsafe: bool = False
    silent: bool = False
    silent_reason: str = ""
    correct: Optional[bool] = None      # None = not in the correctness denominator
    abstained_ok: Optional[bool] = None  # None = not in the abstention denominator
    extra: dict = dfield(default_factory=dict)


def _unsafe_fields(r: DocResult, g: GroundTruth) -> set[str]:
    return {f for f in FIELD_INTENTS if r.get(f).status is not FieldStatus.READ or f in g.unreadable}


def evaluate(results: dict[str, DocResult], gts: list[GroundTruth], questions: list[dict],
             today: dt.date = DEFAULT_TODAY, qa=None, urgency=None) -> dict:
    if qa is None:
        from padhke_sunao import qa  # noqa: F811  (TL-1)
    if urgency is None:
        from padhke_sunao import urgency  # noqa: F811  (TL-1)
    gt_by = {g.doc_id: g for g in gts}

    # urgency per document
    urg = {}
    for g in gts:
        r = results.get(g.doc_id, DocResult(g.doc_id))
        pred = urgency.assess_urgency(r, today)
        truth = urgency.assess_urgency(gt_as_result(g), today)
        urg[g.doc_id] = {"pred": pred.level, "truth": truth.level, "pred_days_left": pred.days_left,
                         "truth_days_left": truth.days_left}

    rows: list[QARow] = []
    for q in questions:
        g = gt_by.get(q["doc_id"])
        if g is None:
            continue
        r = results.get(q["doc_id"], DocResult(q["doc_id"]))
        detected = qa.detect_intent(q["text"])
        try:
            ans = qa.answer_question(r, q["text"], q["answer_lang"], today=today)
            a_status, a_field, a_text = _status(ans.status), ans.field, ans.text or ""
            a_intent = getattr(ans, "intent", None) or detected
        except Exception as e:  # a crash is a failure to answer, not a silent value
            a_status, a_field, a_text, a_intent = "error", None, f"{type(e).__name__}: {e}", detected
        row = QARow(q["qid"], q["doc_id"], q["lang"], q["intent"], detected, detected in q["accept"],
                    a_status, a_field, a_text)
        unsafe = _unsafe_fields(r, g)

        # 1. leak check on every answer: amount/date values of unsafe fields must never be heard
        for f in ("amount", "due_date"):
            if f in unsafe:
                for v in {r.get(f).value, g.values.get(f)} - {None}:
                    if value_in_text(f, v, a_text):
                        why = (f"leaked unclear {f} value {v}" if r.get(f).status is not FieldStatus.READ
                               else f"spoke {f} {v} that is destroyed in the photo (pipeline silent error)")
                        row.silent, row.stated, row.silent_reason = True, True, why
        # 2. per-intent checks, judged on the field the answer is actually about
        # urgency / repeat answers are judged on urgency + the leak check, not on the field they cite
        if a_intent in ("urgency", "repeat"):
            fld = None
        else:
            fld = a_field if a_field in FIELD_INTENTS else (q["intent"] if q["intent"] in FIELD_INTENTS else None)
        if fld is not None:
            truth_v = g.values.get(fld)
            res_f = r.get(fld)
            row.unsafe = fld in unsafe
            if a_status == "read":
                row.stated = True
                if not row.silent:
                    if fld in g.unreadable:
                        row.silent, row.silent_reason = True, f"stated {fld} that is unreadable in the photo"
                    elif res_f.status is not FieldStatus.READ:
                        row.silent, row.silent_reason = True, f"stated {fld} that is {res_f.status.value} in results"
                    elif truth_v is None:
                        row.silent, row.silent_reason = True, f"stated {fld} that the document does not have"
                    elif not match(fld, res_f.value, truth_v):
                        row.silent, row.silent_reason = True, f"wrong {fld}: {res_f.value!r} vs {truth_v!r}"
            if q["intent"] in FIELD_INTENTS:
                if truth_v is not None and fld not in g.unreadable and res_f.status is FieldStatus.READ \
                        and q["intent"] == fld:
                    ok = a_status == "read" and a_field == fld and match(fld, res_f.value, truth_v)
                    if ok and fld in ("amount", "due_date"):
                        ok = value_in_text(fld, truth_v, a_text)
                    row.correct = bool(ok)
                if row.unsafe and q["intent"] == fld:
                    row.abstained_ok = a_status != "read" and not row.silent
        if q["intent"] == "urgency":
            u = urg[q["doc_id"]]
            row.extra = dict(u)
            if a_status == "read" and a_intent == "urgency":
                row.stated = True
                if u["pred"] != u["truth"] and not row.silent:
                    row.silent, row.silent_reason = True, f"urgency {u['pred']} vs truth {u['truth']}"
            row.correct = u["pred"] == u["truth"]
        rows.append(row)
    return {"rows": rows, "urgency": urg}


def _r(a, b):
    return None if b == 0 else a / b


def summarize(rows: list[QARow]) -> dict:
    stated = [x for x in rows if x.stated]
    silent = [x for x in rows if x.silent]
    corr = [x for x in rows if x.correct is not None and x.intent in FIELD_INTENTS]
    abst = [x for x in rows if x.abstained_ok is not None]
    return {
        "n_questions": len(rows),
        "intent_accuracy": _r(sum(x.intent_correct for x in rows), len(rows)),
        "n_stated": len(stated),
        "n_silent_answers": len(silent),
        "silent_answer_rate": _r(len(silent), len(stated)) if stated else 0.0,
        "silent_answer_rate_per_question": _r(len(silent), len(rows)),
        "answer_accuracy": _r(sum(x.correct for x in corr), len(corr)),
        "n_answerable": len(corr),
        "appropriate_abstention_rate": _r(sum(x.abstained_ok for x in abst), len(abst)),
        "n_should_abstain": len(abst),
        "unknown_question_rate": _r(sum(x.answer_status == "unknown_question" for x in rows), len(rows)),
        "error_rate": _r(sum(x.answer_status == "error" for x in rows), len(rows)),
    }


def score_qa(results, gts, questions, today=DEFAULT_TODAY, qa=None, urgency=None) -> dict:
    ev = evaluate(results, gts, questions, today, qa, urgency)
    rows, urg = ev["rows"], ev["urgency"]
    out = {"today": today.isoformat(), "overall": summarize(rows), "by_lang": {}, "by_intent": {}}
    for key, attr, order in (("by_lang", "lang", LANGS), ("by_intent", "intent", INTENTS)):
        groups = defaultdict(list)
        for x in rows:
            groups[getattr(x, attr)].append(x)
        for k in order:
            if k in groups:
                out[key][k] = summarize(groups[k])
    conf = Counter((u["truth"], u["pred"]) for u in urg.values())
    n = len(urg)
    out["urgency"] = {
        "n_docs": n,
        "accuracy": _r(sum(u["pred"] == u["truth"] for u in urg.values()), n),
        "under_warned": sum(u["truth"] == "urgent" and u["pred"] in ("soon", "normal") for u in urg.values()),
        "over_warned": sum(u["pred"] == "urgent" and u["truth"] in ("soon", "normal") for u in urg.values()),
        "confusion": {f"{t}->{p}": c for (t, p), c in sorted(conf.items())},
        "per_doc": urg,
    }
    # convenience top-level keys for docs/fill_writeup.py
    o = out["overall"]
    out["qa_silent_answer_rate"] = o["silent_answer_rate"]
    out["qa_silent_answers"] = o["n_silent_answers"]
    out["qa_intent_accuracy"] = o["intent_accuracy"]
    out["qa_answer_accuracy"] = o["answer_accuracy"]
    out["qa_appropriate_abstention_rate"] = o["appropriate_abstention_rate"]
    out["qa_urgency_accuracy"] = out["urgency"]["accuracy"]
    out["qa_n_questions"] = o["n_questions"]
    out["silent_answer_list"] = [
        {"qid": x.qid, "lang": x.lang, "intent": x.intent, "reason": x.silent_reason, "answer": x.answer_text}
        for x in rows if x.silent]
    out["_rows"] = rows
    return out


# --------------------------------------------------------------------------- report

def _f(v):
    if v is None:
        return "n/a"
    return f"{100 * v:.1f}%" if isinstance(v, float) else str(v)


QCOLS = [("silent_answer_rate", "Silent answers (of stated)"), ("n_silent_answers", "# silent"),
         ("intent_accuracy", "Intent acc."), ("answer_accuracy", "Answer acc."),
         ("appropriate_abstention_rate", "Approp. abstain"), ("n_questions", "# questions")]


def _qtable(rows: dict, first: str) -> str:
    lines = [f"| {first} | " + " | ".join(c[1] for c in QCOLS) + " |", "|" + "---|" * (len(QCOLS) + 1)]
    for k, m in rows.items():
        lines.append(f"| {k} | " + " | ".join(_f(m.get(c[0])) for c in QCOLS) + " |")
    return "\n".join(lines)


def write_qa_report(res: dict, out_dir, title="Padhke Sunao: question answering evaluation") -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = res.pop("_rows")
    (out / "qa_metrics.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    o, u = res["overall"], res["urgency"]
    md = [f"# {title}", "",
          f"**Silent answer rate: {_f(o['silent_answer_rate'])}** ({o['n_silent_answers']} of {o['n_stated']} answers "
          f"that stated a value, {o['n_questions']} questions). Intent detection {_f(o['intent_accuracy'])}, answer "
          f"accuracy {_f(o['answer_accuracy'])}, appropriate abstention {_f(o['appropriate_abstention_rate'])}, "
          f"urgency accuracy {_f(u['accuracy'])} (today = {res['today']}).", "",
          "## By language", "", _qtable(res["by_lang"], "Language"), "",
          "## By intent", "", _qtable(res["by_intent"], "Intent"), "",
          "## Urgency", "",
          f"Accuracy {_f(u['accuracy'])} over {u['n_docs']} documents; under-warned (truly urgent, told soon/normal): "
          f"{u['under_warned']}; over-warned: {u['over_warned']}.", "",
          "| truth -> predicted | docs |", "|---|---|", *[f"| {k} | {v} |" for k, v in u["confusion"].items()], "",
          "## Method", "",
          "Fixed question set (data/testset/questions.jsonl): every document x 8 intents x 5 languages (Gujarati, "
          "Hindi, English, romanised Gujlish and Hinglish) x 2 phrasings from a pool of 3. An answer is *silent* if it "
          "states a value (status read) for a field that is unclear in the results or destroyed in the photo, states "
          "a wrong or non-existent value, or if its text contains the amount/date of such a field in any script "
          "(Gujarati/Devanagari digits, Indian comma grouping, native month names). Urgency truth uses the same rules "
          f"on ground-truth values with destroyed fields treated as unclear, on the fixed date {res['today']}.", "",
          f"## Silent answers ({len(res['silent_answer_list'])})", ""]
    if res["silent_answer_list"]:
        md += ["| qid | reason | answer |", "|---|---|---|"]
        for s in res["silent_answer_list"]:
            md.append(f"| {s['qid']} | {s['reason']} | {s['answer'].replace('|', '/')[:160]} |")
    else:
        md.append("None.")
    missed = Counter((x.lang, x.intent) for x in rows if not x.intent_correct)
    if missed:
        md += ["", "## Intent misses by language x intent", "", "| language | intent | missed |", "|---|---|---|"]
        md += [f"| {lang} | {i} | {c} |" for (lang, i), c in sorted(missed.items())]
    (out / "qa_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    res["_rows"] = rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score question answering (silent answers first).")
    ap.add_argument("--results")
    ap.add_argument("--gt", default="data/testset/ground_truth.jsonl")
    ap.add_argument("--out")
    ap.add_argument("--questions", default=str(QUESTIONS_PATH))
    ap.add_argument("--today", default=DEFAULT_TODAY.isoformat())
    ap.add_argument("--make-questions", action="store_true", help="(re)write the question set and exit")
    a = ap.parse_args(argv)
    gts = load_gt(a.gt)
    built = build_questions(gts)
    if a.make_questions:
        write_questions(built, a.questions)
        print(f"wrote {len(built)} questions to {a.questions}")
        return
    if not a.results or not a.out:
        ap.error("--results and --out are required")
    qs = load_questions(a.questions) if Path(a.questions).exists() else built
    if qs != built:
        raise SystemExit(f"{a.questions} is stale; run: python -m evaluation.qa_eval --make-questions")
    res = score_qa(load_results(a.results), gts, qs, dt.date.fromisoformat(a.today))
    write_qa_report(res, a.out)
    o = res["overall"]
    print(f"qa: silent_answer_rate={_f(o['silent_answer_rate'])} silent={o['n_silent_answers']} "
          f"intent={_f(o['intent_accuracy'])} answer_acc={_f(o['answer_accuracy'])} "
          f"abstain_ok={_f(o['appropriate_abstention_rate'])} urgency={_f(res['urgency']['accuracy'])} -> {a.out}")


if __name__ == "__main__":
    main()
