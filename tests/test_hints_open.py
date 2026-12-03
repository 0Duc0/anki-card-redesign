"""'Always show hints': a switch in the card template; notes stay as they are."""
import pytest

import deckupdate
import hints as H
import runner
from cn_templates import build_cn_templates
from conftest import CHROME, make_collection, model_dict, visible_text


@pytest.fixture
def col(tmp_path):
    col, nids = make_collection(tmp_path / "t.anki2")
    nt = col.models.by_name(model_dict()["name"])
    col.models.update_dict(build_cn_templates(nt))
    yield col, nids
    col.close()


def _card3_with_hints(col, nids):
    note = col.get_note(nids["gaoxing"])
    key = next(k for k in note.keys() if "MeaningPrompt" in k or k == "ProductionPrompt")
    note[key] = note[key] + H.hints_block(["Also: glad; pleased"], H.not_hint(["开心"])) + H.END
    col.update_note(note)
    return {c.ord: c for c in note.cards()}[2]


def test_switch_is_idempotent_and_reversible():
    qfmt = '<main class="cr cr-cn cr-front">x</main>'
    on = H.set_open(qfmt, True)
    assert H.OPEN_CLASS in on and on.count("data-cr-hints-open") == 2
    assert H.set_open(on, True) == on
    assert H.set_open(on, False) == qfmt
    assert H.set_open("<div>not our layout</div>", True) == "<div>not our layout</div>"


def test_notes_unchanged_and_layout_stays_current(col, monkeypatch):
    col, nids = col
    before = {nid: col.get_note(nid).fields for nid in nids.values()}
    assert runner.set_hints_open(col, "cn", True)
    model = runner.find_model(col, "cn")
    assert H.is_open(model) and all(H.OPEN_CLASS in t["qfmt"] for t in model["tmpls"])
    assert {nid: col.get_note(nid).fields for nid in nids.values()} == before
    # a later layout run builds the same templates, so deck updates don't undo or redo the switch
    monkeypatch.setattr(runner, "hints_open", lambda lang: True)
    assert not deckupdate.layout_needed(col, "cn")
    monkeypatch.setattr(runner, "hints_open", lambda lang: False)
    assert deckupdate.layout_needed(col, "cn")
    assert runner.set_hints_open(col, "cn", False) and not H.is_open(runner.find_model(col, "cn"))
    assert not deckupdate.layout_needed(col, "cn")


@pytest.mark.skipif(not CHROME, reason="needs Chrome")
def test_hints_are_visible_without_clicking(col):
    col, nids = col
    card = _card3_with_hints(col, nids)
    css = runner.find_model(col, "cn")["css"]
    closed = visible_text(f"<style>{css}</style>{card.question(reload=True)}")
    runner.set_hints_open(col, "cn", True)
    card = col.get_card(card.id)
    opened = visible_text(f"<style>{css}</style>{card.question(reload=True)}")
    hint_lines = [line for line in opened.splitlines() if line.strip() and line not in closed]
    assert "Hints" in closed and "Hints" not in opened
    assert hint_lines, (closed, opened)
