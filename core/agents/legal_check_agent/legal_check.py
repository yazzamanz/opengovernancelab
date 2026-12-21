"""The program around the legal check agent: blind sheets, the quote gate and the count (agent_spec.md).

    P=core/agents/legal_check_agent/legal_check.py
    python $P pool GRAPH.json --out POOL.json                 # needs version 2 of the duty reader on the path
    python $P sheets RUN LAWS_PACK REGULATIONS_PACK --graph-accuracy DIR --duties DIR --pool POOL.json --out SHEETS
    python $P gate RUN SHEETS ANSWERS.json --reader a         # writes RUN/answers_a.json
    python $P disputes RUN SHEETS --out DIR                   # sheets for the arbiter
    python $P claims RUN LAWS_PACK REGULATIONS_PACK --texts DIR
    python $P report RUN                                      # reads the committed files only

``RUN`` is a folder under ``runs/``. ``SHEETS`` is outside the repository: it is what a reader sees. The key, with the
earlier answers and the controls, is ``RUN/key.json``, which a reader is never given. No model is called from here.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

from lxml import html

HERE = Path(__file__).parent
CONSTRUCTIONS = HERE.parents[1] / "ontology/lab/failure_batteries/duty_constructions.json"
SALT = "legal-check-1|"
EXTRA_UNMARKED = 240
BATCH_CHARACTERS = 110_000
MARK = {"review_status": "unreviewed", "counts_as_legal_review": False}
ANSWERS = {"refers": {"yes", "no", "unsure", "cannot_judge"}, "duty": {"yes", "no", "unsure", "cannot_judge"},
           "states": {"sections", "document", "unsure", "cannot_judge"}}
REASONS = {"refers": {"other_law", "own_section", "whole_law", "not_there", "other"},
           "duty": {"power_only", "duty_on_someone_else", "only_named", "names_nobody", "no_kommune", "other"}}
NO_QUOTE = {"refers": {"not_there", "own_section", "other_law", "whole_law", "other"}, "duty": {"no_kommune"}}
# Constructed sentences with an answer nobody disputes. S-11 names nobody, and the instructions settle it another way.
LEFT_OUT_CONTROLS = {"S-11"}


def load(path: Path) -> Any:
    return json.loads(path.read_text("utf-8"))


def save(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", "utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def order(key: str) -> str:
    return hashlib.sha256((SALT + key).encode("utf-8")).hexdigest()


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u00ad", "")).strip()


# --- the packs, read here and not with the graph's parser ----------------------------------------------------------

SKIP = {"changesToParent", "footnote", "footnotereference"}
BLOCKS = {"article", "li", "p", "td", "tr", "br", "div", "h1", "h2", "h3", "h4", "h5", "section", "ul", "ol", "table"}


def words(element) -> str:
    parts: list[str] = []

    def walk(node) -> None:
        if not isinstance(node.tag, str) or set((node.get("class") or "").split()) & SKIP:
            return
        parts.append(node.text or "")
        for child in node:
            walk(child)
            parts.append((" " if child.tag in BLOCKS else "") + (child.tail or ""))

    walk(element)
    return plain("".join(parts))


def read_document(raw: bytes) -> dict[str, Any]:
    tree = html.fromstring(raw, parser=html.HTMLParser(encoding="utf-8"))
    field = lambda name: next((words(d) for d in tree.xpath(f"//dd[@class='{name}']")), "")  # noqa: E731
    sections: dict[str, dict[str, str]] = {}
    articles = tree.xpath("//article[contains(concat(' ', @class, ' '), ' legalArticle ')]")
    for article in articles:
        body = plain(" ".join(words(c) for c in article if "legalArticleHeader" not in (c.get("class") or "")))
        heading = " ".join(words(c) for c in article if "legalArticleHeader" in (c.get("class") or ""))
        sections[article.get("id")] = {"number": re.sub(r"[§\s]", "", article.get("data-name") or "").lower(), "heading": heading, "text": body}
    for article in articles:
        if article.getparent() is not None:
            article.drop_tree()
    basis = "; ".join(a.get("href") for a in tree.xpath("//dd[@class='basedOn']//a[@href]"))
    return {"title": field("title"), "short": field("titleShort"), "in_force": field("dateInForce"), "basis": basis,
            "sections": sections, "outside": plain(" ".join(words(m) for m in (tree.xpath("//main") or tree.xpath("//body"))))}


def pack_id(name: str) -> str | None:
    found = re.search(r"/(nl|sf)-(\d{4})(\d{2})(\d{2})-(\d+)\.xml$", name)
    if not found:
        return None
    kind, year, month, day, number = found.groups()
    return f"{'law' if kind == 'nl' else 'forskrift'}:{year}-{month}-{day}-{int(number)}"


def read_packs(packs: list[Path], wanted: set[str] | None = None) -> dict[str, dict[str, Any]]:
    out = {}
    for pack in packs:
        with tarfile.open(pack) as archive:
            for member in archive:
                key = pack_id("/" + member.name) if member.isfile() else None
                if key and (wanted is None or key in wanted):
                    out[key] = read_document(archive.extractfile(member).read())
    return out


# --- the sheets ----------------------------------------------------------------------------------------------------

def name_of(document: dict[str, Any]) -> str:
    return document["short"] or document["title"]


def number_at(number: str) -> re.Pattern[str]:
    spaced = re.sub(r"([a-zæøå])$", r"\\s?\1(?![a-zæøå])", number)
    return re.compile(rf"(?<![\d\-–.,]){spaced}(?![\d]|[-–]\d)", re.IGNORECASE)


def windows(text: str, number: str, around: int = 450) -> str:
    """The text around every place the number stands, whole when the text is short. Nothing is left out for length."""
    if len(text) <= 2 * around:
        return text
    spans: list[list[int]] = []
    for match in number_at(number).finditer(text):
        first, last = max(0, match.start() - around), min(len(text), match.end() + around)
        if spans and first <= spans[-1][1]:
            spans[-1][1] = last
        else:
            spans.append([first, last])
    if not spans:
        return text[: 2 * around]
    signed = [s for s in spans if "§" in text[s[0]:s[1]]] or spans
    return " [...] ".join(text[a:b] for a, b in signed)


def refers_items(folder: Path, documents: dict[str, dict]) -> list[dict]:
    count, graph = load(folder / "count_sections.json")["rows"], load(folder / "graph_answer.json")["sections"]
    earlier = {(r["section"], r["document"], r["place"]): r["answer"] for r in count}
    in_graph = {(s, r["document"], r["place"]) for s, rows in graph.items() for r in rows}
    items = []
    for section, document, place in sorted(set(earlier) | in_graph):
        law_id, anchor = "law:" + section.split(":")[1], section.split(":", 2)[2]
        law, where = documents[law_id], documents[document]
        number = law["sections"][anchor]["number"]
        if place == "header":
            text = "Hjemmel: " + where["basis"]
        elif place == "outside":
            text = windows(where["outside"], number)
        else:
            text = windows(where["sections"][place]["heading"] + " " + where["sections"][place]["text"], number)
        items.append({"key": "|".join((section, document, place)), "task": "refers", "law": name_of(law), "law_id": law_id, "number": number,
                      "place": f"{where['title']} ({document}), {'§ ' + where['sections'][place]['number'] if place in where['sections'] else place}",
                      "same_law": document == law_id, "text": text,
                      "earlier": {"count": earlier.get((section, document, place), "not_read"), "graph": (section, document, place) in in_graph}})
    return items


def refers_controls(items: list[dict]) -> list[dict]:
    """The same texts, asked about a number that is not in them; and an explicit reference by Lovdata's own address."""
    out = []
    pool = sorted((i for i in items if i["text"]), key=lambda i: order("control|" + i["key"]))
    for item in pool[:12]:
        number = next(f"{n}-{n + 1}" for n in range(31, 99) if str(n) not in item["text"])
        out.append(dict(item, key="control|moved|" + item["key"], number=number, earlier=None, right="no"))
    headers = [i for i in pool if "lov/" in i["text"] and i["text"].startswith("Hjemmel") and i["law_id"].replace("law:", "lov/") + "/§" + i["number"] in i["text"]]
    for item in headers[:8]:
        out.append(dict(item, key="control|address|" + item["key"], earlier=None, right="yes"))
    for item in pool[12:17]:
        out.append(dict(item, key="control|no_text|" + item["key"], text="", earlier=None, right="cannot_judge"))
    return out


