"""The text of each page of a PDF made by Microsoft Word, with the standard library alone.

Nav's veiledere are PDFs that Word wrote. This reads that kind of file and no other: objects in the open or in object
streams, FlateDecode, fonts with a ToUnicode table or WinAnsiEncoding. Anything else (another filter, an encrypted file, a
font whose letters cannot be known) raises ``NotReadable``: a page is read whole or not at all, never with letters guessed.

What Word marks as an artifact (page numbers, headers and footers) is not text of the document and is left out. Lines are
joined by a line break; a word divided over two lines keeps its hyphen.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import threading
import zlib
from collections.abc import Callable
from typing import Any

_OBJECT = re.compile(rb"(?<!\d)(\d+)\s+(\d+)\s+obj\b")
_TOKEN = re.compile(rb"""
    (?P<space>[\x00\t\n\x0c\r ]+|%[^\r\n]*) | (?P<open><<|\[) | (?P<close>>>|\]) | (?P<hex><[0-9A-Fa-f\s]*>) | (?P<string>\()
  | (?P<name>/[^\x00\t\n\x0c\r ()<>\[\]{}/%]*) | (?P<ref>\d+\s+\d+\s+R(?![A-Za-z])) | (?P<number>[+-]?(?:\d+\.?\d*|\.\d+)) | (?P<word>[^\x00\t\n\x0c\r ()<>\[\]{}/%]+)
""", re.VERBOSE)
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
# A step down or up of more than this many points is a new line; a smaller one is a raised footnote number.
_LINE_STEP = 6.0
# What reading one file may cost, so that a small file made to grow is refused and not read for hours. Everything that can grow
# faster than the file draws on the same sum: bytes unpacked or read again, letters in tables and on pages, pages, and for each
# link the runs it is held against, its address and the letters it is laid over. The largest of Nav's three veiledere, 25 pages, costs
# 2.3 million (22 Dec 2026).
MOST_WORK = 20_000_000
_PAGE_COST = 1_000
# The budget holds only for costs someone thought of. So ``read_apart`` reads in a process of its own, which is stopped at these
# limits whatever it is doing. The largest of the three veiledere takes under a second.
MOST_SECONDS = 60
MOST_MEMORY = 2_000_000_000
# What the connector takes from that process, which limits only itself: bytes of its answer.
MOST_ANSWER = 10_000_000
_CODES = 65_536      # a code in a font of this kind has two bytes
_LONGEST_LETTER = 16  # what one code may stand for: a ligature is two or three letters


class NotReadable(ValueError):
    """The file is not a PDF of the kind this reader knows."""


class Ref(int):
    """A pointer to another object."""


class Name(str):
    """A PDF name, without its slash."""


class Word(str):
    """An operator or keyword."""


def _string(data: bytes, at: int) -> tuple[bytes, int]:
    out, depth = bytearray(), 1
    at += 1
    while at < len(data):
        c = data[at:at + 1]
        if c == b"\\":
            n = data[at + 1:at + 2]
            if octal := re.compile(rb"[0-7]{1,3}").match(data, at + 1):
                out.append(int(octal[0], 8) & 255)
                at = octal.end()
                continue
            if n == b"\r" and data[at + 2:at + 3] == b"\n":
                at += 1
            elif n not in (b"\r", b"\n"):
                out += _ESCAPES.get(n, n)
            at += 2
            continue
        depth += (c == b"(") - (c == b")")
        at += 1
        if not depth:
            return bytes(out), at
        out += c
    raise NotReadable("a string has no end")


def _values(data: bytes, at: int = 0, one: bool = False):
    """The values in ``data`` from ``at``: numbers, names, strings, lists, dicts, pointers and words; with ``one``, the first and its end."""
    stack: list[tuple[bytes, list[Any]]] = [(b"", [])]
    while at < len(data):
        found = _TOKEN.match(data, at)
        if not found:
            raise NotReadable(f"a sign that is not PDF at {at}")
        kind, raw, at = found.lastgroup, found[0], found.end()
        if kind == "space":
            continue
        if kind == "open":
            stack.append((raw, []))
            continue
        if kind == "close":
            sign, items = stack.pop()
            if not stack or (sign == b"<<") != (raw == b">>"):
                raise NotReadable("brackets that do not match")
            value: Any = dict(zip(items[::2], items[1::2])) if raw == b">>" else items
        elif kind == "string":
            value, at = _string(data, found.start())
        elif kind == "hex":
            digits = re.sub(rb"\s", b"", raw[1:-1])
            value = bytes.fromhex((digits + b"0" * (len(digits) % 2)).decode())
        elif kind == "name":
            value = Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes.fromhex(m[1].decode()), raw[1:]).decode("latin-1"))
        elif kind == "ref":
            value = Ref(int(raw.split()[0]))
        elif kind == "number":
            value = float(raw)
        else:
            value = Word(raw.decode("latin-1"))
        stack[-1][1].append(value)
        if one and len(stack) == 1:
            return value, at
    if one or len(stack) != 1:
        raise NotReadable("the file ends inside a value")
    return stack[0][1]


class _File:
    def __init__(self, data: bytes) -> None:
        if not data.startswith(b"%PDF-"):
            raise NotReadable("not a PDF")
        self.objects: dict[int, Any] = {}
        self.streams: dict[int, bytes] = {}
        self.root: Any = None
        self.left = MOST_WORK
        self.tables: dict[int, dict[int, str]] = {}   # by the table's object: a font is used on many pages
        at = 0
        packed = []
        while found := _OBJECT.search(data, at):
            number = int(found[1])
            value, at = _values(data, found.end(), one=True)
            self.objects[number] = value     # a later object with the same number replaces the earlier one
            self.streams.pop(number, None)
            begins = re.compile(rb"\s*stream\r?\n").match(data, at)
            if isinstance(value, dict) and begins:
                length = value.get("Length")
                end = begins.end() + int(length) if isinstance(length, float) else data.find(b"endstream", begins.end())
                if not begins.end() <= end <= len(data):   # a negative length would send the search back, for ever
                    raise NotReadable("a stream whose length is not in the file")
                self.streams[number] = data[begins.end():end]
                at = end
                if value.get("Type") == "ObjStm":
                    packed.append(number)
                if value.get("Type") == "XRef":
                    self._trailer(value)
        at = 0
        while trailer := re.compile(rb"\btrailer\b").search(data, at):   # one inside the value of another is part of that value
            value, at = _values(data, trailer.end(), one=True)
            self._trailer(value)
        for number in packed:
            head, body = self.objects[number], self.stream(number)
            first = int(head["First"])
            index = [int(n) for n in _values(body[:first])]
            for inner, offset in zip(index[::2], index[1::2]):
                value, end = _values(body, first + offset, one=True)
                self.spend(end - first - offset)     # many entries may name the same large value
                self.objects.setdefault(inner, value)

    def spend(self, cost: int) -> None:
        self.left -= cost
        if self.left < 0:
            raise NotReadable(f"the file takes more than {MOST_WORK} steps to read")

    def _trailer(self, value: dict[str, Any]) -> None:
        if "Encrypt" in value:
            raise NotReadable("the file is encrypted")
        self.root = value.get("Root", self.root)

    def get(self, value: Any) -> Any:
        seen: set[int] = set()
        while isinstance(value, Ref):
            if int(value) in seen:
                raise NotReadable("pointers that go in a ring")
            seen.add(int(value))
            value = self.objects.get(int(value))
        return value

    def stream(self, number: int) -> bytes:
        filters = self.get(self.objects[number].get("Filter")) or []
        data = self.streams[number]
        self.spend(len(data))
        for name in filters if isinstance(filters, list) else [filters]:
            if name != "FlateDecode" or self.get(self.objects[number].get("DecodeParms")):
                raise NotReadable(f"a stream packed with {name}")
            unpacking = zlib.decompressobj()
            data = unpacking.decompress(data, self.left + 1)
            self.spend(len(data))
        return data

    def pages(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []

        seen: set[int] = set()

        def walk(node: Any, inherited: Any) -> None:
            if not isinstance(node, Ref) or int(node) in seen:   # each page and each branch stands once in the tree
                raise NotReadable("the pages are not a tree")
            seen.add(int(node))
            self.spend(_PAGE_COST)
            node = self.get(node)
            resources = node.get("Resources", inherited)
            if node.get("Type") == "Pages":
                for kid in self.get(node["Kids"]):
                    walk(kid, resources)
            else:
                out.append({**node, "Resources": resources})

        walk(self.get(self.root)["Pages"], None)
        return out


def _to_unicode(table: bytes, spend: Callable[[int], None]) -> dict[int, str]:
    out: dict[int, str] = {}

    def code(of: bytes) -> int:
        if (number := int.from_bytes(of, "big")) >= _CODES:
            raise NotReadable("a code of more than two bytes")
        return number

    def letter(to: bytes) -> str:
        if not 0 < len(to) <= 2 * _LONGEST_LETTER:
            raise NotReadable("a code that stands for no letter, or for a long text")
        return to.decode("utf-16-be")

    at = named = 0
    while begins := re.compile(rb"begin(bfchar|bfrange)").search(table, at):
        at = table.find(b"end" + begins[1], begins.end())
        if at < 0:
            raise NotReadable("a table of letters with no end")
        items = _values(table[begins.end():at])
        if begins[1] == b"bfchar":
            out |= {code(of): letter(to) for of, to in zip(items[::2], items[1::2])}
        else:
            for low, high, to in zip(items[::3], items[1::3], items[2::3]):
                first, last = code(low), code(high)
                named += max(0, last - first + 1)
                if named > _CODES:
                    raise NotReadable("ranges that name more codes than there are")
                spend(max(0, last - first + 1))
                if isinstance(to, list):
                    out |= {n: letter(to[n - first]) for n in range(first, last + 1)}
                else:
                    start = letter(to)
                    out |= {n: start[:-1] + chr(ord(start[-1]) + n - first) for n in range(first, last + 1)}
    return out


def _letters(file: _File, font: dict[str, Any]):
    """How the codes in a string shown with this font become letters."""
    pointer, encoding = font.get("ToUnicode"), file.get(font.get("Encoding"))
    table = None
    if isinstance(pointer, Ref):
        if int(pointer) not in file.tables:
            file.tables[int(pointer)] = _to_unicode(file.stream(int(pointer)), file.spend)
        table = file.tables[int(pointer)]
    if font.get("Subtype") == "Type0":
        if table is None or encoding != "Identity-H":
            raise NotReadable("a font with no table of its letters")

        def wide(codes: bytes) -> str:
            numbers = [int.from_bytes(codes[i:i + 2], "big") for i in range(0, len(codes), 2)]
            if unknown := [n for n in numbers if n not in table]:
                raise NotReadable(f"letter {unknown[0]} is not in the font's table")
            return "".join(table[n] for n in numbers)
        return wide
    if encoding != "WinAnsiEncoding":
        raise NotReadable(f"a font with the encoding {encoding}")
    return lambda codes: codes.decode("cp1252", "strict")


def _multiply(a: list[float], b: list[float]) -> list[float]:
    return [a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5]]


def _page_runs(file: _File, page: dict[str, Any], artifacts: bool = False) -> list[tuple[float, float, str]]:
    """What the page shows, in the file's order: where each piece of text begins (x, y), and the piece."""
    contents = page.get("Contents")
    if not isinstance(contents, list):
        listed = file.get(contents)
        contents = listed if isinstance(listed, list) else [contents]
    data = b"\n".join(file.stream(int(c)) for c in contents if c is not None)
    named = file.get((file.get(page["Resources"]) or {}).get("Font")) or {}
    fonts: dict[str, Any] = {}
    out: list[tuple[float, float, str]] = []
    marks: list[bool] = []           # per open marked part: is it an artifact
    hidden = 0                       # how many of them are
    operands: list[Any] = []
    matrix, saved = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0], []
    line = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
    leading, letters = 0.0, None

    def show(codes: bytes) -> None:
        if hidden and not artifacts:
            return
        if letters is None:
            raise NotReadable("text with no font")
        text = letters(codes)
        file.spend(len(text))
        out.append((*_multiply(line, matrix)[4:], text))

    for item in _values(data):
        if not isinstance(item, Word) or item in ("true", "false", "null"):
            operands.append(item)
            continue
        if item in ("BMC", "BDC"):
            marks.append(operands[0] == "Artifact")
            hidden += marks[-1]
        elif item == "EMC":
            hidden -= marks.pop()
        elif item == "BI":   # an image in the page itself would be read as operators; Word does not write them
            raise NotReadable("an image inside the page's text")
        elif item == "q":
            saved.append((matrix, leading, letters))
        elif item == "Q":
            matrix, leading, letters = saved.pop()
        elif item == "cm":
            matrix = _multiply(operands, matrix)
        elif item == "BT":
            line = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        elif item == "Tf":
            if operands[0] not in fonts:
                fonts[operands[0]] = _letters(file, file.get(named[operands[0]]))
            letters = fonts[operands[0]]
        elif item == "TL":
            leading = operands[0]
        elif item == "Tm":
            line = list(operands)
        elif item in ("Td", "TD"):
            line = _multiply([1.0, 0.0, 0.0, 1.0, *operands], line)
            leading = -operands[1] if item == "TD" else leading
        elif item == "T*":
            line = _multiply([1.0, 0.0, 0.0, 1.0, 0.0, -leading], line)
        elif item == "Tj":
            show(operands[0])
        elif item == "TJ":
            show(b"".join(part for part in operands[0] if isinstance(part, bytes)))
        elif item in ("'", '"'):
            raise NotReadable(f"the operator {item}")
        operands = []
    return out


