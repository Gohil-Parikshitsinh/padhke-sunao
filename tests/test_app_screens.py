"""Phone screens (Result / Show to someone / Chat), chat Q&A loop and MCP tools. No GPU, no network.

The hard rule tested everywhere: an UNCLEAR field never shows a value - not in a view, not in a chat answer, not in a
tool result (TL-1 keeps the demoted value in results.jsonl, so we check it is stripped on the way out).
"""
import copy
import json
import re
from datetime import date
from pathlib import Path

import pytest

import _tl1_stubs
from app import docview, mcp_tools, screens
from app.cache import load_cache
from padhke_sunao.schema import FieldStatus

_tl1_stubs.install()  # TEMPORARY until TL-1's urgency/qa are on main (no-op once they are)

REPO = Path(__file__).resolve().parent.parent
SAMPLE = REPO / "data" / "kaggle_results_sample"
TODAY = date(2027, 1, 24)
QUESTIONS = {  # one plain question per intent
    "amount": "How much do I have to pay?",
    "due_date": "What is the last date?",
    "action": "What should I do?",
    "issuer": "Who sent this?",
    "penalty": "What happens if I miss it?",
    "doc_type": "What is this paper?",
}


@pytest.fixture(scope="module")
def cache():
    return load_cache(SAMPLE)


def _with_hidden_value(doc):
    """A copy of the doc whose amount is UNCLEAR but still carries a value + a reason with a number (worst case)."""
    d = copy.deepcopy(doc)
    f = d.result.fields["amount"]
    f.status, f.value, f.reason = FieldStatus.UNCLEAR, "98765.00", "failed verification: second reading gave 98760.00"
    d.summaries = {}
    return d


def _forbidden(doc) -> set[str]:
    """Strings that would reveal an unclear field's (hidden) value in any language."""
    bad = set()
    read_vals = {f.value for f in doc.result.fields.values() if f.status is FieldStatus.READ and f.value}
    for name, f in doc.result.fields.items():
        if f.status is not FieldStatus.UNCLEAR:
            continue
        cands = set(re.findall(r"\d[\d,]*\.\d\d|\d{3,}", f.reason or ""))
        if f.value:
            cands.add(f.value)
            for lang in docview.LANGS:
                cands.add(docview.display_value(name, f.value, lang))
            if name == "amount":
                cands.add(f.value.split(".")[0])
        bad |= {c for c in cands if c and c not in read_vals and len(c) >= 3}
    return bad


def _all_outputs(doc, today=TODAY):
    """Every string a person or agent could see for this doc: 3 views x 3 languages + chat answers + tool results."""
    outs = []
    for lang in docview.LANGS:
        v = docview.build(doc, lang, today)
        hist = screens.chat_start(v)
        from padhke_sunao.qa import answer_question, suggested_questions

        for q in list(QUESTIONS.values()) + list(suggested_questions(doc.result, lang)):
            ans = answer_question(doc.result, q, lang, today=today)
            hist += [{"role": "user", "text": q}, screens.answer_message(v, ans)]
            outs.append(ans.text)
        outs += [screens.result_screen(v), screens.show_screen(v, done_href="#"), screens.chat_screen(v, hist)]
    return outs


def test_views_render_for_every_sample_doc_and_language(cache):
    assert len(cache.docs) == 40
    for doc in cache.docs:
        for lang in docview.LANGS:
            v = docview.build(doc, lang, TODAY)
            r = screens.result_screen(v)
            s = screens.show_screen(v, done_href="#")
            c = screens.chat_screen(v, screens.chat_start(v))
            assert 'data-view="result"' in r and 'data-view="show"' in s and 'data-view="chat"' in c
            assert v.summary and html_unescape_in(v.summary, r)
            for title in docview.CHECK_TITLES:
                assert title in s
            # show-to-someone lists ONLY the unclear fields as amber cards
            assert s.count('class="ps-ucard"') == len(v.unclear)
            assert r.count("ps-fcard unclear") == len(v.unclear)


def html_unescape_in(text, page):
    import html

    return text in html.unescape(page)


def test_states_on_the_urgent_doc_with_failed_verification(cache):
    v = docview.build(cache.by_id("ps_009"), "gu", TODAY)
    assert v.urgency_level == "urgent" and v.urgency_days == 3 and v.urgency_label
    assert v.unclear == ["amount"] and "due_date" in v.verified
    r = screens.result_screen(v)
    assert "✓ Read twice" in r and "Unclear" in r and "not guessed" in r and "ps-urg urgent" in r
    s = screens.show_screen(v, done_href="#")
    assert "The app could not read this. It did not guess." in s and "Already read clearly" in s
    assert "ps-zoom" in s  # zoomable photo of the paper


