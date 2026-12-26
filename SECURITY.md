# Security and harmful errors

How to tell Open Governance Lab about a vulnerability, or about an error that can harm someone. This is a private initiative, not a public body's service.

## What is in scope

- **The code** in this repository, on the `main` branch, including the function that receives reports from the portal.
- **The portal** (Forvaltningstvilling Norge) as it is published from `main`.
- **The published data**: the portal's tables and export files. For example personal data that should not be there, or a wrong link that shows a kommune a duty it does not have.
- **Text written by AI**: today the drafts marked "Ikke validert", and later the answers ([#201](https://github.com/yazzamanz/opengovernancelab/issues/201)) and summaries ([#202](https://github.com/yazzamanz/opengovernancelab/issues/202)) once they are on the portal. For example text that is not marked as AI, or that states something its references do not say.

Faults at the publishers of the sources, or at GitHub or Netlify, go to them. If the portal repeats a source's fault in a harmful way, tell us too.

## Report privately

Report privately if it is a vulnerability, if personal data is exposed, or if saying it in public would make the harm worse.

1. Open the repository's [Security tab](https://github.com/yazzamanz/opengovernancelab/security) and choose **Report a vulnerability**. This needs a GitHub account. The report is not public.
2. If that button is not there, private reporting is not turned on. Open an [issue](https://github.com/yazzamanz/opengovernancelab/issues/new) that says only that you have something to report privately, with **no details**, and wait to be told where to send them.

Say what you saw, where (the address or the file), how to see it again, and what harm you think it can do. Do not copy personal data into the report: say where it is.

**Do not use "Si fra" on the portal for this.** It needs no account, but every report there becomes a public issue.

An ordinary error that is safe to say in public (a wrong reference, a wrong figure) goes to "Si fra" or to an ordinary issue.

## What you can expect

We aim to answer a private report within seven days, and to say what we will do about it. It is an aim, not a guarantee: the project is small. Please give us time to fix the fault before you write about it in public.

## Testing with care

Test on your own copy: the code and the data build are open. On the published portal, do not load it heavily, and do not send test reports through "Si fra", since each one becomes a public issue. Do not read, change or keep other people's data.

## What we choose not to publish

Openness is the default: the code and the way the data is built are public. The exceptions:

- **Personal data.** A person is named only in an official role in an open source (rule 7 in [the contract](docs/contract/CONTRACT.md)). A private person who answers a consultation or writes to Stortinget as themselves is not named.
- **Small cells.** A count over few people can point to one of them. The smallest count of readers' use or reports that is published is 10. A smaller one, zero too, is written `under 10`. Hard checks on every build and every export stop a publication that breaks this ([`privacy.py`](core/publish/ogl_publish/privacy.py), `SMALLEST_CELL`; [the contract](docs/contract/CONTRACT.md#fields-that-could-be-about-a-person)). They know a count of readers by the words in the name of its table, input, file or field.
- **Data that is sensitive when combined.** Figures that are harmless one by one can identify or expose someone when joined. Such a join is not published.

## No paid bounty

There is no bug bounty, and no report is paid. Whether to start one is a later decision for the owner. It would need a budget for rewards, a place to run it (a bounty platform, or GitHub's private reports), someone with time to sort and answer the reports, and written terms for scope and for what testers may do.
