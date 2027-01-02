#!/usr/bin/env python3
"""Load the park firmware and a name into many boards and test each one, one after the other.
  python load_parks.py <port> [firmware.bin]     new boards: load, name, test. Port: COM3 or /dev/ttyUSB0
  python load_parks.py <port> --plugs            the same for boards whose side plugs are already on: the sides are tested in the same go
  python load_parks.py <port> --sides            only the sides, after the plugs were soldered: no button, no keys, it knows each board by its number
  python load_parks.py <port> --name-only        only change the original name, keep everything else
  python load_parks.py --labels                  labels.html for the printer, 30 a page (Avery 5160): name, number, code for the phone
Needs: pip install esptool segno. Wires: GND, TX, RX, and DTR to BUTTON and RTS to RESET if the board has those holes and the adapter those pins: then nobody holds the button.
The park's own USB-C charger gives the power, so the 20 V part is tested as well; leave the adapter's 5 V wire off.
For each new board: hold BUTTON, charger in, let go of BUTTON, header in. With DTR and RTS: header in, charger in.
The names come from names.txt beside this program, one a line; without that file it asks. A park that has no plug on every side: the sides with plugs behind a comma, such as "Glacier, 134". parks.csv keeps one line per board: number, name, address, good or bad, why, temperature, Wi-Fi, sides, firmware, date."""
import csv, datetime, glob, importlib.metadata, os, pathlib, re, statistics, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).parent; LOG = pathlib.Path("parks.csv"); WAIT = float(os.environ.get("PARK_WAIT", "40"))      # seconds without a line from the board until it counts as dead
HEAD = ["number", "name", "address", "result", "why", "temp_c", "wifi_dbm", "sides", "firmware", "date", "plugs"]
LINE = re.compile(rb"PKT1 ([0-9a-f]{6}) r(\d+) f(\d+) a(\d+) t(-?\d+) h(\d) b(\d) p(\d) c(\d) n(-?\d+) w(-?\d+) u(\d+) x(\d) s(\d{4}) =(.*?)\*([0-9A-F]{4})\r?\n", re.S)

def check(d):                              # the same as in park_reset/park_name.h
    c = 0xFFFF
    for b in d:
        c ^= b << 8
        for _ in range(8): c = (c << 1 ^ 0x1021) & 0xFFFF if c & 0x8000 else c << 1 & 0xFFFF
    return c

def block(name):
    d = b"PKN1" + name.encode().ljust(24, b"\0"); return d + check(d).to_bytes(2, "big") + b"\0\0"

def name_ok(s): return len(s.encode()) <= 23 and not set(s) & set('"\\<')

def newest(files): return max(files, key=lambda f: [int(x) for x in re.findall(r"\d+", pathlib.Path(f).name)], default=None)      # rev10 is newer than rev9

def read_log():
    if not LOG.exists(): return {}
    out = {}
    for r in csv.reader(LOG.open(encoding="utf-8-sig")):
        if r and re.fullmatch(r"[0-9a-f]{6}", r[0]): out[r[0]] = dict(zip(HEAD, r + [""] * len(HEAD)))      # also the older file with two columns
    return out

def write_log(rows):
    t = LOG.with_suffix(".new")
    with t.open("w", newline="", encoding="utf-8") as f: w = csv.DictWriter(f, HEAD); w.writeheader(); w.writerows(rows.values())
    t.replace(LOG)                         # never half a file

def plan_of():
    """names.txt: {name: sides with a plug}, such as 'Glacier, 134'; nothing behind the name: all four."""
    f = HERE / "names.txt"; out = {}
    for x in (f.read_text(encoding="utf-8-sig").splitlines() if f.exists() else []):
        m = re.fullmatch(r"(.*?)\s*(?:,\s*([1-4]+))?\s*", x.strip())
        if m[1]: out[m[1]] = "".join(sorted(set(m[2] or "1234")))
    return out

def ask_name(rows):
    used = {r["name"] for r in rows.values() if r["name"] and r["result"] != "bad"}
    plan = [n for n in plan_of() if n not in used]
    while True:
        s = input(f"\nBoard {len(rows) + 1}, name" + (f" [{plan[0]}]" if plan else "") + " (Enter: " + ("this one, -: none" if plan else "none") + ", q: end): ").strip() or (plan[0] if plan else "")
        if s.lower() == "q": return None
        if s == "-": return ""
        if not name_ok(s): print('At most 23 letters (an accent counts as two), without " \\ <'); continue
        if s in used and input(f"{s} is already on another board. Use it again? (y/n): ").strip().lower() != "y": continue
        return s

