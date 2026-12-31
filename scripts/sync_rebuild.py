#!/usr/bin/env python3
"""Rebuild record count + ticker static text from mirrored feed/log.
Run by sync-feed workflow after curling universe_na.json, latest_brief.json,
verdict_log.jsonl. Fail-closed: exits 1 if log/feed empty or a scored
ticker page is missing, so a bad sync never commits stale-as-fresh."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f: return f.read()
def write(p, s):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8") as f: f.write(s)

rows = [json.loads(l) for l in read("verdict_log.jsonl").splitlines() if l.strip()]
assert rows, "verdict log empty"
count, tickers = len(rows), len({r["ticker"] for r in rows})
latest = max(r["date"] for r in rows)
u = json.loads(read("universe_na.json")); names = u.get("names") or []
assert names, "feed names empty"
scored = [n for n in names if n.get("verdict") and isinstance(n.get("verdict_score"), (int, float))]
today=[n for n in scored if n.get("scored_today")]
caution = sum(1 for n in today if n.get("caution"))

# --- record page: numbers between markers, brief date = latest verdict date
rec = read("record/index.html")
rec2, n1 = re.subn(r"(<!--VC-->)[\d,]+(<!--/VC-->)", r"\g<1>%s\g<2>" % f"{count:,}", rec)
rec2, n2 = re.subn(r"(<!--VT-->)[\d,]+(<!--/VT-->)", r"\g<1>%s\g<2>" % f"{tickers:,}", rec2)
assert n1 == n2 == 1, f"record markers missing {n1} {n2}"
if rec2 != rec: write("record/index.html", rec2)

# --- ticker pages: static/meta text so crawlers + no-JS see current verdict
COLORS = {"Investigate": "#16a34a", "Watch": "#d97706", "Pass": "#dc2626"}
updated = skipped = 0
for n in scored:
    t = str(n["ticker"]).upper(); p = f"ticker/{t}/index.html"
    if not os.path.exists(os.path.join(ROOT, p)):
        print("MISSING ticker page", t); sys.exit(1)
    s = orig = read(p)
    vs, vd, vdate = n["verdict_score"], n["verdict"], n.get("verdict_date") or ""
    desc = f"Vett verdict for ${t}: {vs:g}/100 ({vd}), dated {vdate}. Verdict logged with its date; none graded yet."
    s = re.sub(r'(<meta name="description" content=")[^"]*(")', r"\g<1>" + desc + r"\g<2>", s)
    s = re.sub(r'(<meta property="og:description" content=")[^"]*(")', r"\g<1>" + desc + r"\g<2>", s)
    s = re.sub(r'(<div class="score">)[\d.]+(<small>)', r"\g<1>%g\g<2>" % vs, s)
    s = re.sub(r'(<div class="band" style="color:)[^"]*(">)[^<]*(</div>)',
               r"\g<1>%s\g<2>%s\g<3>" % (COLORS.get(vd, "#e2e8f0"), vd), s)
    s = re.sub(r'(<div class="sub">[^<]*?verdict )\d{4}-\d{2}-\d{2}', r"\g<1>" + vdate, s)
    s = re.sub(r'(Verdict score )[\d.]+( set )\d{4}-\d{2}-\d{2}', r"\g<1>%g\g<2>%s" % (vs, vdate), s)
    s = re.sub(r'(<div class="bar"><i style="width:)[\d.]+%', r"\g<1>%g%%" % vs, s)
    if isinstance(n.get("price"), (int, float)):
        s = re.sub(r'(<div class="price">)\$[\d,.]+', r"\g<1>$%.2f" % n["price"], s)
        if n.get("price_date"):
            s = re.sub(r'(<div class="plabel">latest price · )\d{4}-\d{2}-\d{2}',
                       r"\g<1>" + n["price_date"], s)
    s = re.sub(r'Caution flag on \d+ of \d+ scored names',
               f"Caution flag on {caution} of {len(today)} scored names", s)
    if s != orig: write(p, s); updated += 1
    else: skipped += 1
for n in names:
    if n.get("verdict"): continue
    t=str(n["ticker"]).upper(); p=f"ticker/{t}/index.html"
    if not os.path.exists(os.path.join(ROOT,p)): continue
    s=orig=read(p)
    if isinstance(n.get("price"),(int,float)):
        s=re.sub(r'(<div class="price">)\$[\d,.]+', r"\g<1>$%.2f"%n["price"], s)
    if n.get("price_date"):
        s=re.sub(r'Price dated \d{4}-\d{2}-\d{2}', "Price dated "+n["price_date"], s)
        s=re.sub(r'(<div class="plabel">[^<]*?)\d{4}-\d{2}-\d{2}', r"\g<1>"+n["price_date"], s)
    if s!=orig: write(p,s); updated+=1
print(f"record {count} verdicts/{tickers} tickers latest {latest}; "
      f"scored {len(scored)} caution {caution}; ticker pages updated {updated} unchanged {skipped}")
