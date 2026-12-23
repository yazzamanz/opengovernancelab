"""The editor's marks in the consolidated text of an EU act: "►M2 … ◄M2" (issue #502).

They say which act brought a passage in: M2 is the second amending act, C1 a correction, A1 an act of accession, B the
first text. They are no words of the law. The graph keeps them, so that a section's text can be compared with the file.
They are taken out where the text is read for references and where the text of the page is made.

Left alone: "►MX … ◄MX" and "►MZ … ◄MZ". They mark text from an act that applies in the EEA only from a later date: the list in
the regulation says so ("►MX Forordning (EU) 2026/1890 (skal gjelde/må følges i EØS fra 1. januar 2028)"). Without the mark
a rule that is not yet to be followed would read as one that is. Left alone too: "►EØS … ◄EØS" and "►Norge◄", which show what is adapted for the EEA. That is another mark, and it tells the
reader something about the rule. A mark with a code not listed here is left too.
"""

from __future__ import annotations

import re

_CODE = r"(?:[MCA]\d+|B(?!\w))"
# One mark. The code can stand twice before the next mark or the end ("► M7 M7 ◄"), and an end mark can lack its code.
_MARK = rf"[►◄]\s*(?:{_CODE})(?:\s+{_CODE}(?=\s*(?:[►◄]|$)))?(?:\s*◄(?!\s*\w))?"
_MARKS_RE = re.compile(rf"\s*(?:{_MARK}\s*)+")
_TURNED_RE = re.compile(rf"\s*{_CODE}\s*[►◄]\s*")  # "M1►", alone in its paragraph


def without_markers(text: str) -> str:
    """``text`` without the marks. The words between them stay, with one space where a mark stood between two words."""
    if "►" not in text and "◄" not in text:
        return text
    if _TURNED_RE.fullmatch(text):
        return ""

    def instead(found: re.Match[str]) -> str:
        after = text[found.end():found.end() + 1]
        return "" if not found.start() or not after or after in ".,;:)!?" or not re.search(r"\s", found.group(0)) else " "

    return _MARKS_RE.sub(instead, text)


def without_markers_by_line(text: str) -> str:
    """The same for a text of many lines, each read by itself. A line that was a mark and nothing else is gone."""
    if "►" not in text and "◄" not in text:
        return text
    lines = ((line, without_markers(line)) for line in text.split("\n"))
    return "\n".join(clean for line, clean in lines if clean or clean == line)