def load(port, file, name):
    """Writes file and name, then starts the firmware. Returns (six digits, flash size, what went wrong)."""
    new = int(importlib.metadata.version("esptool").split(".")[0]) >= 5; o = (lambda s: s.replace("_", "-")) if new else (lambda s: s)      # esptool 5 spells its options with -
    parts = ["0x0", str(file)] if file else []
    with tempfile.TemporaryDirectory() as t:
        if name: f = pathlib.Path(t, "name.bin"); f.write_bytes(block(name)); parts += ["0x3FB000", str(f)]
        cmd = [sys.executable, "-m", "esptool", "--chip", "esp8266", "--port", port, "--baud", "460800", "--before", o("default_reset"), "--after", o("soft_reset"), "--connect-attempts", "0",
               o("write_flash"), *(["--erase-all"] if file else []), *parts]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env={**os.environ, "PYTHONUNBUFFERED": "1"}); out = ""
        for line in p.stdout: out += line; print("   ", line.rstrip()[:110])
        ok = p.wait() == 0
    mac = re.search(r"MAC:\s*((?:[0-9a-f]{2}:){5}[0-9a-f]{2})", out, re.I); six = mac and mac[1].replace(":", "")[-6:].lower()
    if "will not fit in" in out: return six, "the flash chip is too small: wrong module"
    if not ok or len(re.findall(r"hash of data verified", out, re.I)) != len(parts) // 2: return six, "not loaded"
    return six, ""

class Park:
    """What a board says over its TX hole."""
    def __init__(self, port):
        import serial                      # comes with esptool
        self.s = serial.Serial(); self.s.port = port; self.s.baudrate = 115200; self.s.timeout = .2; self.s.dtr = self.s.rts = False; self.s.open(); self.b = b""
    def restart(self):
        """A real reset over RTS, if that wire is there. Without it nothing happens, and the firmware that the loader started goes on."""
        try: self.s.rts = True; time.sleep(.1); self.s.rts = False
        except OSError: pass
    def lines(self, patience):
        """Yields each line that is whole and right, None when nothing came for a moment; ends when nothing right came for so many seconds."""
        last = time.time()
        while time.time() - last < patience:
            self.b = (self.b + self.s.read(max(1, self.s.in_waiting)))[-4000:]; got = False
            while m := LINE.search(self.b):
                if check(m[0][:m[0].rindex(b"*")]) == int(m[16], 16):
                    k = "rev flash raw temp heat button presses charger nets best up reason".split(); v = dict(zip(k, map(int, m.groups()[1:13])))
                    last = time.time(); got = True; yield dict(v, id=m[1].decode(), temp=v["temp"] / 10, sides=m[14].decode(), name=m[15].decode("utf-8", "replace"))
                self.b = self.b[m.end():]
            if not got: yield None
    def close(self): self.s.close()

def judge(p, others):
    """What is wrong with a board, from its own words. others: earlier good boards of this list."""
    bad = []; med = lambda k: statistics.median([float(r[k]) for r in others if r[k]]) if sum(bool(r[k]) for r in others) >= 3 else None
    if p["flash"] < 4096: bad.append(f"flash of {p['flash']} kB, 4096 needed")
    t = med("temp_c")
    if p["heat"] == 4 or p["temp"] < -90: bad.append("temperature sensor RT1 or its resistors: no reading")
    elif not 10 <= p["temp"] <= 40: bad.append(f"temperature sensor says {p['temp']:.0f} C")
    elif t is not None and abs(p["temp"] - t) > 4: bad.append(f"temperature sensor says {p['temp']:.0f} C, the other boards {t:.0f}")
    if not p["charger"]: bad.append("does not see the charger")
    w = med("wifi_dbm")
    if p["nets"] <= 0: bad.append("hears no Wi-Fi: antenna")
    elif w is not None and p["best"] < w - 15: bad.append(f"Wi-Fi {w - p['best']:.0f} dB weaker than the other boards: antenna")
    elif p["best"] < -85: bad.append(f"Wi-Fi only {p['best']} dBm")
    if not p["button"]: bad.append("BUTTON stays pressed")
    if p["sides"] != "0000": bad += [f"side {k + 1} is awake with nothing on it" for k, c in enumerate(p["sides"]) if c != "0"]
    return bad

