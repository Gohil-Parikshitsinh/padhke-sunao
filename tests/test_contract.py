from padhke_sunao.schema import DocResult, ExtractedField, FieldStatus
from padhke_sunao.patram_client import MockBackend, PatramClient


def test_docresult_roundtrip():
    r = DocResult("d1", {"amount": ExtractedField("amount", "1240.00", FieldStatus.READ)})
    back = DocResult.from_dict(r.to_dict())
    assert back.get("amount").value == "1240.00"
    assert back.get("amount").status is FieldStatus.READ
    assert back.get("penalty").status is FieldStatus.ABSENT


def test_mock_client():
    c = PatramClient(MockBackend({"a.png": '{"x":1}'}))
    assert c.generate("a.png", "p") == '{"x":1}'
    assert c.generate("b.png", "p") == "{}"
