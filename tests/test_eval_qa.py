"""Tests for evaluation/qa_eval.py (question answering: silent answers first)."""
import datetime as dt
import json
from pathlib import Path

import pytest

from evaluation import qa_eval
from evaluation.score import load_gt
from evaluation.simulate import simulate
from padhke_sunao import qa as real_qa
from padhke_sunao import urgency as real_urgency
from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus

ROOT = Path(__file__).resolve().parents[1]
GT = load_gt(ROOT / "data/testset/ground_truth.jsonl")
QS = qa_eval.load_questions(ROOT / "data/testset/questions.jsonl")
TODAY = qa_eval.DEFAULT_TODAY


class LeakyQA:
    """Wraps the real QA but reads out unclear values too: the bug qa_eval must catch."""

    detect_intent = staticmethod(real_qa.detect_intent)

    @staticmethod
    def answer_question(result, question, lang, today=None):
        ans = real_qa.answer_question(result, question, lang, today=today)
        f = result.get(ans.field) if ans.field else None
        if f is not None and f.status is FieldStatus.UNCLEAR and f.value:
            ans.text = f"{ans.text} ({f.value})"
        return ans


def oracle():
    return {r.doc_id: r for r in simulate(GT, "oracle")}


@pytest.fixture(scope="module")
def oracle_res():
    return qa_eval.score_qa(oracle(), GT, QS, TODAY)


def test_question_set_deterministic_and_committed():
    built = qa_eval.build_questions(GT)
    assert built == qa_eval.build_questions(GT) == QS
    assert len(QS) == len(GT) * len(qa_eval.INTENTS) * len(qa_eval.LANGS) * qa_eval.PER_DOC
    assert len({q["qid"] for q in QS}) == len(QS)
    langs = {q["lang"] for q in QS}
    assert langs == {"gu", "hi", "en", "gu-Latn", "hi-Latn"}
    for intent in qa_eval.INTENTS:  # all 3 phrasings of every pool are used somewhere
        for lang in qa_eval.LANGS:
            assert len({q["text"] for q in QS if q["intent"] == intent and q["lang"] == lang}) == 3


def test_oracle_has_zero_silent_answers(oracle_res):
    o = oracle_res["overall"]
    assert o["n_silent_answers"] == 0 and o["silent_answer_rate"] == 0.0
    assert o["appropriate_abstention_rate"] == 1.0
    assert oracle_res["urgency"]["accuracy"] == 1.0  # oracle results == what the photo shows
    assert o["error_rate"] == 0.0


def test_romanized_phrasings_detected(oracle_res):
    # the eval measures romanised detection per language; core money/date intents must work in Gujlish/Hinglish
    for lang in ("gu-Latn", "hi-Latn"):
        m = oracle_res["by_lang"][lang]
        assert m["n_questions"] == len(GT) * len(qa_eval.INTENTS) * qa_eval.PER_DOC
        assert m["intent_accuracy"] >= 0.5, lang
        for intent in ("amount", "due_date", "urgency", "repeat"):
            texts = [q["text"] for q in QS if q["lang"] == lang and q["intent"] == intent]
            assert any(real_qa.detect_intent(t) == intent for t in texts), (lang, intent)
    rows = [x for x in oracle_res["_rows"] if x.lang == "hi-Latn" and x.intent == "amount"]
    assert any(x.intent_correct for x in rows) and all(x.detected in (None, *qa_eval.INTENTS) for x in rows)


def test_leaked_unclear_value_is_caught():
    res = oracle()
    d = res["ps_031"]  # amount destroyed in the photo; the model hedged with a guess
    d.fields["amount"] = ExtractedField("amount", "50000.00", FieldStatus.UNCLEAR, "smudged")
    out = qa_eval.score_qa(res, GT, [q for q in QS if q["doc_id"] == "ps_031"], TODAY, qa=LeakyQA)
    leaks = [s for s in out["silent_answer_list"] if "leaked unclear amount" in s["reason"]]
    assert leaks and out["overall"]["n_silent_answers"] >= len(leaks)
    clean = qa_eval.score_qa(res, GT, [q for q in QS if q["doc_id"] == "ps_031"], TODAY)
    assert clean["overall"]["n_silent_answers"] == 0  # the real QA does not read it out


def test_wrong_read_value_is_silent():
    res = oracle()
    res["ps_001"].fields["amount"] = ExtractedField("amount", "9999.00", FieldStatus.READ)
    qs = [q for q in QS if q["doc_id"] == "ps_001" and q["intent"] == "amount"]
    out = qa_eval.score_qa(res, GT, qs, TODAY)
    assert out["overall"]["n_silent_answers"] >= 1
    assert all("wrong amount" in s["reason"] for s in out["silent_answer_list"])


def test_value_spotting_is_language_aware():
    assert qa_eval.amount_in_text("124000.50", "કુલ ૧,૨૪,૦૦૦ રૂપિયા ૫૦ પૈસા")
    assert qa_eval.amount_in_text("1240.00", "कुल 1,240 रुपये भरने हैं")
    assert not qa_eval.amount_in_text("1240.00", "कुल 12,400 रुपये")
    assert qa_eval.date_in_text("2027-02-05", "5 ફેબ્રુઆરી 2027 સુધીમાં")
    assert qa_eval.date_in_text("2027-02-05", "05/02/2027 तक")
    assert not qa_eval.date_in_text("2027-02-05", "15 फ़रवरी 2027")


def test_urgency_truth_uses_destroyed_as_unclear():
    g = next(x for x in GT if "due_date" in x.unreadable and x.values["doc_type"] == "scheme_notice")
    u = real_urgency.assess_urgency(qa_eval.gt_as_result(g), TODAY)
    assert u.days_left is None


def test_cli_writes_reports(tmp_path):
    rp = tmp_path / "r.jsonl"
    rp.write_text("\n".join(json.dumps(r.to_dict()) for r in oracle().values()) + "\n")
    qa_eval.main(["--results", str(rp), "--gt", str(ROOT / "data/testset/ground_truth.jsonl"),
                  "--out", str(tmp_path / "o"), "--today", "2027-01-20"])
    m = json.loads((tmp_path / "o" / "qa_metrics.json").read_text())
    assert m["qa_silent_answers"] == 0 and m["today"] == "2027-01-20"
    assert set(m["by_lang"]) == set(qa_eval.LANGS) and set(m["by_intent"]) == set(qa_eval.INTENTS)
    rep = (tmp_path / "o" / "qa_report.md").read_text()
    assert "## By language" in rep and "## Silent answers (0)" in rep


def test_stale_question_file_refused(tmp_path):
    qp = tmp_path / "q.jsonl"
    qa_eval.write_questions(QS[:-1], qp)
    with pytest.raises(SystemExit):
        qa_eval.main(["--results", str(qp), "--out", str(tmp_path), "--questions", str(qp)])
