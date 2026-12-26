# Task: does this section put a duty on a kommune?

You read sections of Norwegian law and regulations. Judge every section in the files you are given, one by one, by reading it yourself. Do not use a script, a word search or any other shortcut to decide.

**duty**: does the section say that a kommune or fylkeskommune must do something?

- `yes`: the text says the kommune or fylkeskommune, or a body or service of one (kommunestyret, kommunedirektøren, barnevernstjenesten, the kommune's school ...), must do, give, decide, pay or see to something. A ban is a duty too.
- `no`: it may but need not ("kan"); or the duty is on someone else and the kommune is only named; or the words describe what applies to the kommune without telling it to act.
- A duty on a body or service of the kommune is `yes` whether or not the section says whose the body is. It is `no` where the law uses the same name for somebody else's body.
- A passive that names nobody ("skal sendes") is `yes` only when the section itself, or the other sections shown with it, makes clear that the kommune is the one who acts.
- The present tense for an assigned task ("Kommunen gir tillatelse", "Kommunen behandler søknader", "Fylkeskommunen avgjør klage") is `yes`.
- "Har ansvaret for" and "er ansvarlig for" are `yes`.
- A duty that holds only when the kommune has chosen something ("Vedtar kommunen forskrift ..., skal forskriften ...") is `yes`, and `borderline` is true.
- Where other sections of the same document are shown, use them to find out who the actor is ("virksomheten", "myndigheten", "eieren"). A duty that falls on everyone, or on every employer, owner or business, and so on a kommune only as one of many, is `no`, unless the section or the sections shown name the kommune as one it falls on.

**borderline**: true when the duty is only a limit on an optional power, or holds only if the kommune has chosen something, or when two careful lawyers could well answer differently. Otherwise false.

**kind**, only when duty is `yes` (else null), the first that applies in this order: `service` (give, offer or pay for something to persons, households or businesses), `authority` (decide cases, approve, supervise, enforce, register, collect), `organisation` (how the kommune runs itself or deals with other public bodies: plans, councils, accounts, reports, cooperation), `other`.

**quote**, only when duty is `yes` (else null): the shortest words, copied letter for letter from the section, that carry the duty.

## Two rules that make the above more exact

- A body the kommune runs counts even when private ones have the same duty: a school, a kindergarten, a child welfare service, an election board or the staff at a polling station. When the duty is on private owners just as much ("barnehagen skal"), the answer is `yes` and `borderline` is true.
- A role anyone can have (employer, data controller, "enhver virksomhet") does not count, unless the law ties it to the kommune.
- A person's right is `yes` when the sections shown make clear that the kommune is the one who must meet it.

**on**, only when duty is `yes` (else null): `body` (the section names a body or service of the kommune), `right` (it follows from a person's right), `passive` (nobody is named), `other`.

## Answer
Write one JSON object to the answer file you are told, with every id in the files, and nothing else:

{"S001": {"duty": "yes", "borderline": false, "kind": "authority", "quote": "Kommunen skal føre tilsyn", "on": "body"}, "S002": {"duty": "no", "borderline": false, "kind": null, "quote": null, "on": null}}