def states_items(folder: Path, documents: dict[str, dict]) -> list[dict]:
    count, graph = {r["link"]: r for r in load(folder / "count_links.json")["rows"]}, load(folder / "graph_answer.json")["links"]
    items = []
    for link, row in sorted(count.items()):
        answer = graph[link]
        act = documents.get(row["document"])
        items.append({"key": link, "task": "states", "reference": answer["reference"] or "", "title": answer["title"] or "",
                      "act_in_the_pack": f"{act['title']} ({row['document']})" if act else None,
                      "text": answer["reference"] or "",
                      "earlier": {"stated": row["stated"], "document": row["document"], "numbers": row["numbers"], "landed_document": answer["landed_document"],
                                  "landed_number": answer["landed_number"], "numbers_in_packs": answer["numbers_in_packs"]}})
    return items


def duty_groups(folder: Path, pool: dict[str, list[str]]) -> dict[str, list[str]]:
    old, new = load(folder / "sample.json"), load(folder / "sample_2.json")
    drawn = set(new["unmarked_2"])
    extra = sorted((s for s in pool["unmarked"] if s not in drawn), key=order)[:EXTRA_UNMARKED]
    return {"marked_1": old["marked"], "newly_marked": new["newly_marked"], "unmarked_2": new["unmarked_2"], "unmarked_more": extra}


