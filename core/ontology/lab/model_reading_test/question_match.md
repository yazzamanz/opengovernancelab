# Task: which section does this checklist point rest on?

`match_points.md` holds points from a checklist that caseworkers use when they handle building applications in Norway. The `match_sections*.md` files hold sections of law and regulations, each with a code (K001 ...). For each point, find the section that is its legal basis: the section a caseworker would cite for that check. Read the sections yourself; do not use a script or word search to decide.

Answer with the best section first, and a second one only if it could equally well be the basis.

## Answer
Write one JSON object to the answer file you are told, with every point, and nothing else:

{"P01": ["K012"], "P02": ["K101", "K007"]}
