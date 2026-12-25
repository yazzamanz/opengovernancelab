"""Write core/publish/sources/state_grant.json from annex 1 to the ministry's circular on the state budget.

    python scripts/state_grant_from_annex.py --annex vedlegg-1.xlsx --out core/publish/sources/state_grant.json

regjeringen.no answers programs from some machines and not from the build's, so the amounts are kept in the repository as ROBEK's list is
(``core/publish/sources/robek.json``). Every December the ministry (KDD) sends a circular, H-3, after Stortinget has voted. Its annex 1 is a
workbook with one row for each kommune. Save it with the browser, put the new circular's own facts in ``ABOUT``, and run this. The columns are
known by the words in the workbook's own key ("Kol.1:" and so on); a workbook with other words is refused.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

ABOUT = {
    "year": 2027, "circular": "H-3/26", "title": "Rundskriv H-3/26 Statsbudsjettet for 2027 – Det økonomiske opplegget for kommuner og fylkeskommuner 2027 og endringer i statsbudsjettet for 2026",
    "dated": "2026-12-21", "voted_on": "2026-12-15", "read_on": "2026-12-25",
    "page_url": "https://www.regjeringen.no/no/dokumenter/rundskriv-h-326-statsbudsjettet-for-2027-det-okonomiske-opplegget-for-kommuner-og-fylkeskommuner/id3198347/",
    "annex_url": "https://www.regjeringen.no/contentassets/af21f30d4a144e0c9eb0f6c1d2d6ccf1/vedlegg-1-endringer-i-rammetilskuddet-til-kommunene-saldert-budsjett-2027.xlsx",
    "annex": "Vedlegg 1 Endringer i rammetilskudd kommunene saldert budsjett 2027",
    "correction_quote": "Etter framleggelsen av statsbudsjettet og grønt hefte for 2027 har Kommunal- og distriktsdepartementet oppdaget en feil i beregningene av kostnadsnøkkelen i utgiftsutjevningen i rammetilskuddet til kommunene i 2027.",
    "growth_billion": 4.3, "demography_billion": 2.2, "room_billion": 2.1,
}
# The words of the workbook's key, column by column from the second, and the name each amount gets.
KEY = (("proposed_innbyggertilskudd", "Innbyggertilskudd i Prop. 1 S"), ("proposed", "Sum rammetilskudd i Prop. 1 S"), ("correction", "Korreksjon for feil for kostnadsnøkkelen"),
       ("per_resident", "Styrking av frie inntekter, fordelt med et likt beløp per innbygger"), ("tax_changes", "Økt innbyggertilskudd pga. endringer i skatteopplegget"),
       ("schools", "Styrking av frie inntekter, fordelt som økning i grunnskoletilskuddet"), ("sfo_private_schools", "Trekk for overkompensasjon for redusert foreldrebetaling i SFO"),
       ("sfo_fourth_grade", "Midler til 12 timers gratis SFO på 4. trinn"), ("kindergarten", "Midler til redusert maksimal foreldrebetaling i barnehage"),
       ("change", "Sum endringer i saldert budsjett"), ("innbyggertilskudd", "Sum innbyggertilskudd i saldert budsjett"), ("rammetilskudd", "Sum rammetilskudd i saldert budsjett"))
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def cells(path: Path) -> list[dict[str, str]]:
    """The rows of the first sheet, each as letter and value."""
    with zipfile.ZipFile(path) as book:
        shared = ["".join(t.text or "" for t in s.iter(_NS + "t")) for s in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
    rows = []
    for row in sheet.iter(_NS + "row"):
        found = {}
        for cell in row.iter(_NS + "c"):
            value = cell.find(_NS + "v")
            if value is not None and value.text:
                found[re.sub(r"\d", "", cell.get("r", ""))] = shared[int(value.text)] if cell.get("t") == "s" else value.text
        rows.append(found)
    return rows


def read(path: Path) -> dict[str, Any]:
    rows = cells(path)
    said = {int(m.group(1)): r.get("B", "") for r in rows if (m := re.fullmatch(r"Kol\.\s?(\d+):", r.get("A", "").strip()))}
    for number, (name, words) in enumerate(KEY, 1):
        if not said.get(number, "").startswith(words) or "1000 kr" not in said[number]:
            raise ValueError(f"column {number} is not {name}: {said.get(number)!r}")
    letters = "BCDEFGHIJKLM"

    def amounts(row: dict[str, str]) -> list[int]:
        return [round(float(row.get(letter, "0"))) for letter in letters]
    kommuner = [[m.group(1), m.group(2).strip(), *amounts(r)] for r in rows if (m := re.fullmatch(r"(\d{4}) (.+)", r.get("A", "")))]
    (total,) = [amounts(r) for r in rows if r.get("A", "").startswith("Sum ekskl. fordelt gjennom året")]
    return {"about": {**ABOUT, "annex_sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "count": len(kommuner)}, "unit": "1000 kroner",
            "columns": ["region_code", "region_name", *(name for name, _ in KEY)], "all": total, "kommuner": kommuner}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--annex", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    found = read(args.annex)
    rows = ",\n  ".join(json.dumps(r, ensure_ascii=False) for r in found.pop("kommuner"))
    head = json.dumps(found, ensure_ascii=False, indent=1)
    args.out.write_text(head[:-2] + ',\n "kommuner": [\n  ' + rows + "\n ]\n}\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
