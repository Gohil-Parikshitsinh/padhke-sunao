"""Security regression: the demo's requirements do not allow Gradio/Pillow versions with published advisories."""
import re
from pathlib import Path

REQ = Path(__file__).resolve().parent.parent / "requirements.txt"


def _floor(pkg: str) -> tuple[int, ...]:
    for line in REQ.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        m = re.match(rf"(?i){pkg}(?:\[[^\]]*\])?\s*>=\s*([\d.]+)", line)
        if m:
            return tuple(int(x) for x in m.group(1).split("."))
    raise AssertionError(f"{pkg} has no >= floor in requirements.txt")


def test_gradio_floor():
    assert _floor("gradio") >= (6, 16)


def test_pillow_floor():
    assert _floor("pillow") >= (13, 0)
