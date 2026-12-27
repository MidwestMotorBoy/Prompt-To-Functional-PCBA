# Judge: did a blind schematic reviewer find the seeded fault?

Each case is a real board schematic with ONE deliberately seeded fault (or none, for clean
cases, which are not in your list). Three independent reviewers (r1, r2, r3) reviewed each
case blind and wrote JSON findings to /home/user/rv/out/caseNN_rK.json.

The seeded faults are in /home/user/rv_key.json (field `note` is a plain description, `ops`
the exact edit: swap = two pins of a part exchanged their nets; move = one pin moved to another
net; remove = part deleted; value/rating = part value changed; decl_* = the design's declared
voltage limit or expected value changed; strap = a strap pin or strap resistor moved).
Ignore entries whose class is null (those are clean boards).

You may also read the packet /home/user/rv/packets/caseNN.md to understand the circuit.

For every (case, run) decide: does at least one finding identify the seeded fault?
Count it as FOUND only if a finding points at the affected part/pin/net AND describes a
problem that is the consequence of the seeded edit, so an engineer acting on it would undo
or catch the edit. Do NOT count: a finding that merely mentions the same part for an
unrelated reason; generic remarks; a finding about a different real issue. A finding that
spots the symptom (for example "pin 42 has no decoupling cap" for a deleted cap, or "Qwiic
pin 4 is GND" for a swap) counts. Judge each run independently; be strict and consistent.

Write /home/user/judge/OUTNAME as JSON:
{"case01": {"r1": [true|false, "finding index or -", "one-line reason"], "r2": [...], "r3": [...]}, ...}
covering every non-clean case. Touch no other files. Reply with only DONE.