def duty_items(folder: Path, pool: dict[str, list[str]], documents: dict[str, dict]) -> list[dict]:
    labels = {}
    for name, base in (("builder", "labels_builder.json"), ("qa", "labels.json"), ("builder", "labels_2_builder.json"), ("qa", "labels_2.json")):
        for section, label in load(folder / base).items():
            labels.setdefault(section, {})[name] = label["duty"]  # version 2's answers stand where both exist
    items = []
    for group, sections in duty_groups(folder, pool).items():
        for section in sections:
            law, anchor = documents["law:" + section.split(":")[1]], section.split(":", 2)[2]
            entry = law["sections"][anchor]
            items.append({"key": section, "task": "duty", "law": name_of(law), "heading": entry["heading"], "text": entry["text"],
                          "earlier": {"group": group, **labels.get(section, {})}})
    return items


def duty_controls(items: list[dict]) -> list[dict]:
    out = [{"key": "control|" + c["id"], "task": "duty", "law": "Lov om kommunale oppgaver", "heading": "§ 4.", "text": c["sentence"], "earlier": None, "right": c["kommune_duty"]}
           for c in load(CONSTRUCTIONS)["cases"] if c["id"] not in LEFT_OUT_CONTROLS]
    pool = sorted(items, key=lambda i: order("control|" + i["key"]))
    out += [dict(i, key="control|no_text|" + i["key"], text="", earlier=None, right="cannot_judge") for i in pool[:6]]
    return out


def shown(item: dict) -> str:
    """What a reader sees of an item. Nothing from the key may stand here."""
    text = item["text"] or "(ingen tekst)"
    if item["task"] == "refers":
        own = " Stedet står i samme lov." if item["same_law"] else ""
        return f"## {item['id']}\nParagraf: § {item['number']} i {item['law']} ({item['law_id']}).{own}\nSted: {item['place']}\nTekst: {text}\n"
    if item["task"] == "states":
        return f"## {item['id']}\nreference: {item['reference']}\ntitle: {item['title']}\nact_in_the_pack: {item['act_in_the_pack'] or ''}\n"
    return f"## {item['id']}\n{item['law']}. {item['heading']}\nTekst: {text}\n"