def test_unclear_values_never_leak_anywhere(cache):
    docs = [d for d in cache.docs if any(f.status is FieldStatus.UNCLEAR for f in d.result.fields.values())]
    docs.append(_with_hidden_value(cache.by_id("ps_001")))
    checked = 0
    for doc in docs:
        bad = _forbidden(doc)
        mcp_tools.configure(type(cache)(cache.root, [doc], cache.metrics, cache.run_info), TODAY)
        outs = _all_outputs(doc) + [json.dumps(x, ensure_ascii=False) for x in (
            mcp_tools.list_documents(), mcp_tools.get_document(doc.doc_id), mcp_tools.get_document(doc.doc_id, "gu"),
            *(mcp_tools.ask(doc.doc_id, q) for q in QUESTIONS.values()))]
        for out in outs:
            out = re.sub(r"data:[^\"]+", "", out)  # embedded image/audio bytes are not text
            for b in bad:
                assert b not in out, f"{doc.doc_id}: unclear value {b!r} leaked into: {out[:200]}"
        checked += len(bad) > 0
    assert checked >= 2  # ps_009 (TL-1 kept the demoted 512.00) + the synthetic worst case


def test_chat_loop_answers_each_intent(cache):
    from padhke_sunao.qa import INTENTS, answer_question, suggested_questions

    doc = cache.by_id("ps_009")
    v = docview.build(doc, "en", TODAY)
    hist = screens.chat_start(v)
    for intent, q in QUESTIONS.items():
        if intent not in INTENTS:
            continue
        ans = answer_question(doc.result, q, "en", today=TODAY)
        assert ans.intent == intent, (q, ans)
        assert ans.status in ("read", "unclear", "absent")
        hist += [{"role": "user", "text": q}, screens.answer_message(v, ans)]
    page = screens.chat_screen(v, hist)
    assert "Read twice from the paper" in page  # due_date answer was verified
    assert "Unclear on the paper" in page       # amount answer was not guessed
    assert suggested_questions(doc.result, "gu")
    unknown = answer_question(doc.result, "Will it rain tomorrow?", "en", today=TODAY)
    assert unknown.status == "unknown_question"


def test_mcp_tool_shapes(cache):
    mcp_tools.configure(cache, TODAY)
    docs = mcp_tools.list_documents()
    assert len(docs) == 40
    assert set(docs[0]) == {"doc_id", "doc_type", "urgency", "unclear_fields", "do_not_act_on"}
    assert set(docs[0]["urgency"]) == {"level", "days_left", "label"}
    g = mcp_tools.get_document("ps_009", lang="gu")
    for k in ("doc_id", "doc_type", "fields", "summary", "urgency", "verified_fields", "unclear_fields",
              "do_not_act_on", "instruction"):
        assert k in g
    amount = next(f for f in g["fields"] if f["name"] == "amount")
    assert amount["status"] == "unclear" and amount["value"] is None and amount["display_value"] is None
    assert amount["reason"] and "5120" not in amount["reason"]
    assert g["do_not_act_on"] == ["amount"] and "due_date" in g["verified_fields"]
    assert "Do not guess" in g["instruction"]
    a = mcp_tools.ask("ps_009", "What is the last date?")
    assert {"text", "intent", "field", "status", "verified_twice", "do_not_act_on"} <= set(a)
    assert a["status"] == "read" and a["verified_twice"] is True
    assert "error" in mcp_tools.get_document("nope") and "error" in mcp_tools.ask("nope", "x")
    r = mcp_tools.read_document("/tmp/x.jpg")
    assert "error" in r and "--live" in r["error"]
    for fn in mcp_tools.TOOLS:  # typed params + docstrings: what Gradio's MCP server turns into tool schemas
        assert fn.__doc__ and all(p.annotation is not p.empty for p in __import__("inspect").signature(fn).parameters.values())


def test_today_comes_from_run_info(cache):
    assert docview.cache_today(cache) == TODAY
    blank = type(cache)(cache.root, cache.docs, {}, {})
    assert docview.cache_today(blank, date(2030, 1, 1)) == date(2030, 1, 1)


def test_safe_reason_strips_values():
    assert docview.safe_reason("failed verification: second reading gave 5120.00") == \
        "read twice, the two readings did not agree"
    assert "16" not in docview.safe_reason("failed rule: amount 16,00 ambiguous")
    assert docview.safe_reason(None) == "could not be read"


def test_gradio_ui_builds_and_registers_agent_tools(cache):
    gr = pytest.importorskip("gradio")
    from app.demo import build_ui

    mcp_tools.configure(cache, TODAY)
    ui = build_ui(cache, today=TODAY)
    assert isinstance(ui, gr.Blocks)
    names = {getattr(fn, "api_name", None) for fn in ui.fns.values()}
    assert {"list_documents", "get_document", "ask", "read_document"} <= names
