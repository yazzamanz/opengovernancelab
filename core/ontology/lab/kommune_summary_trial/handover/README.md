# Handover from the UI session (#635)

What was used for the eight summaries in #734. Not for the portal and not for main.

- `write.md`: the writer's instructions, with the list of faults found in the older texts. The two points on technology and on the projection test were added afterwards, since the writers missed them.
- `check_b1.md`: the blind reader's instructions. The reader opens every outside fact and judges every sentence, and sees none of the writer's notes. Give the same rules to a third reader for each changed sentence.
- `scout.md`: how to look for the council's decision, cheaply, before any text is paid for. Result in `council_decisions.md`.
- `read.py URL OUT`: reads a page or PDF, asks robots.txt first and stops when it says no.
- `gate.py figures CODE` and `gate.py check CODE FILE`: the build's figures, and the project's gate. `sent_b1.py CODE`: cuts a text into sentences for the reader. `ready.sh CODE`: both, and looks every quote up.

The scripts point at a folder in the session that wrote them (`/tmp/claude-0/s/.../b635`), with the portal's data files `kommuner.json`, `sa.json`, `fc.json` and `k/CODE.json` in it. Change that path first.

**Measured:** about 245,000 tokens to write and 146,000 to read one summary, 36,000 for the later readings. The search cost about 18,000 per kommune.

**What helped most:** the council's decision in the writer's hand from the start, the list of faults, and corrected texts as the model to follow. An old text with the faults in it is copied, faults and all.