def test(port, six, rows, plugs=False):
    """Listens to a board that was just loaded until it has said everything, at most WAIT seconds without a word. Returns (last words, what is wrong)."""
    park = Park(port); park.restart(); last = None; starts = 0; held = 0; more = None
    try:
        for p in park.lines(WAIT):
            if p is None: continue
            if last and (p["id"] != last["id"] or p["up"] < last["up"]): starts += 1
            last = p; print(f"\r    {p['up']:3d} s  {p['temp']:.1f} C  charger {'yes' if p['charger'] else 'no '}  Wi-Fi networks {max(p['nets'], 0)}  ", end="", flush=True)
            if p["id"] != six: return p, [f"the board on the clip says {p['id']}: was it changed?"], ""
            if starts >= 3: return p, ["starts again and again"], ""
            if p["up"] >= 9 and p["nets"] >= 0:
                if p["button"] or held >= 10: break
                if not held: print("\n    Let go of BUTTON.")
                held += 1
            elif p["up"] >= 25: break
        if plugs and last:
            _, q, more = side_test(park, six, lambda s: plugs)
            if more is None: more = ["went silent during the side test"]
    finally: park.close(); print()
    if not last: return None, ["loaded, but the firmware says nothing: 3.3 V, module or TX"], ""
    bad = judge(last, [r for r in rows.values() if r["result"] == "good" and r["number"] != six])
    return last, [b for b in bad if not (more and "awake" in b)] + (more or []), "" if more is None else "good" if not more else "bad"

def outliers(rows):
    """The first boards had nothing to be compared with: at the end every good one is held against all others."""
    g = [r for r in rows.values() if r["result"] == "good"]
    for k, far, what in (("wifi_dbm", 15, "dB weaker Wi-Fi than"), ("temp_c", 4, "C away from")):
        v = {r["number"]: float(r[k]) for r in g if r[k]}
        if len(v) >= 4:
            m = statistics.median(v.values())
            for r in g:
                d = m - v.get(r["number"], m); d = d if k == "wifi_dbm" else abs(d)
                if d > far: print(f"Look again at {r['name'] or r['number']}: {d:.0f} {what} the middle one.")

def bell(good): print("\a" * (1 if good else 3), end="", flush=True)

def new_boards(port, file, only, plugs):
    rows = read_log(); print("Firmware:", file.name if file else "not touched, names only")
    while (name := ask_name(rows)) is not None:
        if only and not name: continue
        print("Hold BUTTON, charger in, let go of BUTTON, header in (with DTR and RTS wired: header in, charger in). The lights may flash white.\nWhile it loads and tests: meter from GND to the 20V pad at each side, under 0.5 V.")
        six, wrong = load(port, file, name)
        if not six: print("NOT loaded. Clip and charger off, and try this board again."); bell(False); continue
        r = rows.get(six) or dict.fromkeys(HEAD, ""); r.update(number=six, name=name, address=f"wled-{six}.local", date=f"{datetime.date.today()}", plugs=plan_of().get(name, r["plugs"] or "1234"))
        if file: r["firmware"] = file.stem
        if only and not wrong: rows[six] = r; write_log(rows); bell(True); print(f"Good: {six} is now {name}."); continue      # a park that has a Wi-Fi does not talk
        p, bad, r["sides"] = (None, [wrong], "") if wrong else test(port, six, rows, plugs and r["plugs"])
        if not bad:                        # two things only a person can see
            a = input("    All 16 lights red, then green, then blue? And under 0.5 V from GND to the 20V pad of all four sides? (Enter: yes, l: lights wrong, s: a side is live): ").strip().lower()[:1]
            bad = ["lights"] if a in ("l", "n") else ["a side is live with nobody there: its transistor Q1 to Q4"] if a == "s" else []
        if p: r.update(temp_c=f"{p['temp']:.1f}" if p["temp"] > -90 else "", wifi_dbm=p["best"] if p["nets"] > 0 else "")
        r.update(result="bad" if bad else "good", why="; ".join(bad)); rows[six] = r; write_log(rows); bell(not bad)
        print(f"BAD, set it aside: {r['why']}." if bad else f"GOOD: {name or 'no name'}, {six}. Next board.")
    outliers(rows); n = [r["result"] for r in rows.values()]; print(f"{n.count('good')} good, {n.count('bad')} bad. They are in {LOG.resolve()}")

