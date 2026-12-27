---
name: requirements-dialogue
description: First stage of a board - turn a short prompt into an agreed requirements.yaml by asking the owner one multiple-choice question at a time, with a recommended answer first, checking power, heat, area and cost budgets in code as answers arrive, and ending with a one-page summary the owner signs. Then compile it into budgets.json and mech.json. Use when a new board starts from a prompt, when a design's requirements were assumed and need the owner's answers, or when a requirement changes mid-design.
---

# Requirements dialogue: prompt in, signed requirements out

The owner is a reviewer. Most of the time the answer should be "yes" or a letter, so every question carries a
recommended answer the owner can accept in one word. The slot list, not your judgement, decides what gets asked:
models differ a lot in whether they ask at all, and a question nobody asked becomes an assumption nobody saw.
The code gate, not you, decides whether the budgets close: LLM reviewers miss most requirement defects.

Tools (repo root): `R=tools/requirements/req.py`

| Command | What it tells you |
|---|---|
| `python3 $R coverage <req.yaml>` | each slot Clear / Partial / Missing, and the next questions in order |
| `python3 $R gate <req.yaml> --draft` | every check except sign-off; run after each answer |
| `python3 $R gate <req.yaml>` | the stage gate: also fails on open, assumed or missing mandatory slots |
| `python3 $R summary <req.yaml> --out=<dir>/summary.md` | the one-page sign-off summary |
| `python3 $R emit <req.yaml> <design dir> [--write]` | the budgets.json and mech.json keys the requirements own, as a diff; `--write` merges them |

File format and every check: `tools/requirements/README.md`. Worked example: `designs/hvboost/requirements.yaml`.

## 1. Draft from the prompt (no questions yet)

1. Create `designs/<board>/requirements.yaml` with `design`, `tags` (power, hv, motor, analog, usb, mcu,
   battery, rf: they decide which slots are mandatory, see `tools/requirements/slots.yaml`) and the prompt verbatim.
   A requirement's slot may be a sub-slot (`load.motor`, `faults.short`): it counts toward its parent slot.
2. Write one requirement per fact the prompt states: `source: stated`, `status: agreed`. Split compound
   sentences: one `shall` each. Keep your own additions out of a stated requirement: "12-24 V in" is stated,
   "clamped at 38.9 V" is yours and goes in a separate `assumed` requirement, or it is never asked.
   Parts, packages and reference circuits the prompt names go in `parts_fixed` (`{part, ref, why, req}`). A number in the prompt goes in `value` with its unit; "about 50 x 30 mm" is a
   stated target, not a hard limit, so say so in the rationale.
3. For every other mandatory slot, write your best default as a requirement with `source: assumed`,
   `status: open`. These are the answers you will propose, not decisions.
4. Fill `budgets` (power, thermal, area, cost) and `mech` from the drafts. Rough is fine: a parts list by package
   class (`tools/requirements/area_table.json`), losses by block, prices as estimates. The point is to find the
   impossible combination before the owner has answered around it. On a high-voltage board set
   `budgets.area.spacing_factor` to 1.15-1.3 for the gaps courtyards do not show.
5. Run `gate --draft`. **A budget failure is your first question**, ahead of the slot order (step 2 below). The HV
   Boost prompt asked for 50 x 30 mm; its parts' courtyards alone filled 98 % of that. That had to be a question
   on turn one, not a silent change found at layout. Try the options on a scratch copy first (`gate --draft` on
   each), so every option you offer is one that passes, with its computed number; put your recommended fix in the
   draft so the draft passes while the question waits.

## 2. Ask, one question at a time

Order: budget failures first, then `coverage`'s list (goal slots, then constraints, then details, each by
impact x uncertainty). Ask goal and constraint slots before any architecture work: a goal question answered
late is worth almost nothing because the work done on the wrong goal is thrown away.

A slot is Clear only when none of its must-requirements is still open or assumed, so a prompt that states part of
a slot (12-24 V in) still leaves the rest of it (the surge clamp) on the list. `coverage` names the ids to settle.

Every question has this shape, and nothing else in the message:

```
**Q3 of about 8: input transients** (slot source.transients)
Why it matters: the clamp level becomes the voltage rating of every part on the supply side.

| | Answer |
|---|---|
| **A (recommended)** | Bench adapter only: clamp at 26 V after the fuse, survive a reversed plug by blowing the fuse |
| B | Automotive 12 V: survive a 40 V load dump (needs a 60 V front end) |
| C | Something else (say what) |

Reply with a letter, "yes" for A, or a short answer.
```

Rules for the question (check each one before you send it, as a separate pass: they are easy to break all at once):

- One slot per question. Do not mix a voltage question with a connector question.
- 2-4 options that exclude each other, the recommended one first and marked, each concrete (numbers, part
  classes), plus "something else". The recommended option is the one in the draft.
- Say what changes downstream in the "Why it matters" line, in one sentence.
- Ask for needs, not for designs, unless the option is your proposed default ("which controller?" is your job;
  "is 100 kHz switching OK given the 12 x 12 mm inductor it needs?" is a fair default to confirm).
