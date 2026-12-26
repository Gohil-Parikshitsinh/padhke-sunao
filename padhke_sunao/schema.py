"""Shared data contract for Padhke Sunao. ALL teams build against this file.

Changing it needs PM approval (it is the interface between pipeline, eval and app).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class FieldStatus(str, Enum):
    READ = "read"        # model read it and we trust it
    UNCLEAR = "unclear"  # present on the page but not reliably readable -> app must say so
    ABSENT = "absent"    # this document type does not contain the field


class DocType(str, Enum):
    ELECTRICITY_BILL = "electricity_bill"
    BANK_LETTER = "bank_letter"
    SCHEME_NOTICE = "scheme_notice"
    LEGAL_NOTICE = "legal_notice"
    UNKNOWN = "unknown"


# The fields we extract from every document. Order matters for the spoken summary.
FIELD_NAMES = ("doc_type", "issuer", "amount", "due_date", "action", "penalty")


@dataclass
class ExtractedField:
    name: str
    value: Optional[str]          # normalized: amount "1240.00", date "YYYY-MM-DD", others free text (English)
    status: FieldStatus
    reason: Optional[str] = None  # why UNCLEAR (e.g. "blurred", "failed rule: due date in the past")


@dataclass
class DocResult:
    doc_id: str
    fields: dict[str, ExtractedField] = field(default_factory=dict)
    raw_model_output: Optional[str] = None
    latency_s: Optional[float] = None

    def get(self, name: str) -> ExtractedField:
        return self.fields.get(name, ExtractedField(name, None, FieldStatus.ABSENT))

    def to_dict(self) -> dict:
        d = asdict(self)
        for f in d["fields"].values():
            f["status"] = f["status"].value if isinstance(f["status"], FieldStatus) else f["status"]
        return d

    @staticmethod
    def from_dict(d: dict) -> "DocResult":
        fields = {
            k: ExtractedField(v["name"], v.get("value"), FieldStatus(v["status"]), v.get("reason"))
            for k, v in d.get("fields", {}).items()
        }
        return DocResult(d["doc_id"], fields, d.get("raw_model_output"), d.get("latency_s"))


@dataclass
class GroundTruth:
    """Written by the synthetic generator (TL-2). `unreadable` lists fields deliberately destroyed by degradation."""
    doc_id: str
    values: dict[str, Optional[str]]          # field -> correct normalized value, None if absent for this doc type
    unreadable: list[str] = field(default_factory=list)
    degradation: Optional[str] = None         # e.g. "blur:6", "crop:amount", None for clean
    image_path: str = ""
