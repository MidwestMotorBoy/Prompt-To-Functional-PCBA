"""fake_agent.py <prompt file> <cwd>: stands in for an agent in test_team.sh. Placer: a stored usbdev placement; judge: a
verdict per prompt (B wins when its placement is stored as better, else A; ties for equal); lead: candidate 1's moves."""
import sys, os, re, json, random, shutil
pf, cwd = sys.argv[1:]; task = re.search(r"Read (\S+) and follow", open(pf).read()).group(1)
X = os.environ["FAKE_PLACEMENTS"]
if task.endswith("batch.txt"):
    for l in open(task):
        l = l.strip()
        if not l.endswith(".txt") or not os.path.exists(l): continue
        p = open(l).read(); vid = re.search(r'"id": "([^"]+)"', p).group(1); out = re.search(r"to (\S+\.json) and return", p).group(1)
        if os.environ.get("FAKE_SHORT") and random.random() < 0.3 and not os.path.exists(cwd + "/.short"): open(cwd + "/.short", "w"); continue
        json.dump(dict(id=vid, winner=random.choice("AB"), margin="slight", worst_A="C201 far", worst_B="U1 turned", reasons=[]), open(out, "w"))
elif os.path.isdir(os.path.join(cwd, "candidates")):
    shutil.copy(os.path.join(cwd, "candidates", "1", "moves.txt"), os.path.join(cwd, "final_moves.txt")); open(os.path.join(cwd, "NOTES.md"), "w").write("kept 1")
else:
    k = sum(1 for _ in os.scandir(os.path.dirname(cwd)) if _.is_dir() and _.name.startswith("r") and os.path.exists(_.path + "/final_moves.txt"))
    shutil.copy(os.path.join(X, "A%d.txt" % (k % 3 + 1)), os.path.join(cwd, "final_moves.txt")); open(os.path.join(cwd, "NOTES.md"), "w").write("placed")
