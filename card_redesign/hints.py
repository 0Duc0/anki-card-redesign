"""Shared "Hints" button for the Meaning → target-language cards (Japanese and Chinese).

The prompt keeps its text; one closed <details> "Hints" holds the other meanings, clues and a "Not: …"
line listing other words with the same English prompt. The end marker makes re-runs stable.
"""

from __future__ import annotations

import html as _html
import re
from collections import defaultdict

PP_MARK = "cr-prod"
END = f"<!--{PP_MARK}-end-->"
_TAGS = re.compile(r"<[^>]+>")
HINTS_RE = re.compile(rf'<details class="{PP_MARK}-hints">(.*?)</details>', re.S)
HINT_ITEM_RE = re.compile(rf'<div class="{PP_MARK}-hint">(.*?)</div>', re.S)


def plain(html: str) -> str:
    return " ".join(_html.unescape(_TAGS.sub(" ", html or "")).split())


def meaning_key(meaning: str) -> str:
    return plain(meaning).lower()


class MeaningIndex:
    """English prompt -> the words that have it. `group` (e.g. the reading) marks spellings of one word."""

    def __init__(self):
        self._by: dict[str, list[tuple[str, str]]] = defaultdict(list)

    def add(self, key: str, meaning: str, group: str = "") -> None:
        m = meaning_key(meaning)
        if m:
            self._by[m].append((plain(key), plain(group)))

    def others(self, key: str, meaning: str, group: str = "") -> list[str]:
        key, group = plain(key), plain(group)
        out: list[str] = []
        for k, g in self._by.get(meaning_key(meaning), ()):
            if k != key and (not group or g != group) and k not in out:
                out.append(k)
        return out


def not_hint(others: list[str], show=lambda k: k) -> str:
    shown = " · ".join(_html.escape(show(w)) for w in others[:3])
    more = f" +{len(others) - 3} more" if len(others) > 3 else ""
    return f'<div class="{PP_MARK}-hint {PP_MARK}-not">Not: {shown}{more}</div>'


def hints_block(items: list[str], not_line: str = "") -> str:
    items = [i for i in items if plain(i)]
    if not items and not not_line:
        return ""
    body = "".join(f'<div class="{PP_MARK}-hint">{i}</div>' for i in items) + not_line
    return f'<details class="{PP_MARK}-hints"><summary>Hints</summary>{body}</details>'


def previous_items(body: str) -> list[str]:
    """Hint lines (not the "Not:" line) from a prompt we built before."""
    prev = HINTS_RE.search(body)
    return HINT_ITEM_RE.findall(prev.group(1)) if prev else []


# --- "Always show hints": a switch in the card template, not in the notes ------------------------------------
# The template's <main> gets the class below plus a tiny script/style: every Hints box on the card opens,
# and its "Hints" button is hidden. Notes stay unchanged, so turning it off brings the button back.
OPEN_CLASS = "cr-hints-open"
OPEN_SNIPPET = ('<style data-cr-hints-open>.cr-hints-open .cr-prod-hints>summary{display:none}'
                '.cr-hints-open .cr-prod-hints{margin-top:10px}</style>'
                '<script data-cr-hints-open>for(const d of document.querySelectorAll(".cr-hints-open details.cr-prod-hints"))'
                'd.open=true</script>')
_OPEN_PARTS = re.compile(r'<(style|script) data-cr-hints-open>.*?</\1>', re.S)


def set_open(qfmt: str, on: bool) -> str:
    """Front template with the always-open switch on or off (idempotent)."""
    qfmt = _OPEN_PARTS.sub("", qfmt).replace(f" {OPEN_CLASS}", "")
    if on and '<main class="cr ' in qfmt:
        qfmt = qfmt.replace('<main class="cr ', f'<main class="cr {OPEN_CLASS} ', 1) + OPEN_SNIPPET
    return qfmt


def is_open(model: dict) -> bool:
    return any(OPEN_CLASS in t.get("qfmt", "") for t in model.get("tmpls", []))


