"""The English page, made from the Norwegian one when the page is built (issue #1285).

Nothing is translated while someone reads. ``site/tvilling/en/words.json`` holds every Norwegian text of the page with its English one, made by AI and
not checked. ``english`` puts the English texts in the place of the Norwegian ones in the joined page, so that a text drawn in a picture
is measured as it is drawn.

A text that is also a value in the data, a name in the code or something the code looks for cannot be changed there: the page would no longer find
it. Those stay Norwegian in the code and are changed when they are shown (``shown`` in the dictionary, ``english.js``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple


class Text(NamedTuple):
    """A text in a script: from the character ``start`` to ``end``, quotes included for a string and left out for a piece of a template."""

    start: int
    end: int
    kind: str  # "string", "piece", "name"
    text: str
    before: str  # the code just before it, to tell what the text is used for


_NAME = re.compile(r"[A-Za-z_$À-ɏ][\w$À-ɏ]*")
_REGEX = re.compile(r"/(?:[^/\\\[\n]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[a-z]*")
_ESCAPE = re.compile(r"\\(u\{([0-9a-fA-F]+)\}|u([0-9a-fA-F]{4})|x([0-9a-fA-F]{2})|\n|.)", re.S)
_AFTER = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do", "await", "yield"}


def _plain(raw: str) -> str:
    def one(m: re.Match[str]) -> str:
        code = m[2] or m[3] or m[4]
        if code:
            return chr(int(code, 16))
        return {"n": "\n", "t": "\t", "r": "\r", "\n": ""}.get(m[1], m[1])

    return _ESCAPE.sub(one, raw)


def texts(js: str) -> Iterator[Text]:
    """Every string, piece of a template and name in the script, in order. Comments and regular expressions are passed over."""
    i, n = 0, len(js)
    last = ""  # the last mark or word: after a value a "/" divides, else it begins a regular expression
    depth: list[int] = []  # the open braces since each "${"
    while i < n:
        c = js[i]
        if c.isspace():
            i += 1
        elif js.startswith("//", i):
            i = js.find("\n", i) if "\n" in js[i:] else n
        elif js.startswith("/*", i):
            i = js.index("*/", i) + 2
        elif c in "\"'":
            j = i + 1
            while js[j] != c:
                j += 2 if js[j] == "\\" else 1
            yield Text(i, j + 1, "string", _plain(js[i + 1 : j]), js[max(0, i - 40) : i])
            i, last = j + 1, "value"
        elif c == "`" or (c == "}" and depth and depth[-1] == 0):
            if c == "}":
                depth.pop()
            j = i + 1
            while js[j] != "`" and not js.startswith("${", j):
                j += 2 if js[j] == "\\" else 1
            yield Text(i + 1, j, "piece", _plain(js[i + 1 : j]), js[max(0, i - 40) : i])
            if js[j] == "`":
                i, last = j + 1, "value"
            else:
                depth.append(0)
                i, last = j + 2, "("
        elif c == "/" and last not in {"value", ")", "]", "}"} and (m := _REGEX.match(js, i)):
            i, last = m.end(), "value"
        elif m := _NAME.match(js, i):
            yield Text(i, m.end(), "name", m[0], "")
            i, last = m.end(), "(" if m[0] in _AFTER else "value"
        else:
            if depth and c in "{}":
                depth[-1] += 1 if c == "{" else -1
            last = "value" if c.isdigit() else c
            i += 1


# The code looks for the text in another one, or finds an element or a setting by it
_LOOKS = re.compile(
    r"(?:\.(?:startsWith|endsWith|includes|indexOf|split|replace|replaceAll|querySelector|querySelectorAll|closest|matches|getElementById|addEventListener|get|has|dispatchEvent)"
    r"|\bfetch|\bnew \w+|\bcase)\(?\s*$"
)
_CODE = re.compile(
    r"[a-z][A-Za-z0-9]*[-_.:/#][\w.:/#%?=&-]+|--?[a-z][\w-]*|https?:.*|rgba?\(.*|[#.]\w[\w .-]*|(?=.*\d)[MmLlHhVvCcSsQqTtAaZz0-9 .,-]+|<(?:svg|path|g|rect|circle)\b.*"
    r"|.*\bpx .*(?:sans-serif|system-ui).*", re.S
)


def readable(text: str) -> bool:
    """Words for a reader, and not an address, a colour, a drawing or a name in the code."""
    return bool(re.search(r"[^\W\d_]{2}", text)) and not _CODE.fullmatch(text)


def _written(kind: str, text: str) -> str:
    if kind == "string":
        return json.dumps(text, ensure_ascii=False).replace("</", "<\\/")
    return text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")


def script(js: str, words: dict[str, str]) -> str:
    """The script with the English texts in the place of the Norwegian ones."""
    out, at = [], 0
    for t in texts(js):
        if t.kind == "name" or t.text not in words or _LOOKS.search(t.before):
            continue
        out += [js[at : t.start], _written(t.kind, words[t.text])]
        at = t.end
    return "".join(out) + js[at:]


_MARKUP = re.compile(r"""(?P<skip><script.*?</script>|<style.*?</style>|<!--.*?-->)|\b(?P<name>aria-label|title|placeholder|content)="(?P<value>[^"]*)"|>(?P<text>[^<>]+)<""", re.S)
SWITCH = "const EN = false,\n  WORDS = {};\n"


def markup(html: str, words: dict[str, str]) -> str:
    """The page around the script: what stands between the tags, and the names for those who cannot see."""

    def one(m: re.Match[str]) -> str:
        if m["skip"]:
            return m[0]
        said = m["value"] if m["name"] else m["text"]
        key = said.strip()
        if key not in words:
            return m[0]
        new = said.replace(key, words[key])
        return f'{m["name"]}="{new}"' if m["name"] else f">{new}<"

    # Two texts can share the tag between them, so the "<" is looked at again
    html = re.sub(_MARKUP.pattern.replace("]+)<", "]+)(?=<)"), lambda m: one(m).removesuffix("<") if m["text"] else one(m), html, flags=re.S)
    return html.replace('<html lang="nb">', '<html lang="en">', 1)


def read(site: Path) -> dict[str, dict[str, str]]:
    """``en/words.json``: ``text`` is changed in the code, ``shown`` on the screen. It is a draft by AI and has to say so."""
    held = json.loads((site / "en" / "words.json").read_text("utf-8"))
    if held.get("review_status") != "unreviewed" or not held.get("generated_by"):
        raise ValueError("en/words.json does not say that AI made it and that nobody has checked it")
    return held


def change(site: Path) -> Callable[[str, str], str]:
    """For ``portal.split`` and ``portal.join``: each part of the page in English."""
    held = read(site)
    words, on_screen = held["text"], {k: v for k, v in held["shown"].items() if k != v}

    def part(name: str, text: str) -> str:
        if name == "page.html":
            return markup(text, {**on_screen, **words})
        if not name.endswith(".js") or name == "sprak.js":
            return text
        if name == "grunn.js":
            if text.count(SWITCH) != 1:
                raise ValueError("grunn.js has no single place that says which language the page is in")
            held_words = json.dumps(on_screen, ensure_ascii=False).replace("</", "<\\/")
            head, rest = text.split(SWITCH)
            return head + f"const EN = true,\n  WORDS = {held_words};\n" + script(rest, words)
        return script(text, words)

    return part
