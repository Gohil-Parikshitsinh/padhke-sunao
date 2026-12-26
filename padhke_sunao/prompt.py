"""Extraction prompt sent to Patram 1.5 together with the document photo.

The model card (https://huggingface.co/bharatgenai/Patram1.5-7B) says key-value extraction returns JSON
"with a schema you provide" and that the model can abstain / mark what is unclear. We lean on both:
we give an explicit schema and make "unclear" the required answer for anything not clearly legible.
"""
from __future__ import annotations

from padhke_sunao.schema import FIELD_NAMES, DocType

_DOC_TYPES = " | ".join(f'"{d.value}"' for d in DocType)

_FIELD_HELP = {
    "doc_type": f"what kind of document this is. value MUST be exactly one of: {_DOC_TYPES}",
    "issuer": "the organisation or office that sent it (e.g. the electricity company, bank, government department, court or advocate)",
    "amount": "the main amount the reader must pay (total payable), copied exactly as printed including any Rs./₹ sign",
    "due_date": "the last date to pay / respond / appear, copied exactly as printed",
    "action": "what the reader must do, in one short plain English sentence (e.g. 'Pay the bill', 'Submit KYC documents at the branch', 'Appear in court')",
    "penalty": "what happens if they do not act (late fee, disconnection, account freeze, legal action), short plain English",
}


def build_extraction_prompt() -> str:
    """Return the instruction text. Asks for ONLY a JSON object keyed by FIELD_NAMES."""
    field_lines = "\n".join(f'- "{name}": {_FIELD_HELP[name]}' for name in FIELD_NAMES)
    example = ",\n".join(
        f'  "{name}": {{"value": ..., "status": "read" | "unclear" | "absent", "reason": ...}}' for name in FIELD_NAMES
    )
    return (
        "You are reading a photographed official document (bill, bank letter, government scheme notice or legal notice) "
        "for a person who cannot read. A wrong value can cause them real harm, so accuracy matters more than completeness.\n\n"
        "Extract these fields:\n"
        f"{field_lines}\n\n"
        "For every field return an object with:\n"
        '- "value": the text exactly as printed on the page (null if not read)\n'
        '- "status": "read" only if every digit and word of the value is clearly legible; '
        '"unclear" if the field is on the page but any part is blurred, cut off, covered, smudged or uncertain; '
        '"absent" if this document does not contain the field at all\n'
        '- "reason": short explanation when status is "unclear" or "absent", otherwise null\n\n'
        "STRICT RULES:\n"
        "1. Never guess. If even one digit or word is not clearly legible, use status \"unclear\" instead of guessing.\n"
        "2. Copy amounts exactly as printed (keep commas, Rs./₹ signs, decimals). Do not compute or round.\n"
        "3. Copy dates exactly as printed. Do not reformat or change day/month order.\n"
        "4. If several amounts appear, give the total amount payable; if you cannot tell which one it is, use \"unclear\".\n"
        "5. Output ONLY one JSON object, no explanation, no markdown, using double quotes, in this shape:\n"
        "{\n"
        f"{example}\n"
        "}"
    )
