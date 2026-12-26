# The first law from another country

This takes one Act of the United Kingdom, the Care Act 2014, from its publisher's file to our database. It uses nothing Norwegian but the shared code. Copy it when you write the reader for your own country's law.

You need Python 3.11 or newer, and the repository set up as in the [README](../../README.md#quick-start). Run everything from the top folder of the repository.

## Run it

Make the graph, from the excerpt that lies here (four sections):

```bash
.venv/bin/python Examples/first-law/uk_act.py Examples/first-law/care-act-2014-excerpt.xml --out /tmp/graph.json
```

It prints one error, that the Act's address is not Lovdata's, and goes on. That rule in the shared schema is Norwegian. Any other error stops it.

Make the database. The last line it prints is the file:

```bash
.venv/bin/python Examples/first-law/build.py /tmp/graph.json --source legislation.gov.uk --licence OGL-UK-3.0 \
  --licence-url https://www.legislation.gov.uk/developer --licence-verified \
  --attribution "Contains public sector information licensed under the Open Government Licence v3.0." --out /tmp/builds
```

`--licence-verified` says that you have read, on the page in `--licence-url`, that the publisher states this licence for this file. Leave it out until you have. The build then says `licence_verified: false`, and it works all the same.

Ask it something:

```bash
.venv/bin/python -m ogl_publish serve FILE     # the file the last command printed
curl "http://127.0.0.1:8000/v1/sections/section:ukpga-2014-23:18"   # in another window
curl "http://127.0.0.1:8000/v1/search?q=dignity"
```

The answers carry caveats about Lovdata. They are written for the Norwegian data and are wrong here. The portal's own pages do not open this build yet: see [what works](../../docs/adopt/README.md#what-works-today-and-what-does-not).

For the whole Act, fetch it first. The site asks for five seconds between requests:

```bash
curl -L -o /tmp/act.xml https://www.legislation.gov.uk/ukpga/2014/23/data.xml
```

## What is here

| File | What it does |
| --- | --- |
| `uk_act.py` | Reads the publisher's XML and writes the graph. This is the part you write anew |
| `build.py` | Runs the shared step and its hard checks, and writes the database. This you can use as it is, with your own source and licence |
| `care-act-2014-excerpt.xml` | Sections 1, 9, 18 and 89 with all their words, without the ids of the editors' notes. Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) |

## Write yours

1. Pick one law and download its file. Look for these: the law's fixed number or address, the headings, the sections, their numbers and the paragraphs.
2. Make ids from the publisher's own number, never from a title: `law:NUMBER`, `chapter:NUMBER:…`, `section:NUMBER:…`. A number may not contain a colon.
3. Put each block of text in one `paragraph`, in order. `kind` is `ledd` for a subsection and `punkt:(a)` for a point in a list.
4. Keep the two checks: every word of the section is there in the same order, and no section is missing.
5. Say what you did not read, in `meta.not_read`. This reader leaves out schedules, references and editors' notes.
6. Use text from a law in a test, not invented text.

The fields are described in [`schema.yaml`](../../core/agents/law_graph_agent/law_graph_agent/schema.yaml), and the Norwegian words in [the glossary](../../docs/adopt/glossary.md).
