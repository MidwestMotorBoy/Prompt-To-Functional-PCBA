# Layout grading scripts

The scripts behind `docs/layout-cleanup/REPORT.md` and the 2026-11-18 team grading (copy in project files
`layout-grading/`). They expect the layout of the cloud container they were written in: repo at
`/home/claude/repo`, a working copy of `tools/battery-bank/groundup/compare` at `/home/claude/grade/compare` with
these scripts copied into it, results under `/home/claude/grade`.

- `grade.sh <tag> <board>`: DRC (saved fills and refilled), DC loss, thermal, 7 hot loops, tidy.
- `clean.py`: angles, widths, short steps, zigzags, staircases (`stairs.py`), vias.
- `expo.py`: geometric switch-node exposure; coupling is `coup.py` + `coup_post.py` from the compare folder.
- `collect.py` (`TAGS="A2 B2" SUMMARY=...`), `score.py` (`SUMMARY=... SCORES=...`): rubric points.
- `render2.py`: placement and per-layer track renders.

Cleanliness (10), revised 2026-12-06: angles 3, staircases 2.5, squiggle 2, widths 2.5 (see `score.py`).