# --- keep the answer out of the hints, at display time --------------------------------------------------------
# Notes made before the hints were cleaned still name the word ("e.g. 師座 (shī zuò)"). This small script on the
# Meaning → word card hides the word (both scripts) and its pinyin inside the Hints, whatever the note holds.
# Canonical field names; the template builder maps them to the user's names.
MASK_START, MASK_END = "<!--cr-mask-->", "<!--/cr-mask-->"
MASK_SNIPPET = (MASK_START +
    '<script type="text/plain" class="cr-ans">{{text:Simplified}}</script>'
    '<script type="text/plain" class="cr-ans">{{text:Traditional}}</script>'
    '<script type="text/plain" class="cr-ans">{{text:PinyinMarked}}</script>'
    '<script>(function(){var p=Array.from(document.querySelectorAll(".cr-ans")).map(function(e){return e.textContent});'
    'if(p.length<3)return;'
    'var W=[p[0],p[1]].map(function(s){return (s||"").trim()}).filter(Boolean).sort(function(x,y){return y.length-x.length});'
    'var R=(p[2]||"").split("\\u00b7").map(function(r){return r.trim().split(/\\s+/).filter(Boolean)}).filter(function(r){return r.length});'
    'var T=/[\\u0101\\u00e1\\u01ce\\u00e0\\u0113\\u00e9\\u011b\\u00e8\\u012b\\u00ed\\u01d0\\u00ec\\u014d\\u00f3\\u01d2\\u00f2\\u016b\\u00fa\\u01d4\\u00f9\\u01d6\\u01d8\\u01da\\u01dc]/i;'
    'var E=function(s){return s.replace(/[.*+?^${}()|[\\]\\\\]/g,"\\\\$&")};'
    'var P=R.map(function(r){return new RegExp("(^|[^\\\\p{L}\'])"+r.map(E).join("\\\\s+")+"(?![\\\\p{L}\'])","giu")});'
    'var F=function(s){return s.replace(/[\\s\'\\u00b7.\\u2026-]/g,"").toLowerCase()};'
    'var RS=R.map(function(r){return F(r.join(""))});'
    'var n=Array.from((p[0]||p[1]||"").trim()).length;var C=n?n+" character"+(n==1?"":"s"):"";'
    'function hide(t){W.forEach(function(w){t=t.split(w).join("\\uff5e")});'
    'return t.replace(/\\(([^()]*)\\)/g,function(m,i){return T.test(i)?"("+P.reduce(function(s,re){return s.replace(re,"$1\\uff5e")},i)+")":m})}'
    'document.querySelectorAll(".cr-prod-hint").forEach(function(el){'
    'var txt=el.textContent.trim();'
    'if(!el.classList.contains("cr-prod-not")&&txt.indexOf("Also:")!==0){'
    'var out=[];txt.split(" \\u00b7 ").forEach(function(part){var f=F(part.replace(/^starts with\\s*/i,""));'
    'if(W.some(function(w){return part.indexOf(w)>=0})||(f&&RS.indexOf(f)>=0))part=C;'
    'if(part&&out.indexOf(part)<0)out.push(part)});var nt=out.join(" \\u00b7 ");if(nt!==txt)el.textContent=nt;return}'
    'var it=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),x;while((x=it.nextNode())){var v=hide(x.nodeValue);if(v!==x.nodeValue)x.nodeValue=v}'
    '})})()</script>' + MASK_END)
_MASK_PART = re.compile(re.escape(MASK_START) + r".*?" + re.escape(MASK_END), re.S)


def has_mask(qfmt: str) -> bool:
    return MASK_START in qfmt


def set_mask(qfmt: str, snippet: str | None) -> str:
    """Front template with the hide-the-answer script (mapped snippet) or without it (None). Goes before the
    always-open switch, so the result doesn't depend on the order things were switched on."""
    was_open = OPEN_CLASS in qfmt
    qfmt = _MASK_PART.sub("", set_open(qfmt, False))
    if snippet and "cr-prod-hints" not in qfmt and "MeaningPrompt" not in qfmt and "ProductionPrompt" not in qfmt:
        snippet = None                      # only the card that shows the hints
    if snippet:
        qfmt += snippet
    return set_open(qfmt, was_open)

