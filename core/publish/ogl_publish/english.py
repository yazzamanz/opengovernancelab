"""The English page, made from the Norwegian one when the page is built (issue #1285).

Nothing is translated while someone reads. ``site/tvilling/en/words.json`` holds every Norwegian text of the page with its English one, made by AI and
not checked. ``english`` puts the English texts in the place of the Norwegian ones in the joined page, so that a text drawn in a picture
is measured as it is drawn.

A text that is also a value in the data, a name in the code or something the code looks for cannot be changed there: the page would no longer find
it. Those stay Norwegian in the code and are changed when they are shown (``shown`` in the dictionary, ``english.js``).
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NamedTuple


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


def has_words(site: Path) -> bool:
    return (site / "en" / "words.json").is_file() and (site / "src" / "page.html").is_file()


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
        return script(text, words)  # the owner's address stays: it may stand on both pages (privacy.OWN_ADDRESS, 30 December 2026)

    return part


LAW_KIND = "law_in_english"  # a line of drafts given with --model-drafts, and the table of a build
BEGINS = '{"kind": "law_in_english", '  # how such a line begins in the file


def laws_of(db: sqlite3.Connection) -> dict[str, Any] | None:
    """What ``write_laws`` takes, out of a served build. None when the build has no such drafts."""
    if not db.execute("select 1 from sqlite_master where type = 'table' and name = ?", (LAW_KIND,)).fetchone():
        return None
    held: dict[str, Any] = {"generated_by": "", "review_status": "unreviewed", "law": {}, "beside": {}}
    for about, norwegian, title, text, made, status in db.execute(f"select about, norwegian, title, text, generated_by, review_status from {LAW_KIND} order by id"):
        if status != "unreviewed" or not made:
            raise ValueError("a law in English does not say that AI made it and that nobody has checked it")
        held["generated_by"] = made
        held[about][norwegian] = [title, text] if about == "law" else text
    return held if held["generated_by"] else None


def mark_of(title: str | None, text: str | None) -> str:
    """What a translation is kept under: the Norwegian words themselves. When a law changes, its old translation is no longer found."""
    return hashlib.sha256(f"{title or ''}\n{text or ''}".encode()).hexdigest()[:12]


def write_laws(put: Callable[[str, Any], None], documents: dict[str, dict[str, Any]], shard: dict[str, int], drafts: dict[str, Any] | None) -> tuple[int, int] | None:
    """``e-<n>.json`` beside ``t-<n>.json``: for each law the sections and headings that have an English draft. ``e-data.json``: the texts beside the laws.
    Returns how many sections have one, of how many. Nothing is written without drafts, and the page then shows the Norwegian."""
    if not drafts:
        return None
    if drafts.get("review_status") != "unreviewed" or not drafts.get("generated_by"):
        raise ValueError("the laws in English do not say that AI made it and that nobody has checked it")
    held: list[dict[str, Any]] = [{} for _ in range(max(shard.values(), default=-1) + 1)]
    found = of = 0
    for k, law in documents.items():
        if not k.startswith("l"):
            continue
        sections = {j: drafts["law"].get(mark_of(s[1], s[2])) for j, s in enumerate(law["s"]) if s[1] or s[2]}
        headings = {j: (drafts["law"].get(mark_of(None, c[1])) or [None, None])[1] for j, c in enumerate(law["c"]) if c[1]}
        there = {j: e for j, e in sections.items() if e}
        found, of = found + len(there), of + len(sections)
        if there:
            held[shard[k]][k] = {"s": there, "c": {j: w for j, w in headings.items() if w}}
    for n, laws in enumerate(held):
        put(f"e-{n}.json", laws)
    put("e-data.json", [[norwegian, text] for norwegian, text in drafts["beside"].items()])  # pairs, for the Norwegian text is a text and no name of a field
    return found, of


_NORWEGIAN = re.compile(r"[æøåÆØÅ]|\b(?:og|av|ikke|er|som|til|med|det|den|fra|har|kan|skal|eller|en|et|hva|hvem|om|ved)\b", re.I)


def missing(site: Path) -> list[tuple[str, str]]:
    """The texts of the page that look Norwegian and have no English one: (the part, the text). They stand in Norwegian on the English page."""
    held = read(site)
    known = held["text"].keys() | held["shown"].keys()
    found = []
    for path in sorted((site / "src").glob("*.js")):
        if path.name != "sprak.js":
            found += [(path.name, t.text) for t in texts(path.read_text("utf-8")) if t.kind != "name" and readable(t.text) and _NORWEGIAN.search(t.text) and t.text not in known and t.text.strip() not in known]
    return list(dict.fromkeys(found))


if __name__ == "__main__":  # python -m ogl_publish.english: what is left to translate
    left = missing(Path("site/tvilling"))
    for name, text in left:
        print(f"{name}: {text!r}")
    print(f"{len(left)} texts have no English one")
