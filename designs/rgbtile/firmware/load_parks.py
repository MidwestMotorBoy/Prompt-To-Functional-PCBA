#!/usr/bin/env python3
"""Load the park firmware into many boards, one after the other: python load_parks.py <port> [firmware.bin]
Needs: pip install esptool. Leave the adapter plugged in. For each board: hold BUTTON, press the clip on, let go of BUTTON when the numbers run.
Writes the six digits of each park (its name on the network until you give it one) to parks.csv."""
import csv, pathlib, re, subprocess, sys

def load(port, file):
    cmd = [sys.executable, "-m", "esptool", "--chip", "esp8266", "--port", port, "--baud", "460800", "--before", "no_reset", "--after", "no_reset", "--connect-attempts", "0",
           "write_flash", "--erase-all", "0x0", str(file)]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); out = ""
    for line in p.stdout: out += line; print("   ", line.rstrip())
    mac = re.search(r"MAC:\s*((?:[0-9a-f]{2}:){5}[0-9a-f]{2})", out, re.I)
    return mac and mac[1].replace(":", "")[-6:].lower() if p.wait() == 0 and re.search(r"hash of data verified", out, re.I) else None

if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    here = pathlib.Path(__file__).parent; files = sorted([*here.glob("park-wled-*.bin"), *here.glob("build/park-wled-*.bin")])
    file = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else files[-1] if files else sys.exit("No firmware file found beside this program.")
    done = {}; log = pathlib.Path("parks.csv")
    if log.exists(): done = {r[0]: r[1] for r in csv.reader(log.open()) if len(r) > 1}
    print("Firmware:", file.name)
    while input(f"\nBoard {len(done) + 1}: press Enter, hold BUTTON, press the clip on (q ends): ").strip().lower() != "q":
        six = load(sys.argv[1], file)
        if not six: print("NOT loaded. Lift the clip and try this board again."); continue
        again = six in done; done.setdefault(six, str(len(done) + 1))
        with log.open("w", newline="") as f: csv.writer(f).writerows(done.items())
        print(f"Good. Write {six} on the NAME line (wled-{six}.local)." + (" This board was loaded before." if again else "") + " Lift the clip.")
