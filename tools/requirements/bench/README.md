# Requirements interview bench

A regression test for `skills/requirements-dialogue`: an interviewer agent gets only a board's prompt
(`<board>/prompt.txt`); a second agent plays the owner from `<board>/stakeholder_brief.md` (the answers the design
README had assumed, plus one line per requirement in `designs/<board>/requirements.yaml`); a third agent scores
the interviewer's final `requirements.yaml` against the brief, fact by fact.

- Owner prompt: `owner_prompt.txt` (replace BOARD). The owner may read only its brief and the current question.
- Interviewer: follow the skill; must not read `designs/<board>/`, `tools/layout/boards/<board>/` or the brief.
- Agents in this harness cannot start agents, so the session that runs the bench relays: the interviewer
  writes each question to a file, the owner writes each answer to a file, the relay only says "next".
- Score: atomic facts from the brief, each CAPTURED / CONFLICT / MISSING in the final file; also questions
  asked, bare "yes" or letter replies, "no preference" replies, facts that arrived only at sign-off.

Result 2026-12-26 (Opus 5.5 in all three roles; `scores-2026-12-26.md`): all five interviews reached a
signed-off file that passes the stage gate, 8-12 questions each; 179 of 239 facts captured (75 %), 5 conflicts.
Transcripts, final files and summaries: project files `requirements-stage/interviews-2026-12-26/`.

Caveats: the owner is a model reading a brief, so it answers more fully and more consistently than a person;
five boards is a regression check, not a leaderboard; the briefs were written from the same READMEs the
reference `requirements.yaml` files came from.
