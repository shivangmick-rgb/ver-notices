import json, re, html, datetime as dt
from pathlib import Path
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor
import requests, urllib3
from bs4 import BeautifulSoup
urllib3.disable_warnings()

SITES = """
upvetuniv.edu.in upcatetexam.org nduat.org ivri.nic.in ndri.res.in svvu.edu.in basu.org.in avfu.ac.in
dsvckvdurg.ac.in kamdhenuuni.edu.in luvas.edu.in iiverindia.com rpsvetcollege.org mrveterinarycollege.edu.in
sanskaramuniversity.ac.in hillagric.ac.in skuastjammu.ac.in skuastkashmir.ac.in bauranchi.org kvafsu.edu.in
kvasu.ac.in ndvsu.org mafsu.ac.in cau.ac.in ouat.ac.in soa.ac.in cutm.ac.in river.edu.in gadvasu.in
rajuvas.ac.in ruvasjaipur.rajasthan.gov.in mjfveterinarycollege.org arawaliveterinarycollege.com mbvet.org.in
mgvcbharatpur.com scvshindauncity.in rrvetcollege.org fov.tantiauniversity.com tanuvas.ac.in pvnrtvu.ac.in
cvsctripura.ac.in svpuat.edu.in buat.edu.in gbpuat.ac.in wbuafs.ac.in rlbcau.ac.in bhumikavetcollege.com
bdmvetcollege.com abhilashiuniversity.ac.in vivekuniversity.ac.in kmu.edu.in mvu.edu.in rcvsmukundgarh.com
cari.res.in cirb.res.in cirg.res.in cswri.res.in nivedi.res.in circ.icar.gov.in icarnrce.co.in icar.org.in
nrcm.org.in nrcpig.res.in nrcy.org nbagr.res.in pdonpoultry.org wii.gov.in wiirp.com nihsad.nic.in
aiihph.gov.in dahd.gov.in upldb.up.gov.in
""".split()
SITES = ["https://" + s + "/" for s in SITES] + [
 "https://www.bhu.ac.in/site/UnitHomeTemplate/1_36_6227_Faculty-of-Veterinary-andamp;-Animal-Science-Home",
 "https://sgisikar.org/veterinary-college-sikar/", "http://nianp.res.in/", "https://www.nmri.res.in/scientific"]

CATS = [("Jobs", r"recruit|vacanc|walk.?in|interview|appointment|project (assistant|associate)|\bJRF\b|\bSRF\b|young professional"),
 ("Admissions and exams", r"admission|counsel|entrance|exam|result|merit list|time.?table"),
 ("Events and training", r"conference|seminar|symposi|workshop|webinar|training|summer school|winter school|congress|convention"),
 ("Scholarships and competitions", r"scholarship|fellowship|internship|competition|quiz|essay|award|abstract"),
 ("Other notices", r"notice|notification|circular|advertisement|announcement|\.pdf")]

def get(url):
    head = {"User-Agent": "Mozilla/5.0 (personal notice tracker)"}
    warn = ""
    for base in [url, url.replace("://", "://www.") if "://www." not in url else url]:
        try:
            try:
                r = requests.get(base, headers=head, timeout=25)
            except requests.exceptions.SSLError:
                r = requests.get(base, headers=head, timeout=25, verify=False)
                warn = "certificate problem"
            r.raise_for_status()
            return url, r, warn, ""
        except Exception as e:
            err = type(e).__name__
    return url, None, warn, err

def links(page, base):
    for a in BeautifulSoup(page, "html.parser").find_all("a", href=True):
        link = urljoin(base, a["href"].strip())
        text = " ".join(a.get_text(" ").split()) or a.get("title", "")
        if not link.startswith("http") or len(text) < 8:
            continue
        for cat, rx in CATS:
            if re.search(rx, text + " " + link, re.I):
                yield link, text[:250], cat
                break

def main():
    docs = Path("docs"); docs.mkdir(exist_ok=True)
    store = docs / "seen.json"
    seen = json.loads(store.read_text()) if store.exists() else {}
    first_run = not seen
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    today = now.date().isoformat()
    new, status = set(), []
    with ThreadPoolExecutor(12) as pool:
        for url, r, warn, err in pool.map(get, SITES):
            site = url.split("/")[2].replace("www.", "")
            found = list(links(r.content, r.url)) if r is not None else []
            if r is None: status.append((url, "Could not open: " + err))
            elif not found: status.append((url, "Opened, but no notices could be read. Check by hand."))
            elif warn: status.append((url, "Read, but has a " + warn))
            for link, text, cat in found:
                key = link + " | " + text
                if key not in seen:
                    seen[key] = [site, text, link, cat, today]
                    new.add(key)
    store.write_text(json.dumps(seen))
    cutoff = (now.date() - dt.timedelta(days=30)).isoformat()
    rows = sorted(((k, v) for k, v in seen.items() if v[4] >= cutoff),
                  key=lambda x: (x[0] in new, x[1][4]), reverse=True)
    e = html.escape
    items = "".join(
        f'<li data-c="{e(c)}" data-n="{int(k in new and not first_run)}"><a href="{e(l)}" target="_blank" rel="noopener">{e(t)}</a>'
        f'<small>{e(s)}, {e(c)}, first seen {d}{" <b>New</b>" if k in new and not first_run else ""}</small></li>'
        for k, (s, t, l, c, d) in rows)
    bad = "".join(f'<li><a href="{e(u)}">{e(u)}</a><small>{e(m)}</small></li>' for u, m in status)
    opts = "".join(f"<option>{c}</option>" for c, _ in CATS)
    summary = "First check saved. New items will be marked from the next check." if first_run else f"{len(new)} new items in this check."
    page = TEMPLATE.replace("{when}", now.strftime("%d %b %Y, %I:%M %p IST")).replace("{summary}", summary)
    page = page.replace("{opts}", opts).replace("{bad}", bad).replace("{n}", str(len(status))).replace("{items}", items)
    (docs / "index.html").write_text(page, encoding="utf-8")

TEMPLATE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Vet notice board</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#f4f8f6,#10201b);--ink:light-dark(#13261f,#e5f0eb);--line:light-dark(#b9d0c6,#31493f);--go:light-dark(#0b6b50,#6fd6b2)}
body{background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif;max-width:52rem;margin:auto;padding:1rem}
h1{font:700 2rem Georgia,serif;border-bottom:4px double var(--go)}a{color:var(--go);overflow-wrap:anywhere}
input,select,.btn{font:inherit;padding:.5rem;border:1px solid var(--line);border-radius:4px}
ul{list-style:none;padding:0}li{padding:.7rem 0;border-bottom:1px solid var(--line)}small{display:block}
</style>
<h1>Vet notice board</h1>
<p>Last checked {when}. {summary}</p>
<p><a class="btn" id="run">Check for new notices</a></p>
<input id="q" placeholder="Search notices"> <select id="c"><option value="">All categories</option>{opts}</select>
<label><input type="checkbox" id="n"> New only</label>
<details><summary>Sites to check by hand ({n})</summary><ul>{bad}</ul></details>
<ul id="list">{items}</ul>
<script>
const user=location.hostname.split('.')[0],repo=location.pathname.split('/')[1];
run.href=`https://github.com/${user}/${repo}/actions/workflows/update.yml`;
function f(){for(const li of list.children)li.hidden=!(li.textContent.toLowerCase().includes(q.value.toLowerCase())&&(!c.value||li.dataset.c==c.value)&&(!n.checked||li.dataset.n=='1'))}
q.oninput=c.onchange=n.onchange=f;
</script>"""

if __name__ == "__main__":
    main()
