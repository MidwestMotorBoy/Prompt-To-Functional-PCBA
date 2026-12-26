"""build_db.py <data dir>: turn the fetched snapshot (fetch_data.sh) into <data dir>/parts.db, one SQLite file.

Tables
  parts(lcsc, mpn, maker, pkg, type, cat, subcat, desc, attrs, stock, price)   every part with stock >= 10 today
      type: b basic, p preferred, e extended (JLC library type); attrs: JSON list of [name, value]
  soldout(lcsc, date, stock, price, type, cat, mpn, maker, pkg, desc)          parts that fell under 10 and are still out
  events(lcsc, date, event, stock, before)                                    daily history: new / gone / reappear / change
  basic(lcsc, first_seen, last_seen, lib, moq, attrition, fee)                JLC basic/preferred list membership over time
  meta(key, value)                                                            snapshot dates and sources
Takes about a minute and 1 GB of RAM at most; the gate and alternates only read the result."""
import sys, os, json, gzip, glob, sqlite3, csv, time

D = sys.argv[1]
P = os.path.join(D, "pcbparts", "data"); C = os.path.join(D, "cdfer", "scraped")
out = os.path.join(D, "parts.db"); tmp = out + ".tmp"
if os.path.exists(tmp): os.remove(tmp)
db = sqlite3.connect(tmp); t0 = time.time()
db.executescript("""
create table parts(lcsc text primary key, mpn text, maker text, pkg text, type text, cat integer, subcat text,
                   desc text, attrs text, stock integer, price real);
create table soldout(lcsc text primary key, date text, stock integer, price real, type text, cat integer,
                     mpn text, maker text, pkg text, desc text);
create table events(lcsc text, date text, event text, stock integer, before integer);
create table basic(lcsc text primary key, first_seen text, last_seen text, lib text, moq integer, attrition integer, fee real);
create table meta(key text primary key, value text);
""")
subs = json.load(open(os.path.join(P, "subcategories.json")))
stock = {}; price = {}
for fn, dst, conv in (("stock.tsv", stock, int), ("prices.tsv", price, float)):
    for line in open(os.path.join(P, "catalog", fn)):
        a = line.rstrip("\n").split("\t")
        if len(a) >= 2 and a[1]:
            try: dst[a[0]] = conv(a[1])
            except ValueError: pass
rows = []
for fn in glob.glob(os.path.join(P, "catalog", "parts", "*", "*.jsonl")):
    for line in open(fn, encoding="utf-8"):
        try: r = json.loads(line)
        except ValueError: continue
        l = r.get("l"); c = r.get("c")
        rows.append((l, r.get("m"), r.get("f"), r.get("p"), r.get("t"), c, subs.get(str(c), {}).get("name", ""),
                     r.get("d"), json.dumps(r.get("a") or [], ensure_ascii=False), stock.get(l), price.get(l)))
        if len(rows) >= 50000: db.executemany("insert or replace into parts values (?,?,?,?,?,?,?,?,?,?,?)", rows); rows = []
db.executemany("insert or replace into parts values (?,?,?,?,?,?,?,?,?,?,?)", rows)
for fn in sorted(glob.glob(os.path.join(P, "catalog", "sold_out", "*.jsonl"))):
    for line in open(fn, encoding="utf-8"):
        try: a = json.loads(line)
        except ValueError: continue
        db.execute("insert or replace into soldout values (?,?,?,?,?,?,?,?,?,?)", (a + [None] * 10)[:10])
ev = []
for fn in sorted(glob.glob(os.path.join(P, "history", "**", "*.jsonl.gz"), recursive=True)):
    with gzip.open(fn, "rt", encoding="utf-8") as f:
        for line in f:
            try: r = json.loads(line)
            except ValueError: continue
            ev.append((r.get("l"), r.get("d"), r.get("e") or "change", r.get("s"), r.get("before")))
            if len(ev) >= 100000: db.executemany("insert into events values (?,?,?,?,?)", ev); ev = []
db.executemany("insert into events values (?,?,?,?,?)", ev)
seen = {}
if os.path.exists(os.path.join(C, "ComponentList.csv")):
    for r in csv.DictReader(open(os.path.join(C, "ComponentList.csv"))):
        seen["C" + r["lcsc"]] = [r["First Seen"].replace("/", "-"), r["Last Seen"].replace("/", "-"), None, None, None, None]
if os.path.exists(os.path.join(C, "assembly-details.csv")):
    for r in csv.DictReader(open(os.path.join(C, "assembly-details.csv"))):
        s = seen.setdefault("C" + r["lcsc"], [None, None, None, None, None, None])
        f = lambda k, t: t(r[k]) if r.get(k) not in (None, "") else None
        s[2:] = [r.get("Component Library Type"), f("Min Order Qty", int), f("Attrition Qty", int), f("Special Component Fee", float)]
db.executemany("insert into basic values (?,?,?,?,?,?,?)", [(k,) + tuple(v) for k, v in seen.items()])
db.execute("create index ev_l on events(lcsc)"); db.execute("create index parts_cat on parts(subcat, pkg)")
man = json.load(open(os.path.join(P, "manifest.json")))
def rev(d):
    try: return os.popen("git -C '%s' rev-parse --short HEAD" % d).read().strip()
    except Exception: return ""
last_seen = max((v[1] for v in seen.values() if v[1]), default="")
for k, v in (("scraped_at", man.get("scraped_at", "")), ("prices_updated_at", man.get("prices_updated_at", "")),
             ("pcbparts_rev", rev(os.path.join(D, "pcbparts"))), ("cdfer_rev", rev(os.path.join(D, "cdfer"))),
             ("basic_list_date", last_seen), ("built_at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))):
    db.execute("insert into meta values (?,?)", (k, v))
db.commit(); db.close(); os.replace(tmp, out)
n = sqlite3.connect(out).execute("select count(*) from parts").fetchone()[0]
print("parts.db: %d parts, built in %.0f s -> %s" % (n, time.time() - t0, out))
