import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import note_rules

WORK = "10_Areas/학사/업무.md"


def embed_warnings(body):
    full = f"---\ntype: work\nstatus: open\n---\n\n{body}\n"
    return [m for m in note_rules.check(WORK, full) if "embed" in m]


def test_base_embed_is_allowed():
    assert embed_warnings("![[업무현황.base]]") == []
    assert embed_warnings("![[업무현황.base#진행 중]]") == []


def test_note_embed_is_still_flagged():
    assert embed_warnings("![[다른 노트]]") != []