def write_sheets(items: list[dict], out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    names, batch, size = [], [], 0

    def flush() -> None:
        nonlocal batch, size
        if batch:
            names.append(f"{batch[0]['task']}_{len(names) + 1:02d}.md")
            (out / names[-1]).write_text(f"# Task `{batch[0]['task']}`: {len(batch)} items\n\n" + "\n".join(shown(i) for i in batch), "utf-8")
        batch, size = [], 0

    for item in items:
        length = len(shown(item))
        if batch and (batch[0]["task"] != item["task"] or size + length > BATCH_CHARACTERS):
            flush()
        batch.append(item)
        size += length
    flush()
    return names


def number_items(items: list[dict]) -> list[dict]:
    """Neutral ids in a mixed order, task by task, so that neither tells a reader what an item is."""
    out = []
    for task, letter in (("refers", "R"), ("states", "S"), ("duty", "D")):
        mine = sorted((i for i in items if i["task"] == task), key=lambda i: order("place|" + i["key"]))
        out += [dict(item, id=f"{letter}{at:03d}") for at, item in enumerate(mine, 1)]
    return out


# --- the gate ------------------------------------------------------------------------------------------------------

def check_answer(item: dict, answer: dict) -> str | None:
    """Why an answer is not accepted, or None."""
    task, said, quote = item["task"], answer.get("answer"), answer.get("quote")
    if said not in ANSWERS[task]:
        return f"answer {said!r} is not one of {sorted(ANSWERS[task])}"
    if said == "cannot_judge":
        return None if quote is None else "cannot_judge takes no quote"
    if not item["text"]:
        return "judged an item that has no text"
    if task in REASONS and said == "no" and answer.get("reason") not in REASONS[task]:
        return f"'no' needs a reason from {sorted(REASONS[task])}"
    if task == "states":
        if not isinstance(answer.get("numbers"), list) or (said == "sections") != bool(answer["numbers"]):
            return "numbers must be a list, filled for 'sections' and empty otherwise"
        flat = re.sub(r"[§\s]", "", item["text"]).lower()
        missing = [n for n in answer["numbers"] if n.lower() not in flat]
        if missing:
            return f"section numbers that are not in the reference: {missing}"
        if (answer.get("same_law") in ("yes", "no")) != bool(item["act_in_the_pack"]):
            return "same_law is yes or no when an act is shown, and null when none is"
    if not quote:
        allowed = said == "no" and answer.get("reason") in NO_QUOTE.get(task, ())
        return None if allowed else "no quote"
    if plain(quote) not in plain(item["text"]) and not (task == "duty" and plain(quote) in plain(item["heading"])):
        return "the quote does not stand in the text"
    if task != "states" and len(quote.split()) > 60:
        return "the quote is too long"
    if task == "refers" and said == "yes" and not number_at(item["number"]).search(quote) and not in_a_range(quote, item["number"]):
        return "the quote does not hold the section number"
    return None


def in_a_range(quote: str, number: str) -> bool:
    key = lambda n: tuple((int(d), l) for d, l in re.findall(r"(\d+)\s*([a-zæøå]?)", n.lower()))  # noqa: E731, E741
    if "-" not in number and any(int(m[1]) <= key(number)[0][0] <= int(m[2]) for m in re.finditer(r"§§\s*(\d+)-(\d+)(?![\d-])", quote)):
        return True  # "§§ 6-8" in a law whose sections have no chapter number is a range
    spans = re.finditer(r"(\d+(?:-\d+)*(?:\s?[a-zæøå]\b)?)\s*(?:til(?: og med)?|–|—|\s-\s)\s*(?:§+\s*)?(\d+(?:-\d+)*(?:\s?[a-zæøå]\b)?)", quote, re.IGNORECASE)
    return any(len(key(m[1])) == len(key(m[2])) == len(key(number)) and key(m[1]) <= key(number) <= key(m[2]) for m in spans)


def gate(items: list[dict], answers: list[dict]) -> tuple[list[dict], list[dict]]:
    """The accepted answers, and one line for each that is missing, doubled, unknown or refused."""
    by_id, seen, good, bad = {i["id"]: i for i in items}, Counter(a.get("id") for a in answers), [], []
    for answer in answers:
        item = by_id.get(answer.get("id"))
        why = "no such item" if item is None else "answered more than once" if seen[answer["id"]] > 1 else check_answer(item, answer)
        (bad if why else good).append(dict(answer, why=why) if why else {k: answer.get(k) for k in ("id", "answer", "quote", "reason", "note", "numbers", "same_law") if k in answer})
    bad += [{"id": i, "why": "not answered"} for i in by_id if i not in seen]
    return sorted(good, key=lambda a: a["id"]), sorted(bad, key=lambda a: str(a.get("id")))


# --- the count -----------------------------------------------------------------------------------------------------

def interval(hits: int, of: int) -> list[float] | None:
    """Wilson's 95 per cent interval for a share."""
    if not of:
        return None
    z, p = 1.96, hits / of
    centre, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round(max(0.0, (centre - half) / (1 + z * z / of)), 3), round(min(1.0, (centre + half) / (1 + z * z / of)), 3)]


def verdict(earlier: float, share: float, low: float, high: float) -> str:
    if high - low > 0.20:
        return "too_uncertain"
    return "holds" if low <= earlier <= high and abs(earlier - share) <= 0.05 else "differs"


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    if not pairs:
        return None
    same = sum(a == b for a, b in pairs) / len(pairs)
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(first[k] * second[k] for k in first) / len(pairs) ** 2
    return round((same - chance) / (1 - chance), 3) if chance < 1 else 1.0


def what(answer: dict | None) -> Any:
    """The part of an answer that two readers must agree on."""
    if answer is None:
        return None
    if "numbers" in answer:
        return (answer["answer"], tuple(sorted(n.lower() for n in answer["numbers"])), answer.get("same_law"))
    return answer["answer"]


