# How the kinds of duty are judged

`ogl_ontology.duties.kinds` gives each sentence the duty reader marks a kind and a level in the result chain, by written rules (issue #271). This folder holds the test of it.

## The draw

The candidates are split by `sha256("look|" + candidate id)`. Those whose checksum begins with 0 to 4, about 5 in 16, were used to write the rules. The test is drawn from the rest.

From the rest, up to 15 sentences are taken of each kind the rules gave, and 15 the rules call `unknown`, in the order of `sha256("duty-kind-test-1|" + id)`. An id is the candidate's id and the number of the sentence in it. The same sentence in two places is drawn once. A kind with fewer than 15 is read whole.

`sample.json` holds the ids by kind, so whoever opens it sees what the rules said. `python core/ontology/lab/run_duty_kind_test.py draw GRAPH.json --out DIR` writes the sentences, mixed so that the order does not show it. A blind reading rests on being given that file alone.

## In what order, and what the builder had seen

This is the builder's own account. **The history cannot show it:** the builder's 155 answers were committed 27 seconds after the rules, this question and the draw, and nothing in the repository says when they were written.

By that account, the rules were finished, the draw was made and committed, and the builder, an AI session, then read the mixed sentences and answered them in one pass, with no second look. The second reader's answers came last, and the builder had not seen them. The rules were not changed after a sentence was judged.

Before the rules were finished, the builder had seen:

- From the part used for the rules (403 of the 1,233 candidates): up to three sentences from each of 110 candidates, and then more than 300 sentences, some of them several times with the kind a first version of the rules gave.
- **From all candidates, the test's too:** a list of about 170 words that most often stand right after the marked words, with their counts. Some verbs in the rules may come from that list. So the test sentences were not read, but the test is not wholly apart from the rules.
- The sentences quoted in earlier issues, pull requests and notes about the duty reader.

The builder knew the rules when judging, and so was not blind to what they would say.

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

## For the next count

The question above is the one version 1 was judged by, and is left as it was. It does not settle whether the smallest size of an elected body is a `norm` or `organisation` (kommuneloven § 5-5, 8 of the 15 drawn norms), and the two readers answered differently. Proposed rule, until a person with legal knowledge says otherwise: how many members a body has is `organisation`; `norm` is for the people, time, space or money that must go into a task or a service.

## The files

- `labels_builder.json`: the builder session's answers. The builder wrote the rules.
- `labels.json`: a second reader's, a separate AI agent that got this question and the drawn sentences, and was not told what the rules said. It is not the QA session.
- `counts.json`: the figures, with checksums of the draw and the labels.

Both readers are AI sessions. No lawyer has judged a sentence.

**Not done:** issue #271 also asks for a test against the change tables in DFØ 2024:10. The report is not in the repository, and its address is not one the project may fetch by program (AGENTS.md, rule 2).
