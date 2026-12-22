# How the kinds of duty are judged

`ogl_ontology.duties.kinds` gives each sentence the duty reader marks a kind and a level in the result chain, by written rules (issue #271). This folder holds the test of it. The rules, this question and the draw were committed before any drawn sentence was judged.

## The draw

The candidates are split by `sha256("look|" + candidate id)`. Those whose checksum begins with 0 to 4, about 5 in 16, were used to write the rules, and the writer read many of them. The test is drawn from the rest, which the writer had not opened for this work.

From the rest, up to 15 sentences are taken of each kind the rules gave, and 15 the rules call `unknown`, in the order of `sha256("duty-kind-test-1|" + id)`. An id is the candidate's id and the number of the sentence in it. The same sentence in two places is drawn once. A kind with fewer than 15 is read whole.

`sample.json` holds the ids by kind, so whoever opens it sees what the rules said. `python core/ontology/lab/run_duty_kind_test.py draw GRAPH.json --out DIR` writes the sentences, mixed so that the order does not show it. A blind reading rests on being given that file alone.

## The question

`marked_words` in the sentence are what made the program mark it. Judge the duty those words state, and only that one when the sentence holds several. Use the whole sentence, the section's title and the document's name. Do not look anything up.

**1. `kind`: what does the kommune (or fylkeskommune, or a body or service of one) have to do?** Choose one:

- `task`: see to something, offer, give, pay for or work for something, without being told how. Giving advice or money is a task.
- `right`: give someone what the sentence says that person has a right to or a claim on.
- `norm`: put in a number, a share or a size the sentence sets, for example staffing or an amount. A time limit or "once a year" is not a norm.
- `competence`: see that the people who do the work know something, have an education, get training or show a police certificate.
- `process`: work or handle a case in a certain way: assess, consult, notify, inform, decide, approve, set conditions, issue, send, keep a time limit.
- `documentation`: write down, register, report, keep accounts, keep a register or an overview.
- `organisation`: be set up in a certain way, have a unit, a post or a committee, appoint someone, cooperate, coordinate, have an agreement.
- `plan`: make, adopt or change a plan, a strategy or a budget.
- `supervision`: supervise or inspect others. The state's supervision of the kommune is not meant.
- `appeal`: receive, forward or decide an appeal.
- `unknown`: the words state no duty on the kommune ("for at kommunen skal kunne …", "dersom kommunen skal …"), or the sentence is cut off before it says what, or no kind above fits.

When two fit, take the narrower: a duty to see to it that a plan is made is a `plan`, a duty to see to it that staff are trained is `competence`, a duty to send an appeal on is `appeal`.

**2. `level`: what does the duty steer?**

- `input`: what goes in (people, competence, amounts).
- `activity`: how the work is done.
- `service`: what comes out to residents or others: a service, a good, money, advice.
- `unknown`: the words do not say, or `kind` is `unknown`.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the rules.
- `labels.json`: a second reader's, a separate AI agent that got this question and the drawn sentences, and was not told what the rules said. `labelled_counts.py` calls whoever reads second `qa`; this one is not the QA session.
- `counts.json`: the figures, with checksums of the draw and the labels.

Both readers are AI sessions. No lawyer has judged a sentence.

**Not done:** issue #271 also asks for a test against the change tables in DFØ 2024:10. The report is not in the repository, and its address is not one the project may fetch by program (AGENTS.md, rule 2).
