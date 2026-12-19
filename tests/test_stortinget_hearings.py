"""Committee hearings from Stortinget. No network: the source is a fake."""

from __future__ import annotations

import json

import pytest

from stortinget import api, hearings
from stortinget.__main__ import main, run_hearings

SESSION = "2025-2026"
DATE = "/Date(1761550200000+0100)/"
SPEAKERS = "Kari Nordmann, leder; Ola Nordmann, rådgiver"


def _hearing(source_id, written, cases=(104908,), status=1, kind=1, state="Avholdt"):
    return {"id": source_id, "skriftlig": written, "status": status, "type": kind, "horing_status": state,
            "komite": {"id": "ARBSOS", "navn": "Arbeids- og sosialkomiteen"}, "start_dato": DATE, "innspillsfrist": DATE,
            "anmodningsfrist_dato_tid": DATE, "horingstidspunkt_liste": [{"sted": "Høringssal 1", "tidspunkt": DATE}],
            "horing_sak_info_liste": [{"sak_id": c, "sak_tittel": f"Sak {c}", "sak_henvisning": "Prop. 1 S (2025-2026)",
                                       "sak_publikasjon": "//www.stortinget.no/inns"} for c in cases]}


PROGRAMME = [{"dato": DATE, "horingsprogram_element_liste": [
    {"rekkefolge_nummer": 3, "tidsangivelse": "08.37 - 08.42", "tekst": f"NHO; {SPEAKERS}"},
    {"rekkefolge_nummer": 1, "tidsangivelse": "", "tekst": "mandag 27. oktober"},
    {"rekkefolge_nummer": 2, "tidsangivelse": "08.32 - 08.37", "tekst": f"LANDSORGANISASJONEN I NORGE; {SPEAKERS}"},
    {"rekkefolge_nummer": 4, "tidsangivelse": "08.42 - 08.59", "tekst": "Felles spørsmålsrunde"},
    {"rekkefolge_nummer": 5, "tidsangivelse": "09.00 - 09.03", "tekst": f"Nho ; {SPEAKERS}"},
    {"rekkefolge_nummer": 6, "tidsangivelse": "", "tekst": "Pause; kaffe"},
]}]
PERSON = "Kari Oppdiktet Nordmann"
INPUT = [{"id": 65530, "dato": "2025-10-21T18:24:49+02:00", "organisasjon": "Oppdiktet Forening", "tittel": "Foreningens innspill", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65529, "dato": "2025-10-20T10:00:00+02:00", "organisasjon": "OPPDIKTET FORENING", "tittel": "Mer", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65531, "dato": "2025-10-21T19:00:00+02:00", "organisasjon": PERSON, "tittel": f"Innspill fra {PERSON}", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65532, "dato": "2025-10-21T19:01:00+02:00", "organisasjon": "Privatperson", "tittel": "Min mening", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65533, "dato": "2025-10-21T19:02:00+02:00", "organisasjon": "Anonym", "tittel": "Uten navn", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65534, "dato": "2025-10-21T19:03:00+02:00", "organisasjon": f"{PERSON} (privat)", "tittel": "Som privatperson", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65535, "dato": "2025-10-21T19:04:00+02:00", "organisasjon": "nho", "tittel": "NHOs innspill", "tekst": "<p>Hemmelig tekst</p>"},
         {"id": 65536, "dato": "2025-10-21T19:05:00+02:00", "organisasjon": f"{PERSON}, lærer ved Oppdiktet skole", "tittel": "Fra en lærer", "tekst": "<p>Hemmelig tekst</p>"}]


class Source:
    def __init__(self, rows=None, fail=None):
        self.rows = rows or [_hearing(10005544, False, (104908, 104909)), _hearing(10005547, True)]
        self.fail, self.asked = fail, []

    def __call__(self, address):
        self.asked.append(address)
        if self.fail and self.fail in address:
            raise api.SourceError(f"gave up on {address} after 3 attempts; last problem: HTTP 500")
        hearing = int(address.split("horingid=")[1].split("&")[0]) if "horingid=" in address else None
        written = {r["id"]: r["skriftlig"] for r in self.rows}
        if "/horinger?" in address:
            payload = {"horinger_liste": self.rows}
        elif "/horingsprogram?" in address:
            payload = {"horingsprogram_liste": PROGRAMME}
        elif "/horingsinnspill?" in address:
            assert written[hearing] is False, "the oral endpoint was asked about a written hearing"
            payload = {"horingsinnspill_liste": INPUT}
        else:
            assert "/skriftligInnspill?" in address and written[hearing] is True, "the written endpoint was asked about an oral hearing"
            payload = {"skriftlige_innspill_liste": INPUT[:1]}
        return b"\xef\xbb\xbf" + json.dumps(payload).encode()


def _run(tmp_path, source=None):
    source = source or Source()
    manifest = run_hearings(tmp_path, SESSION, get=source, retrieved_at="2026-12-19T00:00:00Z", pause=0)
    read = lambda name: [json.loads(line) for line in (tmp_path / name).read_text().splitlines()]
    return manifest, {h["source_id"]: h for h in read(f"stortinget_hearings_{SESSION}.jsonl")}, read(f"stortinget_hearing_cases_{SESSION}.jsonl"), source