def _joined(runs: list[tuple[float, float, str]]) -> str:
    out, last = [], None
    for _, height, text in runs:
        if last is None or abs(height - last) > _LINE_STEP:
            out.append("" if last is None else "\n")
            last = height
        out.append(text)
    return "".join(out)


def _page_links(file: _File, page: dict[str, Any], runs: list[tuple[float, float, str]]) -> list[dict[str, str]]:
    """The links on the page: the address, and the words that begin inside the link's own frame."""
    out = []
    for note in map(file.get, file.get(page.get("Annots")) or []):
        file.spend(1)
        action = file.get(note.get("A")) or {}
        if not isinstance(action.get("URI"), bytes):
            continue
        left, low, right, high = file.get(note["Rect"])
        file.spend(len(runs))
        inside = [text for x, y, text in runs if left - 1 <= x < right and low <= y < high]
        file.spend(len(action["URI"]) + sum(map(len, inside)))   # many links may be laid over the same long text, or name one long address
        words = "".join(inside)
        out.append({"href": action["URI"].decode("utf-8", "strict"), "text": " ".join(words.split())})
    return out


def read_pdf(data: bytes) -> dict[str, list[Any]]:
    """Per page, in order: ``pages`` its text, ``artifacts`` its text with headers and footers, ``links`` its links (address and words)."""
    try:
        file = _File(data)
        pages = file.pages()
        runs = [_page_runs(file, p) for p in pages]
        return {"pages": [_joined(r) for r in runs], "artifacts": [_joined(_page_runs(file, p, artifacts=True)) for p in pages],
                "links": [_page_links(file, p, r) for p, r in zip(pages, runs, strict=True)]}
    except (zlib.error, ValueError, ArithmeticError, LookupError, TypeError, AttributeError, RecursionError, MemoryError) as error:
        if isinstance(error, NotReadable):
            raise
        raise NotReadable(f"{type(error).__name__}: {error}") from error


