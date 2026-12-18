"""Application Guides: guides/<slug>.json -> web/guides/<slug>.html (a step-by-step lookup) + a shop poster PDF
and an A to Z sheet PDF, plus the /guides/ index.

    python3 tools/guides.py               # every guide and the index
    python3 tools/guides.py wheel-weights # one guide

One template for every guide (guide_template.html for the page, guide_print.html for the two PDFs). A new guide
is a new data file plus its art: no new design or code. A guide can carry a partner brand (guides/brands/), shown
inside the page content; the library frame around it stays MOC (Andy, 2026-12-15).

Data rules:
- rows: one per make and group, one code per model year in "years". Codes are keys of "codes"; a combined code
  such as "MC/T" is listed in "combos" (MC on alloy wheels, T on steel wheels).
- A group of "Passenger cars" or "Trucks / SUVs" is a choice the tech makes. "Most vehicles" / "Some vehicles"
  are not (the source names no models), so both answers are shown together.
Drafts carry a draft strip, like the charts. Every guide page stays noindex until Andy approves launch of the whole library.
"""
import json, pathlib, re, shutil, sys
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.sync_api import sync_playwright
import segno

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

WEB = ROOT / "web"
OUT = WEB / "guides"
SRC = ROOT / "guides"
BASE = "https://datasheets.mocproducts.app"
CHOICE_GROUPS = {"Passenger cars", "Trucks / SUVs"}


