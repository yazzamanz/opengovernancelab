"""The count behind part 3 of the lab note on the whole corpus (scripts/count_printed_wordings.py, issue #1142)."""

from __future__ import annotations

import importlib.util
import io
import tarfile
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("count_printed_wordings", Path(__file__).parents[1] / "scripts" / "count_printed_wordings.py")
counter = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(counter)

OTHER = "I lov 10. januar 2003 nr. 2 om noe gjøres følgende endringer:"


def _pack(path: Path, members: dict[str, str]) -> Path:
    with tarfile.open(path, "w:bz2") as archive:
        for name, markup in members.items():
            info, data = tarfile.TarInfo(name), f"<html><body>{markup}</body></html>".encode()
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return path


def _act(*lines: str) -> str:
    return "<main>" + "".join(f"<p>{line}</p>" for line in lines) + "</main>"


def _section(number: str, text: str, note: str = "") -> str:
    return (f'<article class="legalArticle" data-name="§{number}"><h3 class="legalArticleHeader">§ {number}. <span class="legalArticleTitle">Formål</span></h3>'
            f'<article class="legalP">{text}</article><article class="changesToParent">{note}</article></article>')


def test_the_script_counts_what_the_acts_print(tmp_path, capsys):
    by = "Endret ved lover 20 juni 2008 nr. 40, 22 juni 2012 nr. 50."
    law = "<main>" + "".join([
        _section("1", "Kommunen og fylket gir hjelp.", by),                                    # printed whole twice before today: two earlier wordings
        _section("2", "Staten betaler alt.", "Endret ved lov 22 juni 2012 nr. 50."),           # an order, and nothing printed whole
        _section("3", "Fylket fører tilsyn.", "Endret ved lov 20 juni 2008 nr. 40."),          # the act does not name it
        _section("4", "Loven gjelder i Norge.", "Endret ved lov 19 juni 2015 nr. 30."),        # the act is in no pack
        _section("5", "Ingen endring."),
    ]) + "</main>"
    laws = _pack(tmp_path / "laws.tar.bz2", {"nl/nl-20030110-002.xml": law})
    acts = _pack(tmp_path / "acts.tar.bz2", {
        "lti/nl-20030110-002.xml": _act("§ 1. Formål", "Kommunen skal gi hjelp."),
        "lti/nl-20080620-040.xml": _act(OTHER, "§ 1 skal lyde:", "§ 1. Formål", "Kommunen skal gi god hjelp."),
        "lti/nl-20120622-050.xml": _act(OTHER, "§ 1 skal lyde:", "§ 1. Formål", "Kommunen og fylket gir hjelp.", "§ 2 første ledd skal lyde:", "Staten betaler alt."),
    })
    assert counter.main(["--laws", str(laws), "--pack", str(acts)]) == 0
    assert dict(line.split(": ") for line in capsys.readouterr().out.splitlines()) == {
        "laws": "1", "sections": "5", "changed": "4", "with_an_earlier_wording": "1", "earlier_wordings": "2", "laws_with_one": "1",
        "changes": "5", "no_order_read": "1", "act_not_in_the_packs": "1"}


def test_a_law_lexifina_has_is_left_out():
    assert counter.count({"law:2003-01-10-2": None}, {}, {"law:2003-01-10-2"})["laws"] == 0