def read_apart(data: bytes) -> dict[str, list[Any]]:
    """``read_pdf`` in a process of its own, stopped after ``MOST_SECONDS`` or at ``MOST_MEMORY`` bytes: the way to read a file from the net.

    No more than ``MOST_ANSWER`` bytes of what it writes are taken in; its errors come the same way, so that one limit holds for both.
    """
    late = threading.Event()
    with tempfile.TemporaryFile() as given:
        given.write(data)
        given.seek(0)
        with subprocess.Popen([sys.executable, "-I", __file__, str(MOST_MEMORY)], stdin=given, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as reader:
            clock = threading.Timer(MOST_SECONDS, lambda: (late.set(), reader.kill()))
            clock.start()
            try:
                answer = reader.stdout.read(MOST_ANSWER + 1)
                if len(answer) > MOST_ANSWER:
                    raise NotReadable(f"the reader answered with more than {MOST_ANSWER} bytes")
                reader.wait()
            finally:
                clock.cancel()
                reader.kill()     # does nothing to one that has ended
    if reader.returncode:
        if late.is_set():
            raise NotReadable(f"reading the file took more than {MOST_SECONDS} seconds")
        raise NotReadable(answer.decode("utf-8", "replace").strip()[-300:] or f"the reader was stopped ({reader.returncode})")
    try:
        return json.loads(answer)
    except (ValueError, RecursionError) as error:
        raise NotReadable(f"the reader's answer is not JSON: {type(error).__name__}") from error


def _main() -> int:
    try:
        import resource
    except ImportError:  # not on Windows; the time limit holds there too
        pass
    else:
        resource.setrlimit(resource.RLIMIT_AS, (int(sys.argv[1]),) * 2)
    try:
        read = read_pdf(sys.stdin.buffer.read())
    except NotReadable as error:
        print(error, file=sys.stderr)
        return 1
    sys.stdout.buffer.write(json.dumps(read).encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