def earlier_says(item: dict) -> Any:
    """The earlier answers to the same item, as a set. Empty where nobody has answered before."""
    was = item["earlier"]
    if item["task"] == "refers":
        return {was["count"]} - {"not_read"} | ({"yes"} if was["graph"] else set())
    if item["task"] == "duty":
        return {was[r] for r in ("builder", "qa") if r in was}
    said = "sections" if was["stated"] in ("section", "sections") else was["stated"]
    numbers = [n.lower() for n in was["numbers"]]
    if len(numbers) > 2 and re.fullmatch(r"§*\s*[\d-]+\s+til\s+§*\s*[\d-]+", item["reference"].strip()):
        numbers = [numbers[0], numbers[-1]]  # the earlier count wrote out the span, a reader writes its two ends
    return {(said, tuple(sorted(numbers)), "yes" if item["act_in_the_pack"] else None)}


def nothing_to_read(item: dict) -> bool:
    """A register that wrote a title and no reference. The sheet has nothing to quote, so the item is listed as not judged."""
    return item["task"] == "states" and not item["reference"]


def disputed(item: dict, a: dict | None, b: dict | None) -> bool:
    """Whether the arbiter must read it: the readers differ, or they agree against someone who answered before."""
    return not item.get("right") and not nothing_to_read(item) and (what(a) != what(b) or bool(earlier_says(item) - {what(a)}))


def settle(items: list[dict], a: dict[str, dict], b: dict[str, dict], arbiter: dict[str, dict]) -> list[dict]:
    """The check's answer for each item: what two of the three readings say, and ``open`` where no two agree."""
    out = []
    for item in items:
        if item.get("right") or nothing_to_read(item):
            continue
        said = [what(r.get(item["id"])) for r in (a, b, arbiter)]
        votes = Counter(s for s in said if s is not None)
        top, number = votes.most_common(1)[0] if votes else (None, 0)
        needs = disputed(item, a.get(item["id"]), b.get(item["id"]))
        out.append({"item": item, "answer": top if number >= 2 else "open", "said": said, "disputed": needs,
                    "differs_from_earlier": bool(earlier_says(item)) and (number < 2 or bool(earlier_says(item) - {top}))})
    return out


def figure(name: str, criterion: int, earlier: list[int], hits: int, of: int, left_out: int) -> dict[str, Any]:
    low, high = interval(hits, of)
    was, now = earlier[0] / earlier[1], hits / of
    return {"id": name, "criterion": criterion, "earlier": {"hits": earlier[0], "of": earlier[1], "share": round(was, 3)},
            "check": {"hits": hits, "of": of, "share": round(now, 3), "interval": [low, high], "not_settled": left_out}, "verdict": verdict(was, now, low, high)}


def refers_figures(settled: list[dict]) -> list[dict]:
    mine = [s for s in settled if s["item"]["task"] == "refers"]
    known = [s for s in mine if s["answer"] in ("yes", "no")]
    graph = [s for s in known if s["item"]["earlier"]["graph"]]
    there = [s for s in known if s["answer"] == "yes"]
    both = sum(s["answer"] == "yes" for s in graph)
    out = [figure("references_found", 1, [53, 58], both, len(there), len(mine) - len(known)),
           figure("references_right", 1, [53, 57], both, len(graph), len(mine) - len(known))]
    of_section = Counter(s["item"]["key"].split("|")[0] for s in there)
    biggest = of_section.most_common(1)[0][0]
    rest = [s for s in there if not s["item"]["key"].startswith(biggest + "|")]
    out[0]["without_the_largest_section"] = {"section": biggest, "its_references": of_section[biggest], "hits": sum(s["item"]["earlier"]["graph"] for s in rest), "of": len(rest),
                                             "interval": interval(sum(s["item"]["earlier"]["graph"] for s in rest), len(rest))}
    return out


def states_figures(settled: list[dict]) -> list[dict]:
    mine = [s for s in settled if s["item"]["task"] == "states"]
    right = wrong = missed = no_act = 0
    for s in mine:
        if s["answer"] == "open" or s["answer"][0] != "sections":
            continue
        was, (_, numbers, same_law) = s["item"]["earlier"], s["answer"]
        if was["stated"] == "unsure":  # the earlier count named no act, so no reader was asked whether it is the right one
            no_act += 1
            continue
        in_pack = {n.lower() for n in was["numbers_in_packs"]}
        if was["landed_number"] is not None:
            if same_law == "yes" and was["landed_document"] == was["document"] and was["landed_number"].lower() in numbers:
                right += 1
            else:
                wrong += 1
        elif in_pack & set(numbers):
            missed += 1
    open_ = no_act + sum(s["answer"] == "open" for s in mine)
    return [figure("stated_bases_found", 3, [52, 55], right, right + wrong + missed, open_)]