def key(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def slugify(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-")


def runs(codes, years):
    """Consecutive years with the same code: [{codes: [...], years: "2011-2013"}]."""
    out, i = [], 0
    while i < len(codes):
        j = i
        while j + 1 < len(codes) and codes[j + 1] == codes[i]:
            j += 1
        out.append((codes[i], years[i], years[j]))
        i = j + 1
    return out


def prepare(g):
    g = dict(g)
    years = g["years"]
    split = lambda c: g.get("combos", {}).get(c, [c])
    makes, az = {}, []
    for r in g["rows"]:
        m = makes.setdefault(r["make"], {"make": r["make"], "key": key(r["make"]), "rows": [], "types": []})
        typ = r["group"] if r["group"] in CHOICE_GROUPS else ""
        m["rows"].append({"group": r["group"], "type": typ, "codes": r["codes"]})
        if typ and typ not in m["types"]:
            m["types"].append(typ)
        spans = [{"codes": split(c), "years": f"{a}-{b}" if a != b else str(a)} for c, a, b in runs(r["codes"], years)]
        az.append({"make": r["make"], "group": "" if r["group"] == "All vehicles" else r["group"], "spans": spans})
    g["makes"] = list(makes.values())
    g["az"] = az
    g["description"] = f"{g['brand']['name']} {g['product']}: {g['question']} Pick the make and model year for the clip profile or adhesive weight, {years[0]} to {years[-1]}, {len(g['makes'])} makes."
    g["pdfs"] = [{"key": "poster", "label": "Shop poster PDF", "kind": "Application Guide // Shop poster", "title": g["title"],
                  "docno": g["docno"] + "-P", "file": f"{g['docno']}-P_{slugify(g['title'])}-Poster_REV-{g['rev']}.pdf"},
                 {"key": "az", "label": "A to Z sheet PDF", "kind": "Application Guide // A to Z", "title": f"{g['product']} A to Z",
                  "docno": g["docno"] + "-AZ", "file": f"{g['docno']}-AZ_{slugify(g['product'])}-A-to-Z_REV-{g['rev']}.pdf"}]
    return g


def poster_columns(g):
    """The poster lists every make under the weight it takes. A make that changes by year is listed under each of
    its weights with the years; truck rows coded MC/T also appear under T (steel wheels)."""
    years = g["years"]
    cols = {c: [] for c in ("FN", "MC", "IAW", "Adhesive", "P", "T")}
    split = lambda code: g.get("combos", {}).get(code, [code])
    by_make = {}
    for r in g["rows"]:
        by_make.setdefault(r["make"], []).append(r)
    for name, rows in by_make.items():
        for c in cols:
            # A make that takes this weight in every row and every year is one plain line (Chevrolet: MC on cars, and
            # MC or T on trucks, so MC for every alloy wheel). Otherwise one line per row, with the group and years.
            if all(c in split(code) for r in rows for code in r["codes"]):
                cols[c].append({"make": name, "sub": ""})
                continue
            per = []
            for r in rows:
                rs = [x for x in runs(r["codes"], years) if c in split(x[0])]
                per.append((r, rs))
            hit = [(r, rs) for r, rs in per if rs]
            if len(hit) == len(rows) > 1 and len({tuple((a, b) for _, a, b in rs) for _, rs in hit}) == 1:
                rs = hit[0][1]   # every row takes it in the same years (Mazda most and some: IAW 2014-2025)
                cols[c].append({"make": name, "sub": ", ".join(f"{a}-{b}" if a != b else str(a) for _, a, b in rs)})
                continue
            for r in rows:
                grp = {"Most vehicles": "most vehicles", "Some vehicles": "some vehicles", "Passenger cars": "cars",
                       "Trucks / SUVs": "trucks / SUVs", "All vehicles": "", "": ""}[r["group"]]
                rs = [x for x in runs(r["codes"], years) if c in split(x[0])]
                if not rs:
                    continue
                full = len(rs) == 1 and rs[0][1] == years[0] and rs[0][2] == years[-1]
                yrs = "" if full else ", ".join(f"{a}-{b}" if a != b else str(a) for _, a, b in rs)
                cols[c].append({"make": name, "sub": ", ".join(x for x in ("" if c == "T" else grp, yrs) if x)})
    meta = lambda c: {"code": c, "label": g["codes"][c]["name"], "note": g["codes"][c]["note"], "art": g["codes"][c]["art"] or ("flange-depth.svg" if c == "Adhesive" else ""), "entries": cols[c]}
    alloy = [meta(c) for c in ("FN", "MC", "IAW", "Adhesive")]
    alloy[3]["note"] = "No flange, or under 3/16 in"
    return {"alloy": alloy, "steel": [meta("P"), meta("T")]}


def main(only):
    env = Environment(loader=FileSystemLoader(ROOT), autoescape=select_autoescape())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pdf").mkdir(exist_ok=True)
    shutil.copytree(SRC / "brands", OUT / "brands", dirs_exist_ok=True)
    guides = [prepare(json.loads(f.read_text())) for f in sorted(SRC.glob("*.json"))]
    page_t, print_t = env.get_template("guide_template.html"), env.get_template("guide_print.html")
    css = re.search(r"<style>(.*?)</style>", GUIDE_CSS, re.S).group(1)
    (OUT / "guide.css").write_text(css)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        for g in guides:
            if only and g["slug"] not in only:
                continue
            shutil.copytree(SRC / "img" / g["slug"], OUT / "img" / g["slug"], dirs_exist_ok=True)
            data = json.dumps({"slug": g["slug"], "years": g["years"], "codes": g["codes"], "combos": g.get("combos", {}),
                               "makes": g["makes"]}).replace("</", "<\\/")
            (OUT / f"{g['slug']}.html").write_text(page_t.render(g=g, data=data, base=BASE, indexable=False, nav=build.nav_html("guides", "../")))
            url = f"{BASE}/guides/{g['slug']}"
            qr = OUT / "img" / g["slug"] / "qr.svg"
            segno.make(url, error="m").save(str(qr), scale=10, border=0, dark="#000000")
            tmp = OUT / f"_{g['slug']}_print.html"
            half = (len(g["az"]) + 1) // 2
            for doc in g["pdfs"]:
                tmp.write_text(print_t.render(g=g, doc=dict(doc, kind_key=doc["key"]), fonts="../fonts", assets=".", qr=f"img/{g['slug']}/qr.svg",
                                              short_url=url.replace("https://", ""), poster=poster_columns(g), az_halves=[g["az"][:half], g["az"][half:]]))
                page.goto(tmp.as_uri())
                page.wait_for_load_state("networkidle")
                page.evaluate("document.fonts.ready")
                over = page.evaluate("""() => [...document.querySelectorAll(".page")].map(p => p.scrollHeight - p.clientHeight)""")
                for old in (OUT / "pdf").glob(doc["docno"] + "_*.pdf"):
                    old.unlink()
                page.pdf(path=str(OUT / "pdf" / doc["file"]), prefer_css_page_size=True, print_background=True)
                print(f"{g['slug']}: {doc['file']}" + (f"  FIX: runs {max(over)}px past the page" if max(over) > 0 else ""))
            tmp.unlink()
        browser.close()
    write_index(env, guides)


GUIDE_CSS = """<style>
/* Application Guides (MOC-APG): the lookup page's own content styles. The shell is ../site.css. Generated by tools/guides.py. */
.brandrow { display: flex; align-items: center; gap: 16px; }
.blogo { height: 64px; width: auto; display: block; }
.brandrow .micro { line-height: 1.6; }
.chip { display: inline-flex; align-items: center; justify-content: center; min-width: 44px; padding: 6px 8px 4px; font-weight: 900; font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; line-height: 1; border: 2px solid transparent; }
.chip.big { min-width: 96px; font-size: 26px; padding: 14px 14px 11px; }
.chip.mid { min-width: 72px; font-size: 18px; padding: 10px 12px 8px; }
.nw { white-space: nowrap; }
.c-mc { background: #F1B925; color: #000000; }
.c-fn { background: #EC5E37; color: #000000; }
.c-iaw { background: #3566B0; color: #ffffff; }
.c-p { background: #0E0F0F; color: #ffffff; }
.c-t { background: #6D6E71; color: #ffffff; }
.c-adhesive { background: #ffffff; color: #000000; border-color: #000000; }
.step { padding-top: 28px; padding-bottom: 32px; border-bottom: 2px solid #000000; }
.ask { font-weight: 900; font-size: clamp(24px, 3vw, 34px); line-height: 1.05; letter-spacing: -0.01em; text-transform: uppercase; }
.step .search { margin-top: 18px; }
.choices { display: grid; grid-template-columns: repeat(auto-fill, minmax(164px, 1fr)); gap: 8px; margin-top: 20px; }
.choices.years { grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); }
.choice { min-height: 52px; white-space: nowrap; padding: 12px 12px 10px; border: 2px solid #000000; background: #ffffff; color: #000000; font: 700 16px/1.15 "Montserrat", "Helvetica Neue", Arial, sans-serif; text-align: left; cursor: pointer; }
.choice:hover, .choice:focus-visible { background: #000000; color: #ffffff; }
.choice.wide { font-size: 18px; min-height: 64px; }
.years .choice { text-align: center; font-weight: 900; }
.crumb { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; font-size: 15px; flex-wrap: wrap; }
.crumb b { font-weight: 900; text-transform: uppercase; letter-spacing: 0.02em; }
.back { border: 2px solid #000000; background: #ffffff; padding: 8px 12px 6px; font: 900 11px/1 "Montserrat", Arial, sans-serif; letter-spacing: 0.1em; text-transform: uppercase; cursor: pointer; min-height: 36px; }
.back::before { content: "\\2190  "; }
.back:hover { background: #000000; color: #ffffff; }
.hint { margin-top: 14px; }
.ans + .ans { margin-top: 24px; padding-top: 20px; border-top: 1px solid #000000; }
.ans > .micro { margin-bottom: 10px; }
.ans-codes { display: grid; gap: 12px; }
.ans-code { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center; gap: 20px; border: 2px solid #000000; padding: 16px; }
.ans-code img { height: 88px; width: auto; display: block; }
.ans-kind { font-weight: 900; font-size: 18px; text-transform: uppercase; letter-spacing: 0.02em; }
.ans-code p + p { margin-top: 4px; }
.ans-code a { color: #000000; }
.ans-note { margin-top: 14px; font-size: 15px; max-width: 70ch; }
.checks { margin: 20px 0 0; padding: 14px 16px; list-style: none; background: #000000; color: #ffffff; font-size: 15px; }
.checks li + li { margin-top: 6px; }
.checks li::before { content: "+ "; font-weight: 900; }
@media (max-width: 600px) { .ans-code { grid-template-columns: auto minmax(0, 1fr); } .ans-code img { grid-column: 1 / -1; height: 72px; } .choices { grid-template-columns: repeat(2, 1fr); } .choices.years { grid-template-columns: repeat(3, 1fr); } }
.az { margin: 0; }
.azrow { display: grid; grid-template-columns: minmax(180px, 300px) minmax(0, 1fr); gap: 6px 32px; padding-top: 12px; padding-bottom: 12px; border-bottom: 1px solid #000000; align-items: center; }
.azrow:last-child { border-bottom: 0; }
.azrow dt { font-weight: 900; font-size: 15px; text-transform: uppercase; letter-spacing: 0.02em; }
.azrow dt span { font-weight: 400; font-size: 13px; text-transform: none; letter-spacing: 0; }
.azrow dd { margin: 0; display: flex; flex-wrap: wrap; gap: 8px 20px; }
.span { display: inline-flex; align-items: center; gap: 10px; }
.cs { display: inline-flex; gap: 4px; }
.azrow dd .span:has(.yrs) { min-width: 184px; }
.azrow dd .span:has(.yrs) .cs { min-width: 92px; }
.yrs { font-size: 14px; }
@media (max-width: 600px) { .azrow { grid-template-columns: 1fr; } }
.finish { margin-top: 16px; font-size: 14px; line-height: 1.5; }
.profiles { grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
@media (max-width: 600px) { .profiles { grid-template-columns: 1fr 1fr; } .prof img { height: 72px; } }
.prof { display: flex; flex-direction: column; align-items: flex-start; gap: 10px; padding: 24px var(--pad) 28px; }
.prof img { height: 96px; width: auto; }
.prof span:last-child { font-size: 14px; }
.installs { display: grid; grid-template-columns: 1fr 1fr; }
.installs .ins + .ins { border-left: 2px solid #000000; }
@media (max-width: 900px) { .installs { grid-template-columns: 1fr; } .installs .ins + .ins { border-left: 0; border-top: 2px solid #000000; } }
.ins { padding-top: 24px; padding-bottom: 28px; }
.ins ol { list-style: none; margin: 14px 0 0; padding: 0; counter-reset: s; display: grid; gap: 12px; }
.ins li { counter-increment: s; display: grid; grid-template-columns: 160px minmax(0, 1fr); gap: 16px; align-items: start; font-size: 15px; }
.ins li img { width: 160px; height: auto; display: block; box-shadow: 0 0 0 1px #000000; }
.ins li span::before { content: counter(s, decimal-leading-zero) " // "; font-weight: 900; }
.facts { display: grid; grid-template-columns: 1fr 1fr; border-bottom: 2px solid #000000; }
.facts > div { padding-top: 24px; padding-bottom: 28px; }
.facts > div + div { border-left: 2px solid #000000; padding-left: var(--pad); }
.facts > div:first-child { padding-right: var(--pad); }
@media (max-width: 800px) { .facts { grid-template-columns: 1fr; } .facts > div + div { border-left: 0; border-top: 2px solid #000000; padding-left: 0; } }
.facts h2 { font-weight: 900; font-size: 14px; letter-spacing: 0.1em; text-transform: uppercase; margin-bottom: 10px; }
.facts p + p { margin-top: 10px; }
.review { border-bottom: 2px solid #000000; padding-top: 24px; padding-bottom: 28px; background: repeating-linear-gradient(135deg, #ffffff 0 10px, #f2f2f2 10px 11px); }
.review h2 { font-weight: 900; font-size: 14px; letter-spacing: 0.1em; text-transform: uppercase; margin-bottom: 4px; }
.review .micro-reg { margin-bottom: 14px; }
.review ol { margin: 0; padding-left: 32px; max-width: 900px; }
.review li { padding: 6px 0; border-top: 1px solid #000000; }
.review li:first-child { border-top: 0; }
.gcards { grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); }
.gcard { display: flex; flex-direction: column; gap: 12px; padding: 24px var(--pad) 28px; color: #000000; text-decoration: none; }
.gcard:hover { background: #000000; color: #ffffff; }
.gcard img { height: 48px; width: auto; align-self: flex-start; background: #ffffff; padding: 4px; }
.gcard { border-bottom: 2px solid #000000; }
.gcard .go { margin-top: 8px; }
.gcard .cname { font-weight: 900; font-size: 24px; line-height: 1.05; letter-spacing: -0.01em; text-transform: uppercase; }
</style>"""

INDEX = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Application Guides // MOC Products</title><meta name="description" content="Application guides: pick the make and year, get the right product.">
<meta name="robots" content="noindex, nofollow"><link rel="canonical" href="{{ base }}/guides/">
<meta property="og:title" content="Application Guides // MOC Products"><meta property="og:image" content="{{ base }}/og-logo.png"><meta name="twitter:card" content="summary">
<link rel="icon" href="../icon.svg" type="image/svg+xml"><link rel="preload" href="../fonts/Montserrat-Black.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="../fonts/Montserrat-Bold.woff2" as="font" type="font/woff2" crossorigin><link rel="preload" href="../fonts/Montserrat-Regular.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="../site.css"><link rel="stylesheet" href="guide.css"></head><body>
<a href="#main" class="skip-link">Skip to the guides</a>
<div class="page"><div class="sheet">
{{ nav }}
{% if drafts %}<p class="draft micro">Drafts // Pending data review // Not for distribution</p>{% endif %}
<main id="main"><header class="hero in"><p class="micro kicker">Doc no. MOC-APG // Application guides</p><h1 class="title">Application Guides</h1>
<p class="lead">Pick the make and the year, and the guide shows the right product. Built for the shop floor: every guide has a phone lookup, a shop poster and an A to Z sheet.</p></header>
<div class="cards gcards">{% for g in guides %}<a class="gcard" href="{{ g.slug }}"><img src="brands/{{ g.brand.logo }}" alt="{{ g.brand.name }}"><span class="micro">{{ g.docno }}{% if g.status == 'draft' %} // Draft{% endif %}</span><span class="cname">{{ g.brand.name }} {{ g.product }}</span><span>{{ g.question }}</span><span class="micro go">Lookup // Poster // A to Z &rarr;</span></a>{% endfor %}</div></main>
<footer class="foot in"><p class="micro micro-reg">MOC Products // 12306 Montague Street // Pacoima, CA 91331-2279 // 800.266.9226</p><p class="micro">MOC-APG // Rev 1.0</p></footer>
</div></div></body></html>"""


def write_index(env, guides):
    html = env.from_string(INDEX).render(guides=guides, base=BASE, drafts=any(g["status"] == "draft" for g in guides), nav=build.nav_html("guides", "../"))
    (OUT / "index.html").write_text(html)


if __name__ == "__main__":
    main(set(sys.argv[1:]))