- Ask what the owner can answer. If the answer is a computation (a drive current from a bus standard, a
  dropout from a datasheet), compute it, write it as `source: derived`, and do not spend a question on it.
- Never fix a budget by silently changing something the owner named or stated (a part, a package, a size):
  that change is the question. In the simulated interviews an agent moved a named LQFP MCU to QFN to make the
  area pass, and the owner never saw it.
- Surface tacit assumptions: blank firmware, a reversed or hot-plugged supply, what the wires are and which
  side they enter from, who touches the board.
- Never show the queue of later questions. Give the running count ("Q3 of about 8") so the owner can see the end.
- When the owner's answer contradicts an earlier one, the next question is the contradiction, with both options.
- Jargon is fine for this owner; vague words are not ("small", "low noise": ask for the number).

Send one question, then stop and wait: in a chat the question is your whole turn. If no owner can be reached
(a batch run), write the next question to the transcript and stop; do not answer it yourself.

## 3. After each answer

1. Apply it to the requirement at once: replace the text and value, set `source` (`stated` if the owner gave it
   or changed your option, as in "A, but 5.5 V"; `default-accepted` if they said yes to your option as it was),
   `status: agreed`. "No preference, you pick" is an answer: take your recommended option, `source:
   default-accepted`, `status: agreed`, and log the reply as it was, so the slot leaves the queue.
   A part the owner names goes into `parts_fixed`. Work the owner must do outside the dialogue (get a quote,
   check a datasheet) goes into `actions` (`{what, who}`); the summary lists both. Do not append a second requirement
   that contradicts the first; edit the first.
2. Log it under `clarifications`, one session per date:
   `clarifications: [{session: 2026-12-26, qa: [{q: "Q3 input transients", a: "B", applied_to: [SRC-004]}]}]`.
3. Update the budgets the answer touches, run `gate --draft`. A new budget failure jumps the queue. An answer
   that sets a new number (a size, an efficiency, a clamp level) usually touches more than its own slot: check
   every budget it feeds. Put clamp levels and the parts on the clamped net into `budgets.voltage.clamps`, and
   any regulator behind series drops (a fuse, a diode) into `budgets.voltage.headroom`, so the gate checks them.
4. "Not needed" means `status: waived` with `waiver: {date, by: owner, reason}`, not a deleted requirement.

## 4. When to stop

Stop asking when either is true:

- `coverage` lists nothing whose answer would change the architecture, a part rating, safety, or what is
  measured at bring-up; or
- the question budget is spent: about 8 questions for a small digital board, 12 for a power or high-voltage
  board, per round. The rest stay `assumed` and go to the summary.

A second, short round is right when the next stage (schematic or architecture) finds a fork the requirements do
not settle. Ask it then, in the same shape, and log it as a new clarification session.

## 5. Summary and sign-off

1. `summary --out=designs/<board>/out/requirements-summary.md`. It lists the budgets, then what still needs an
   answer, then every assumed answer, then what was agreed. Post it to the owner with one line: "Reply yes to
   accept every assumed answer, or name the ids to change."
2. On "yes": every `assumed` becomes `default-accepted`, `agreed`. On "yes except PWR-003 = 24 V": apply the
   change, re-run the gate, and post only what changed.
3. `gate` (without `--draft`) must pass. Then `emit <design dir>` shows the diff against any existing
   budgets.json and mech.json; check it, then `emit --write`. Only the keys the requirements own are replaced
   (operating point, copper loss budget, rise limit, outline, holes, connector edges); hot loops, noise limits,
   layout rules and fixed connector coordinates come from the schematic stage and are kept.

## 6. A change mid-design

A changed requirement is edited in place, logged as a clarification with the date, and the gate and emit run
again. The emit diff lists exactly which budgets.json and mech.json keys moved; the stages that read those keys
(see each requirement's `consumers`) are the ones to re-run.

## Measured (2026-12-26, five test boards, simulated owner)

Five interviewers (Opus 5.5) each got only a board's prompt; a separate agent played the owner from the answers
the design README had assumed. All five reached a signed-off file that passes the stage gate, in 8-12
questions. A third agent scored the result against the owner's hidden answers: 179 of 239 facts captured (75 %;
68-100 % per board), 5 conflicts. Each interviewer caught a budget failure in its own first draft (area on all
five, LDO heat on the USB board), and three caught a fault no check covered then (clamp above a part rating,
LDO dropout behind a fuse and diode, a header longer than the space between corner holes); the gate now checks
all three. Most misses were parts the owner already had in mind, hence the `parts.named` slot. 26 % of the
captured facts arrived only at sign-off: the summary is doing real work, so keep it complete.

## What this stage does not do

- Pick parts or the architecture (that is the next stage; requirements may name a part when the owner did).
- Write layout rules, hot loops or noise limits (the schematic stage writes those into budgets.json).
- Replace the owner's safety review on high-voltage or battery boards. The `safety` slot records what was
  agreed; it proves nothing.