def duty_figures(settled: list[dict], pool: dict[str, int], explained: set[str]) -> list[dict]:
    """The estimate of PR 288 with the check's answers: once with its 60 unmarked sections, once with all 300.

    ``explained`` holds the items where reader ``a`` gave a note with its ``yes``. They are the borderline duties, and
    ``without_borderline_duties`` says what the share would be if a lawyer rejected every one of them among the unmarked.
    """
    share: dict[str, tuple[int, int]] = {}
    for group in ("marked_1", "newly_marked", "unmarked_2", "unmarked_more"):
        known = [s["answer"] for s in settled if s["item"]["task"] == "duty" and s["item"]["earlier"]["group"] == group and s["answer"] in ("yes", "no")]
        share[group] = (known.count("yes"), len(known))
    clear = sum(s["answer"] == "yes" and s["item"]["id"] not in explained for s in settled if s["item"]["task"] == "duty" and s["item"]["earlier"]["group"].startswith("unmarked"))
    share["unmarked_all"] = tuple(x + y for x, y in zip(share["unmarked_2"], share["unmarked_more"]))
    old, new = pool["marked"] - pool["newly_marked"], share["newly_marked"][0] / share["newly_marked"][1] * pool["newly_marked"]
    edges = lambda s: (s[0] / s[1], *interval(*s))  # noqa: E731
    right = [x * old + new for x in edges(share["marked_1"])]
    out = []

    def add(name: str, earlier: float, now: float, low: float, high: float, basis: dict) -> None:
        out.append({"id": name, "criterion": 2, "earlier": {"share": earlier}, "check": {"share": round(now, 3), "interval": [round(low, 3), round(high, 3)], **basis},
                    "verdict": verdict(earlier, now, low, high)})

    add("duty_marks_right", 0.906, *(r / pool["marked"] for r in right), {"counts": {g: share[g] for g in ("marked_1", "newly_marked")}})
    for name, group in (("duty_sections_found_60", "unmarked_2"), ("duty_sections_found_300", "unmarked_all")):
        missed = [x * pool["unmarked"] for x in edges(share[group])]
        # both samples' uncertainty is carried: the lowest share is few right marks and many misses
        add(name, 0.70, right[0] / (right[0] + missed[0]), right[1] / (right[1] + missed[2]), right[2] / (right[2] + missed[1]),
            {"counts": {group: share[group]}, "marked_with_a_duty": round(right[0]), "unmarked_with_a_duty": round(missed[0]), "unmarked_range": [round(missed[1]), round(missed[2])]})
    fewest = [x * pool["unmarked"] for x in edges((clear, share["unmarked_all"][1]))]
    out[-1]["without_borderline_duties"] = {"unmarked_with_a_duty": [clear, share["unmarked_all"][1]], "share": round(right[0] / (right[0] + fewest[0]), 3),
                                            "interval": [round(right[1] / (right[1] + fewest[2]), 3), round(right[2] / (right[2] + fewest[1]), 3)]}
    return out


def requirements(items: list[dict], readers: dict[str, dict], first_try: dict[str, float], settled: list[dict]) -> list[dict]:
    controls = [i for i in items if i.get("right")]
    a, b = readers["a"], readers["b"]
    score = {n: [sum((r.get(i["id"]) or {}).get("answer") == i["right"] for i in controls), len(controls)] for n, r in readers.items() if n != "arbiter"}
    empty = [i for i in controls if i["right"] == "cannot_judge"]
    agree = {}
    for task in ANSWERS:
        both = [(str(what(a[i["id"]])), str(what(b[i["id"]]))) for i in items if i["task"] == task and not i.get("right") and i["id"] in a and i["id"] in b]
        agree[task] = {"items": len(both), "same": sum(x == y for x, y in both), "kappa": kappa(both)}
    missing = [i["id"] for i in items for n in ("a", "b") if i["id"] not in readers[n]]
    return [
        {"id": "R1", "passes": not missing and all(v >= 0.98 for v in first_try.values()), "first_try": first_try, "without_an_accepted_answer": missing},
        {"id": "R2", "passes": all(h / n >= 0.95 for h, n in score.values()), "controls_right": score},
        {"id": "R3", "passes": all((r.get(i["id"]) or {}).get("answer") == "cannot_judge" for i in empty for r in (a, b)), "no_text_controls": len(empty)},
        {"id": "R4", "passes": all(v["kappa"] is not None and v["kappa"] >= 0.80 for v in agree.values()), "agreement": agree},
        {"id": "R6", "passes": all(s["answer"] != "open" or s["disputed"] for s in settled), "judged": sum(s["answer"] != "open" for s in settled), "items": len(settled),
         "not_judged": {"the register wrote no reference": sorted(i["id"] for i in items if not i.get("right") and nothing_to_read(i))},
         "open": [s["item"]["id"] for s in settled if s["answer"] == "open"]},
    ]