def test_a_hearing_on_several_cases_gives_one_link_per_case(tmp_path):
    manifest, heard, links, _ = _run(tmp_path)
    assert [(l["hearing"], l["case"], l["written"]) for l in links] == [
        ("storting:hearing:10005544", "storting:case:104908", False), ("storting:hearing:10005544", "storting:case:104909", False),
        ("storting:hearing:10005547", "storting:case:104908", True)]
    assert heard[10005544]["case_ids"] == ["storting:case:104908", "storting:case:104909"]
    assert manifest["hearing_case_links"] == 3 and manifest["cases_with_a_hearing"] == 2
    assert manifest["hearings_by_number_of_cases"] == {"1": 1, "2": 1}


def test_oral_and_written_hearings_are_separate_and_each_is_asked_at_its_own_endpoint(tmp_path):
    manifest, heard, _, source = _run(tmp_path)
    assert heard[10005544]["written"] is False and heard[10005547]["written"] is True
    assert [a.split("/eksport/")[1].split("&")[0] for a in source.asked] == [
        "horinger?sesjonid=2025-2026", "horingsprogram?horingid=10005544", "horingsinnspill?horingid=10005544",
        "skriftligInnspill?horingid=10005547"]
    assert manifest["calls"] == 4 and manifest["oral"] == 1 and manifest["written"] == 1
    assert heard[10005547]["programme"] == [] and len(heard[10005547]["inputs"]) == 1


def test_a_failed_call_stops_the_run_and_is_not_read_as_no_input(tmp_path, capsys):
    with pytest.raises(api.SourceError):
        run_hearings(tmp_path / "a", SESSION, get=Source(fail="skriftligInnspill"), pause=0)
    assert not (tmp_path / "a").exists()
    with pytest.raises(SystemExit):
        main(["hearings", "25-26", "--out", str(tmp_path / "b")])
    assert "a session is written like" in capsys.readouterr().err


def test_organisations_are_kept_exactly_as_written_and_spellings_are_not_merged(tmp_path):
    manifest, heard, _, _ = _run(tmp_path)
    oral = heard[10005544]
    assert oral["organisations_on_the_programme"] == ["LANDSORGANISASJONEN I NORGE", "NHO", "Nho"]
    shown = [i["organisation_as_written"] for i in oral["inputs"] if i["organisation_as_written"]]
    assert shown == ["OPPDIKTET FORENING", "Oppdiktet Forening", "nho"]  # two spellings stay two strings
    assert manifest["organisation_strings"] == 6 and "nothing is merged" in manifest["organisations"]
    assert not any("orgnr" in key or "organisation_number" in key for key in json.dumps(oral))


def test_the_programme_is_in_stortingets_order_and_a_line_alone_is_not_called_an_organisation(tmp_path):
    _, heard, _, _ = _run(tmp_path)
    assert [(e["order"], e["time"], e["kind"], e["organisation_as_written"]) for e in heard[10005544]["programme"]] == [
        (1, None, "line", None), (2, "08.32 - 08.37", "organisation_with_named_speakers", "LANDSORGANISASJONEN I NORGE"),
        (3, "08.37 - 08.42", "organisation_with_named_speakers", "NHO"), (4, "08.42 - 08.59", "line", None),
        (5, "09.00 - 09.03", "organisation_with_named_speakers", "Nho"), (6, None, "line", None)]


def test_no_person_gets_a_field_an_id_or_a_count(tmp_path):
    manifest, heard, links, _ = _run(tmp_path)

    def keys(value):
        if isinstance(value, dict):
            for key, inner in value.items():
                yield key
                yield from keys(inner)
        elif isinstance(value, list):
            for inner in value:
                yield from keys(inner)

    all_keys = set(keys(list(heard.values()))) | set(keys(links)) | set(keys(manifest))
    for word in ("person", "speaker", "name_of", "representative", "taler", "deltaker"):
        # "persons" is a note in the manifest, and "private_person" is a sender category the source itself gives
        assert not any(word in key.lower() for key in all_keys if key not in ("persons", "private_person")), word
    assert isinstance(manifest["persons"], str)  # a note, not a count
    # The names are in the source text of the programme line and nowhere else.
    for hearing in heard.values():
        for path, text in _strings(hearing):
            if "Nordmann" in text:
                assert path.endswith("text_as_written"), path
    assert "Nordmann" not in json.dumps(links) and "Nordmann" not in json.dumps(manifest)


def _strings(value, path=""):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from _strings(inner, f"{path}.{key}")
    elif isinstance(value, list):
        for inner in value:
            yield from _strings(inner, path)
    elif isinstance(value, str):
        yield path, value