def side_test(park, six, plugs, patience=40):
    """First nothing may be on the sides: one that is awake by itself has a bridge between legs 3 and 4, or its transistor is fitted wrong. Then the testers go on, with the power on: a side is dead until the tester joins
    legs 3 and 4, and the tester takes 4 mA. Returns what is wrong, or None when the board was lifted or another one came. six: None takes the first board that speaks. plugs(six): its sides with a plug, such as "134"; the others must stay asleep."""
    begun = None; told = False; p = None
    for p in park.lines(patience if six else 3):
        if p is None: continue
        if six is None: six = p["id"]
        if p["id"] != six: return six, p, None
        if begun is None:
            if p["sides"] == "0000" and p["up"] >= 3: begun = p["up"]; bell(True); want = plugs(six); print(f"\n{p['name'] or six}: nothing awake, right. Put testers on side {', '.join(want)} now.")
            elif p["up"] >= 3 and not told: told = True; since = p["up"]; print(f"\n{p['name'] or six}: take everything off its sides first.")
            elif told and p["up"] > since + 15: return six, p, [f"side {k + 1} is awake with nothing on it: bridge between legs 3 and 4, or its transistor" for k, c in enumerate(p["sides"]) if c != "0"]
            continue
        print("\r    " + "  ".join(f"side {k + 1} {'good' if c == '4' else '....' if str(k + 1) in want else 'no plug'}" for k, c in enumerate(p["sides"])), end="  ", flush=True)
        if all((c == "4") if str(k + 1) in want else c == "0" for k, c in enumerate(p["sides"])): print(); return six, p, []
        if p["up"] > begun + 45: print(); why = {"0": "not felt: legs 3 and 4", "1": "felt, but no number: legs 3 and 4, or the data link", "2": "hears another park", "3": "felt, but no number: the data link"}; return six, p, [f"side {k + 1}: {why[c]}" if str(k + 1) in want else f"side {k + 1}: awake without a plug" for k, c in enumerate(p["sides"]) if c != ("4" if str(k + 1) in want else "0")]
    return six, None, None

def note_sides(rows, six, p, bad):
    r = rows.get(six)
    if r is None: r = dict.fromkeys(HEAD, ""); r.update(number=six, name=p["name"], address=f"wled-{six}.local", why="never loaded with this list"); rows[six] = r
    r["sides"] = "; ".join(bad) or "good"; r["date"] = f"{datetime.date.today()}"; write_log(rows); bell(not bad)
    print("BAD: " + r["sides"] if bad else "GOOD, if both lights of every tester are lit and two green lights glow at each of these sides. Next board.")

def sides(port):
    rows = read_log(); print("For each board: charger in, header in, nothing on its sides yet. Ctrl+C ends."); park = Park(port); done = None
    try:
        while True:
            six, p, bad = side_test(park, None, lambda s: (rows.get(s) or {}).get("plugs") or "1234")
            if bad is None: done = None; continue
            if six != done: note_sides(rows, six, p, bad); done = six
            for q in park.lines(3):        # until this board is gone
                if q and q["id"] != six: break
    except KeyboardInterrupt: pass
    finally: park.close()
    left = [r["name"] or r["number"] for r in rows.values() if r["result"] == "good" and r["sides"] != "good"]; print("\nSides not good yet:", ", ".join(left) or "none")

def labels(rows, out="labels.html"):
    """One label a good board, 2 5/8 by 1 inch: name, number, address, and the code that lets a phone join this park's setup network."""
    import html, segno
    L = [r for r in rows.values() if r["result"] in ("good", "")]; cell = []
    for r in L:
        q = segno.make(f"WIFI:T:WPA;S:WLED-{r['number']};P:wled1234;;", error="m", micro=False).svg_inline(scale=1, border=4, omitsize=True)
        cell.append(f"<div>{q}<p><b>{html.escape(r['name'] or 'Park')}</b><br>wled-{r['number']}.local/map<br><i>First start: scan, or join WLED-{r['number']}, password wled1234. Charger: USB-C with 20 V, 30 W; a phone charger stays dark</i></p></div>")
    css = "@page{size:letter;margin:0}body{margin:.5in .1875in 0;display:grid;grid-template-columns:repeat(3,2.625in);column-gap:.125in;grid-auto-rows:1in;font:8.5pt Arial}div{display:flex;align-items:center;overflow:hidden;break-inside:avoid}svg{width:.94in;height:.94in;flex:none}p{margin:0 4pt 0 2pt}b{font-size:11pt}i{font-size:6.5pt}"
    pathlib.Path(out).write_text(f"<!doctype html><meta charset=utf-8><title>Park labels</title><style>{css}</style>" + "".join(cell), encoding="utf-8"); print(f"{out}: {len(L)} labels. Open it in a browser and print at 100 %, no margins.")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]; flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if "--labels" in flags: labels(read_log()); sys.exit()
    if not args or flags - {"--sides", "--name-only", "--plugs"}: sys.exit(__doc__)
    if "--sides" in flags: sides(args[0]); sys.exit()
    only = "--name-only" in flags; f = None if only else pathlib.Path(args[1]) if len(args) > 1 else newest([*HERE.glob("park-wled-*.bin"), *HERE.glob("build/park-wled-*.bin")])
    if not only and not f: sys.exit("No firmware file found beside this program.")
    new_boards(args[0], f, only, "--plugs" in flags)