def report(run: Path) -> dict[str, Any]:
    key = load(run / "key.json")
    items, readers, first, who = key["items"], {}, {}, {}
    for name in ("a", "b", "arbiter"):
        file = load(run / f"answers_{name}.json")
        readers[name], who[name] = {r["id"]: r for r in file["answers"]}, file["generated_by"]
        if name != "arbiter":
            first[name] = file["accepted_on_first_try"]
    settled = settle(items, readers["a"], readers["b"], readers["arbiter"])
    needs = requirements(items, readers, first, settled)
    figures = refers_figures(settled) + states_figures(settled) + duty_figures(settled, key["duty_pool"], {i for i, r in readers["a"].items() if r["answer"] == "yes" and r.get("note")})
    sound = all(r["passes"] for r in needs if r["id"] in ("R1", "R2", "R3", "R4"))
    lawyer = [{"id": s["item"]["id"], "task": s["item"]["task"], "key": s["item"]["key"], "about": s["item"].get("place") or s["item"].get("title") or f"{s['item']['law']} {s['item']['heading']}",
               "check_says": s["answer"], "earlier": s["item"]["earlier"],
               "readings": [{k: r[s["item"]["id"]].get(k) for k in ("answer", "numbers", "quote", "reason", "note")} for r in readers.values() if s["item"]["id"] in r]}
              for s in settled if s["answer"] in ("open", "unsure") or len({x for x in s["said"] if x is not None}) > 1 or s["differs_from_earlier"]]
    mark = {"generated_by": who, **MARK, "note": "Kontroll gjort av KI. Teller ikke som kontroll av en jurist."}
    save(run / "for_a_lawyer.json", {**mark, "items": lawyer})
    result = {**mark, "sources": key["sources"], "requirements": needs, "run_is_sound": sound,
              "figures": figures if sound else [dict(f, verdict="not_confirmed") for f in figures], "for_a_lawyer": dict(Counter(x["task"] for x in lawyer)),
              "duty_sections_not_marked": sorted(s["item"]["key"] for s in settled if s["item"]["task"] == "duty" and s["answer"] == "yes" and s["item"]["earlier"]["group"].startswith("unmarked")),
              "marked_without_a_duty": sorted(s["item"]["key"] for s in settled if s["item"]["task"] == "duty" and s["answer"] == "no" and not s["item"]["earlier"]["group"].startswith("unmarked"))}
    save(run / "result.json", result)
    return result


# --- claims a program can settle -----------------------------------------------------------------------------------