def test_the_sender_of_an_input_is_shown_only_on_a_positive_sign_that_it_is_an_organisation(tmp_path):
    manifest, heard, links, _ = _run(tmp_path)
    by_id = {i["source_id"]: i for i in heard[10005544]["inputs"]}
    assert [(n, by_id[n]["sender_kind"], by_id[n]["organisation_as_written"], by_id[n]["title"]) for n in sorted(by_id)] == [
        (65529, "organisation", "OPPDIKTET FORENING", "Mer"),                 # the name has a word only an organisation has
        (65530, "organisation", "Oppdiktet Forening", "Foreningens innspill"),
        (65531, "not_shown", None, None),                                     # a personal name: no sender, no title
        (65532, "private_person", None, None),                                # the source's own word
        (65533, "anonymous", None, None),
        (65534, "private_person", None, None),                                # a name with "(privat)"
        (65535, "organisation", "nho", "NHOs innspill"),                      # the same string is on a hearing programme
        (65536, "not_shown", None, None)]                                     # a name and a workplace
    assert manifest["inputs_by_sender_kind"] == {"anonymous": 1, "not_shown": 2, "organisation": 4, "private_person": 2}
    everything = json.dumps([list(heard.values()), links, manifest], ensure_ascii=False)
    for secret in (PERSON, "Oppdiktet Nordmann", "Min mening", "Som privatperson", "Fra en lærer", "Oppdiktet skole"):
        assert secret not in everything, secret
    assert "free text the sender fills in" in manifest["senders"]


def test_the_rule_for_showing_a_sender_errs_towards_not_showing():
    on_programmes = {"abelia", "nho"}
    kind = lambda text: hearings.sender_kind(text, on_programmes)
    assert [kind(t) for t in ("Abelia", "ABELIA ", "N H O")] == ["organisation"] * 3
    assert [kind(t) for t in ("Oppdiktet kommune", "Norsk Oppdiktet Forbund", "Oppdiktet AS", "Stiftelsen Oppdiktet")] == ["organisation"] * 4
    assert [kind(t) for t in ("Virke", "Spekter", "Ola Oppdiktet Hansen", "", None)] == ["not_shown"] * 5  # unknown: not shown
    assert [kind(t) for t in ("Anonym", " anonym ", "Anonymt")] == ["anonymous"] * 3
    assert [kind(t) for t in ("Privat", "privatperson", "Ola Oppdiktet Hansen (privat)", "Privatperson Ola Oppdiktet Hansen")] == ["private_person"] * 4
    assert kind("Ola Oppdiktet Hansen, Universitetet i Oppdiktet") == "not_shown" and kind("Lærer ved Oppdiktet skole") == "not_shown"


def test_an_input_keeps_its_id_and_date_and_never_its_text(tmp_path):
    manifest, heard, _, _ = _run(tmp_path)
    first = heard[10005544]["inputs"][0]
    assert first == {"id": "storting:hearing_input:65529", "source_id": 65529, "hearing": "storting:hearing:10005544",
                     "date": "2025-10-20T10:00:00+02:00", "sender_kind": "organisation",
                     "organisation_as_written": "OPPDIKTET FORENING", "title": "Mer"}
    everything = "".join((tmp_path / name).read_text() for name in (f"stortinget_hearings_{SESSION}.jsonl",
                                                                   f"stortinget_hearing_cases_{SESSION}.jsonl"))
    assert "Hemmelig tekst" not in everything and manifest["not_stored"] == "the text of an input"
    assert manifest["inputs"] == 9 and manifest["hearings_with_input"] == 2


def test_the_text_of_a_programme_line_is_kept_exactly():
    line = "NHO; Kari Oppdiktet, direktør  "
    (entry,) = hearings.programme_entries([{"dato": DATE, "horingsprogram_element_liste": [
        {"rekkefolge_nummer": 1, "tidsangivelse": "08.30 - 08.35", "tekst": line}]}])
    assert entry["text_as_written"] == line and entry["organisation_as_written"] == "NHO"


def test_a_date_stortinget_has_not_set_is_no_date(tmp_path):
    row = {**_hearing(7, True), "start_dato": "/Date(-62135596800000)/", "anmodningsfrist_dato_tid": None}
    _, heard, _, _ = _run(tmp_path, Source(rows=[row]))
    assert heard[7]["start"] is None and heard[7]["request_deadline"] is None and heard[7]["input_deadline"] is not None


def test_codes_keep_their_numbers_next_to_stortingets_names_and_an_unknown_code_fails(tmp_path):
    rows = [_hearing(1, False, status=2, state="Avlyst"), _hearing(2, False, kind=2), _hearing(3, True, status=9)]
    manifest, heard, _, _ = _run(tmp_path, Source(rows=rows))
    assert (heard[1]["status_code"], heard[1]["status"], heard[1]["state_as_written"]) == (2, "avlyst", "Avlyst")
    assert (heard[2]["hearing_type_code"], heard[2]["hearing_type"]) == (2, "kontroll")
    assert heard[3]["status"] is None and manifest["failures"] == ["unknown_hearing_code"] and not manifest["ok"]


def test_the_output_is_called_participation_and_not_lobbying_or_influence(tmp_path):
    manifest, _, _, _ = _run(tmp_path)
    everything = (json.dumps(manifest) + (tmp_path / f"stortinget_hearings_{SESSION}.jsonl").read_text()).lower()
    assert "participation in the formal channel" in manifest["what_this_is"].lower()
    for word in ("lobby", "influence", "påvirk"):
        assert word not in everything
