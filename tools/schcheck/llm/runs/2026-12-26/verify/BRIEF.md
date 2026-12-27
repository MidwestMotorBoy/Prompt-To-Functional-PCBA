# Verify reviewer-flagged issues against datasheets

Blind reviewers flagged possible real design issues on our clean test boards. Your job: decide, for each issue
assigned to you, whether it is REAL, NOT REAL, or UNCONFIRMED, from datasheets and circuit arithmetic, not memory.

Repo: /home/user/prompt-to-functional-pcba (read only, do not edit or commit anything there).
Designs: designs/<board>/top.py (design-as-code; parts, values, nets, notes) and designs/<board>/README.md.
Monolith (Battery Bank) is in spikes/01-blocks-as-code/design/ (python blocks), limits in spikes/02-seeded-faults/limits.
The design may have been changed by open PRs. Check each issue against these too:
  git -C /home/user/prompt-to-functional-pcba show origin/claude/project-thread-6qb6g7:designs/<board>/top.py   (PR 26, sourcing fixes)
  git -C /home/user/prompt-to-functional-pcba show origin/claude/project-thread-sor8ku:designs/<board>/top.py   (PR 27, sim fixes)
  origin/claude/project-thread-les0xn (PR 30, bring-up plans: designs/<board>/bringup/plan.md may mention the issue)
Datasheet text (pdftotext -layout) is in /home/user/ds/*.txt. Original PDFs in /mnt/user-data/uploads/**/ .
Rating tables already read: /mnt/project-files/datasheet-limits/testboard_packets/*.md and the limits json files in the repo.
Missing datasheets (not downloadable here): CH224K, SMAJ/SMBJ TVS (Littelfuse), WS2812B, SQJ409EP, LT3757, HT75xx,
BAV199DW, SHT4x. For those you may use WebSearch (standard mode) for the specific number; say where it came from.
Do not fetch vendor sites (blocked). No other web use.

For each issue give: verdict, the evidence (datasheet name + page/section + the number, or the arithmetic), whether
the open PRs already change it, and a one-line suggested fix if real. Be strict: "REAL" only when a datasheet number
or clear arithmetic shows the board violates a limit or will not work as specified; a design-margin concern that
stays inside every limit is "MARGIN" (say how much margin). Write your answer to /home/user/ds/OUT_<name>.md and
touch no other files. Reply with only DONE.