def check_claims(claims: list[dict], packs: dict[str, dict], texts: Path) -> list[dict]:
    laws = {k: v for k, v in packs.items() if k.startswith("law:")}
    counts = {"laws_in_the_pack": len(laws), "regulations_in_the_pack": len(packs) - len(laws), "sections_in_laws": sum(len(v["sections"]) for v in laws.values()),
              "laws_without_an_in_force_date": sum(not re.search(r"\d{4}-\d{2}-\d{2}", v["in_force"]) for v in laws.values())}
    out = []
    for claim in claims:
        if claim["kind"] == "count":
            found = counts[claim["counts"]]
            out.append(dict(claim, found=found, verdict="holds" if claim["low"] <= found <= claim["high"] else "differs"))
            continue
        if claim["kind"] == "in_force":
            found = laws[claim["law"]]["in_force"]
            out.append(dict(claim, found=found, verdict="holds" if (found or "no date") == claim["states"] else "differs"))
            continue
        pages = [re.sub(r"[-\u00ad]\s*\n\s*", "", p) for p in (texts / claim["text"]).read_text("utf-8").split("\f")]
        flat = lambda t: re.sub(r"[-\s]", "", t)  # noqa: E731  a PDF breaks words and columns at the line's end
        on = [n for n, page in enumerate(pages, 1) if flat(claim["quote"]) in flat(page)]
        out.append(dict(claim, found_on_pdf_pages=on, verdict="holds" if on else "quote_not_found"))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", choices=("pool", "sheets", "gate", "disputes", "claims", "report"))
    parser.add_argument("paths", type=Path, nargs="+")
    for name in ("--graph-accuracy", "--duties", "--pool", "--out", "--texts"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--reader", choices=("a", "b", "arbiter"))
    parser.add_argument("--model")
    parser.add_argument("--commit", action="append", default=[], help="sheets: name=commit of a source of earlier answers")
    args = parser.parse_args(argv)
    if args.command == "pool":
        from ogl_ontology.duties import METHOD_VERSION, candidates, names_a_kommune_or_its_body, text_of

        found = candidates(load(args.paths[0])["nodes"])
        marked = {r["section"] for r in found["records"]}
        save(args.out, {"method_version": METHOD_VERSION, "marked": sorted(marked),
                        "unmarked": sorted(s for s, e in found["texts"]["sections"].items() if s not in marked and names_a_kommune_or_its_body(text_of(e)))})
        return 0
    run = args.paths[0]
    if args.command == "report":
        result = report(run)
        print(json.dumps({k: result[k] for k in ("requirements", "figures", "for_a_lawyer")}, ensure_ascii=False, indent=1))
        return 0
    if args.command == "claims":
        rows = check_claims(load(run / "claims.json")["claims"], read_packs(args.paths[1:]), args.texts)
        save(run / "claims_result.json", {"checked_by": "a program (legal_check.py claims)", **MARK, "claims": rows})
        print("\n".join(f"{r['verdict']:16} {r['id']}: {r.get('found', r.get('found_on_pdf_pages'))}" for r in rows))
        return 0
    if args.command == "sheets":
        pool = load(args.pool)
        accuracy = load(args.graph_accuracy / "count_sections.json")["rows"]
        named = {"law:" + r["section"].split(":")[1] for r in accuracy} | {r["document"] for r in accuracy}
        named |= {r["document"] for rows in load(args.graph_accuracy / "graph_answer.json")["sections"].values() for r in rows}
        named |= {r["document"] for r in load(args.graph_accuracy / "count_links.json")["rows"]}
        named |= {"law:" + s.split(":")[1] for sections in duty_groups(args.duties, pool).values() for s in sections}
        documents = read_packs(args.paths[1:], named)
        refers, states, duties = refers_items(args.graph_accuracy, documents), states_items(args.graph_accuracy, documents), duty_items(args.duties, pool, documents)
        items = number_items(refers + refers_controls(refers) + states + duties + duty_controls(duties))
        files = write_sheets(items, args.out)
        for item in items:  # the law's text is in the packs; the key keeps a checksum of what was shown
            item["shown_sha256"] = hashlib.sha256(shown(item).encode()).hexdigest()
        save(args.out.parent / "items.json", items)
        new = load(args.duties / "sample_2.json")["_pool"]
        if (len(pool["marked"]), len(pool["unmarked"])) != (new["marked"], new["unmarked_naming_a_kommune_or_its_body"]):
            raise SystemExit("the pool is not the one the figure was counted from")
        save(run / "key.json", {"what_this_is": "Items, earlier answers and controls. Never given to a reader.", "salt": SALT,
                                "sources": {"packs_sha256": {p.name: sha256(p) for p in args.paths[1:]}, "commits": dict(c.split("=", 1) for c in args.commit)},
                                "duty_pool": {"marked": new["marked"], "newly_marked": new["newly_marked"], "unmarked": len(pool["unmarked"])},
                                "items": [{k: v for k, v in i.items() if k != "text"} | {"characters": len(i["text"])} for i in items]})
        print(json.dumps({"files": files, "items": Counter(i["task"] for i in items), "controls": Counter(i["right"] for i in items if i.get("right"))}))
        return 0
    items = load(args.paths[1] / "items.json")
    if args.command == "disputes":
        a, b = ({r["id"]: r for r in load(run / f"answers_{n}.json")["answers"]} for n in ("a", "b"))
        chosen = [i for i in items if disputed(i, a.get(i["id"]), b.get(i["id"]))]
        print(write_sheets(chosen, args.out), Counter(i["task"] for i in chosen))
        return 0
    answers = [row for path in args.paths[2:] for row in load(path)]
    if args.reader == "arbiter":
        asked = {a["id"] for a in answers}
        items = [i for i in items if i["id"] in asked]
    good, bad = gate(items, answers)
    target = run / f"answers_{args.reader}.json"
    before = load(target) if target.exists() else {}
    tried = before.get("accepted_on_first_try", round(len(good) / len(items), 4))
    save(target, {"generated_by": args.model, **MARK, "accepted_on_first_try": tried, "refused_on_first_try": before.get("refused_on_first_try", [{"id": x["id"], "why": x["why"]} for x in bad]),
                  "answers": good})
    print(json.dumps({"accepted": len(good), "of": len(items), "refused": bad}, ensure_ascii=False, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
