#!/usr/bin/env python3
"""Load the park firmware and a name into many boards, one after the other: python load_parks.py <port> [firmware.bin]
Only change the original name, keep everything else: python load_parks.py <port> --name-only
Needs: pip install esptool. Leave the adapter plugged in. For each board: type its name, hold BUTTON, press the clip on, let go of BUTTON when the numbers run.
The name stays through every reset; users can put their own over it on the map page. Writes the six digits and the name of each park to parks.csv."""
import csv, os, pathlib, re, subprocess, sys, tempfile

def check(d):                              # the same as in park_reset/park_name.h
    c = 0xFFFF
    for b in d:
        c ^= b << 8
        for _ in range(8): c = (c << 1 ^ 0x1021) & 0xFFFF if c & 0x8000 else c << 1 & 0xFFFF
    return c

def block(name):
    d = b"PKN1" + name.encode().ljust(24, b"\0"); return d + check(d).to_bytes(2, "big") + b"\0\0"

def ask_name(n):
    while True:
        s = input(f"\nBoard {n}, name (Enter: none, q: end): ").strip()
        if len(s.encode()) <= 23 and not set(s) & set('"\\<'): return s
        print('At most 23 letters (an accent counts as two), without " \\ <')

def load(port, file, name):
    parts = ["0x0", str(file)] if file else []
    with tempfile.TemporaryDirectory() as t:
        if name: f = pathlib.Path(t, "name.bin"); f.write_bytes(block(name)); parts += ["0x3FB000", str(f)]
        cmd = [sys.executable, "-m", "esptool", "--chip", "esp8266", "--port", port, "--baud", "460800", "--before", "no_reset", "--after", "no_reset", "--connect-attempts", "0",
               "write_flash", *(["--erase-all"] if file else []), *parts]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); out = ""
        for line in p.stdout: out += line; print("   ", line.rstrip())
        ok = p.wait() == 0
    mac = re.search(r"MAC:\s*((?:[0-9a-f]{2}:){5}[0-9a-f]{2})", out, re.I)
    return mac and mac[1].replace(":", "")[-6:].lower() if ok and len(re.findall(r"hash of data verified", out, re.I)) == len(parts) // 2 else None

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--name-only"]; only = "--name-only" in sys.argv
    if not args: sys.exit(__doc__)
    here = pathlib.Path(__file__).parent; files = sorted([*here.glob("park-wled-*.bin"), *here.glob("build/park-wled-*.bin")])
    file = None if only else pathlib.Path(args[1]) if len(args) > 1 else files[-1] if files else sys.exit("No firmware file found beside this program.")
    done = {}; log = pathlib.Path("parks.csv")
    if log.exists(): done = {r[0]: (r[1:] + [""])[0] for r in csv.reader(log.open(encoding="utf-8")) if r}
    print("Firmware:", file.name if file else "not touched, names only")
    while (name := ask_name(len(done) + 1)).lower() != "q":
        if only and not name: continue
        print("Hold BUTTON, press the clip on, let go of BUTTON when the numbers run.")
        six = load(args[0], file, name)
        if not six: print("NOT loaded. Lift the clip and try this board again."); continue
        done[six] = name
        with log.open("w", newline="", encoding="utf-8") as f: csv.writer(f).writerows(done.items())
        print(f"Good: {name or 'no name'}, wled-{six}.local. Write {six} on the NAME line. Lift the clip.")
