"""Build jacobbronstein.com from the Google Sheet.

Reads the tabs of the sheet "Jacob Bronstein Work Site Content" and writes the
finished site into dist/. Cloudflare runs this on every deploy.

  python3 build.py           read the live Google Sheet (needs internet)
  python3 build.py --local   read the snapshot CSVs in data/ instead
  python3 build.py --snapshot  read the live sheet and also refresh data/

Uses only the Python standard library.
"""
import csv, hashlib, html, io, json, os, re, shutil, sys, urllib.request
from datetime import date

SHEET_ID = "1lRmJ3CFdcnEEpaWVJ_BzGRMbu2WF4qY0U7LGSUfS9KY"
TABS = {  # file name in data/ : Google Sheets tab id (gid)
    "projects": 601751003,
    "services": 2137081105,
    "news": 60896417,
    "logos": 1704356692,
    "site-text": 968017204,
}
SITE = "https://www.jacobbronstein.com"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "dist")
E = html.escape
WARN = []


# ---------------------------------------------------------------- data

def fetch(name, gid):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    req = urllib.request.Request(url, headers={"User-Agent": "jacobbronstein-site-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    if text.lstrip().startswith("<"):
        sys.exit(f"Could not read the '{name}' tab. Check that the sheet is shared as 'Anyone with the link can view'.")
    return text


def load():
    local = "--local" in sys.argv
    data = {}
    for name, gid in TABS.items():
        path = os.path.join(ROOT, "data", f"{name}.csv")
        if local:
            text = open(path, encoding="utf-8").read()
        else:
            text = fetch(name, gid)
            if "--snapshot" in sys.argv:
                open(path, "w", encoding="utf-8").write(text)
        rows = list(csv.DictReader(io.StringIO(text)))
        data[name] = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in rows]
    return data


def shown(rows):
    out = [r for r in rows if r.get("Show", "Yes").lower() not in ("no", "n", "false")]
    return sorted(out, key=lambda r: num(r.get("Order")))


def num(v, default=9999.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def slug(t):
    t = t.lower().replace("&", "and").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def yes(v):
    return (v or "").lower() in ("yes", "y", "true", "x")


# ---------------------------------------------------------------- page parts

SECTIONS = ["Marketing & Development", "Podcasts", "Audiobooks", "Books"]
SECTION_ID = {"Marketing & Development": "marketing"}
SECTION_PILL = {"Marketing & Development": "Marketing"}
PAGES = [("/", "Services"), ("/selected-projects", "Selected Projects"), ("/contact", "Contact")]


def head(title, desc, path, css, extra=""):
    url = SITE + path
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<script>if(/Mac|iPhone|iPad|iPod/.test(navigator.platform||navigator.userAgent))document.documentElement.style.setProperty("--font","system-ui,-apple-system,BlinkMacSystemFont,\\"SF Pro Text\\",sans-serif");</script>
<link rel="icon" href="/favicon.ico?v=3" sizes="any">
<link rel="icon" href="/favicon.png?v=3" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=3">
<link rel="stylesheet" href="/{css}">
{extra}</head>
<body>
<div class="wrap">
"""


def header(cur):
    links = "\n".join(
        f'<a class="h" href="{h}"{" aria-current=\"page\"" if i == cur else ""}>{n}</a>'
        for i, (h, n) in enumerate(PAGES))
    # The square photo beside the name opens the full photo, like the Library and Music sites
    return (f'<header>\n<div class="brand"><button class="me" type="button" aria-label="Open photo of Jacob Bronstein"><img src="/img/site-image.webp?v=3" alt="" width="30" height="30"></button>'
            f'<a class="h name" href="/">Jacob Bronstein</a></div>\n<nav aria-label="Main">\n{links}\n</nav>\n</header>\n'
            '<div class="mepop" id="mepop" hidden><button class="x" type="button" aria-label="Close">&#x2715;</button><img src="/img/site-photo.webp?v=3" alt="Jacob Bronstein"></div>\n'
            '<script>(function(){var p=document.getElementById("mepop"),t;'
            'function open(){clearTimeout(t);p.hidden=false;p.classList.remove("on");void p.offsetWidth;p.classList.add("on");}'
            'function close(){if(p.hidden)return;p.classList.remove("on");clearTimeout(t);t=setTimeout(function(){p.hidden=true;},400);}'
            'document.querySelector("header .me").onclick=open;p.onclick=function(e){if(e.target.tagName!=="IMG")close();};document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});})();</script>\n')


def footer(text):
    name = text.get("Footer Name", "Jacob Bronstein")
    li = text.get("LinkedIn URL", "")
    nav = "\n".join(f'<a class="h" href="{h}">{n}</a>' for h, n in PAGES)
    li_link = f'\n<a class="h" href="{E(li)}">LinkedIn ↗</a>' if li else ""
    year = text.get("Copyright Year") or str(date.today().year)
    return (f'<footer>\n<strong class="copy">© {E(year)} {E(name)}</strong>\n'
            f'<div class="fr">\n<nav aria-label="Footer">\n{nav}\n</nav>{li_link}\n</div>\n</footer>\n</div>\n')


END = "</body>\n</html>\n"


def outbound(s):
    """Open every link to another site in a new tab."""
    return re.sub(r'<a ([^>]*?)href="(https?://[^"]+)"',
                  r'<a \1href="\2" target="_blank" rel="noopener noreferrer"', s)


def jsonld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + "</script>\n"


def check_image(name):
    if name and not os.path.exists(os.path.join(ROOT, "img", name)):
        WARN.append(f"Image not found in img/: {name}")


# ---------------------------------------------------------------- pages

def home_page(d, css, text, projects):
    logos = shown(d["logos"])
    services = shown(d["services"])
    news = shown(d["news"])
    by_title = {p["Title"].lower(): p for p in projects}

    logo_html = []
    for l in logos:
        check_image(l["Logo Image"])
        w = num(l.get("Width %"), 60)
        logo_html.append(f'<div class="slot"><img src="/img/{E(l["Logo Image"])}" alt="{E(l["Client"])} logo" style="width:{w:g}%"></div>')

    svc_html = []
    for s in services:
        outside = {}
        for line in re.split(r"[\n;]", s.get("Outside Links", "")):
            if "=" in line:
                k, v = line.split("=", 1)
                outside[k.strip().lower()] = v.strip()
        items = []
        for name in [x.strip() for x in s.get("Related Projects", "").split("|") if x.strip()]:
            if name.lower() in outside:
                items.append(f'<a class="h" href="{E(outside[name.lower()])}">{E(name)} ↗</a>')
                continue
            p = by_title.get(name.lower()) or next((p for t, p in by_title.items() if t.startswith(name.lower())), None)
            if p:
                items.append(f'<a class="h" href="/selected-projects#{E(p["_anchor"])}">{E(name)}</a>')
            else:
                WARN.append(f"Related project not found on the Projects tab: {name}")
                items.append(E(name))
        rel = ""
        if items:
            rel = ('<p class="sw"><span class="swl">Related Projects:</span> '
                   + '<span class="dot" aria-hidden="true"> · </span>'.join(items) + "</p>")
        svc_html.append(f'<div><h3>{E(s["Service"])}</h3><div><p>{E(s["Description"])}</p>{rel}</div></div>')

    news_html = "\n".join(
        f'<a class="row" href="{E(n["Link"])}"><span class="src">{E(n["Source"])}</span>'
        f'<span class="hd">{E(n["Headline"])}</span><span class="ar" aria-hidden="true">↗</span></a>'
        for n in news)

    person = {
        "@context": "https://schema.org", "@type": "Person",
        "name": text.get("Footer Name", "Jacob Bronstein"), "url": SITE + "/",
        "description": text.get("Selected Projects Intro", ""),
        "sameAs": [text["LinkedIn URL"]] if text.get("LinkedIn URL") else [],
        "knowsAbout": [s["Service"] for s in services] + ["Podcasts", "Audiobooks", "Books", "Music"],
        "workExample": [{"@type": "CreativeWork", "name": p["Title"]} for p in projects[:20]],
        "affiliation": [{"@type": "Organization", "name": l["Client"]} for l in logos],
    }
    desc = text.get("Home Headline", "")
    page = head("Jacob Bronstein", desc, "/", css, jsonld(person)) + header(0) + f"""<main>
<section class="hero"><h1>{E(text.get("Home Headline", ""))}</h1>{('<p class="intro">' + E(text.get("Selected Projects Intro", "")) + "</p>") if text.get("Selected Projects Intro") else ""}</section>
<div class="logos" aria-label="Clients">
{chr(10).join(logo_html)}
</div>
<section class="band" id="services">
<h2 class="label">Services</h2>
<div class="services">
{chr(10).join(svc_html)}
</div>
</section>
"""
    if news:
        page += f"""<section class="band" id="news">
<h2 class="label">News</h2>
<div class="news">
{news_html}
</div>
</section>
"""
    return page + "</main>\n" + footer(text) + END


def split_lines(v):
    return [x.strip() for x in (v or "").split(" · ") if x.strip()]


def card(p, section):
    t, u, fl = p["Title"], p["Link"], p.get("Frame Label", "")
    img = p.get("Cover Image", "")
    check_image(img)
    kind = {"Marketing & Development": f"{t}, marketing project", "Podcasts": f"Cover art for {t}, podcast",
            "Audiobooks": f"Cover art for {t}, audiobook", "Books": f"Cover of {t}, book"}.get(section, t)
    classes = "slot cover"
    if yes(p.get("Thin Rule")) and section != "Books":
        classes += " ruled"
    label = ""
    if fl:
        classes += " framed"
        label = f'<span class="flabel">{E(fl)}</span>'
    credit = split_lines(p.get("Credit"))
    acc = split_lines(p.get("Accolade"))
    if "award" in fl.lower():
        acc = []  # the frame tab already says it
    lines = (f'<div>{E(" · ".join(credit))}</div>' if credit else "") + (f'<div>{E(" · ".join(acc))}</div>' if acc else "")
    inner = (f'<div class="{classes}">{label}<img src="/img/{E(img)}" alt="{E(kind)}" loading="lazy"></div>\n'
             f'<div class="cap"><b class="t">{E(t)}{" ↗" if u else ""}</b>{lines}</div>')
    if u:
        return f'<a class="card" id="{E(p["_anchor"])}" href="{E(u)}">\n{inner}\n</a>'
    return f'<div class="card" id="{E(p["_anchor"])}">\n{inner}\n</div>'


STICKY_JS = """<script>
(function(){var bar=document.querySelector('.subbar');if(!bar)return;
var links=[].slice.call(bar.querySelectorAll('a'));
function upd(){var cur=null,lim=bar.offsetHeight+24;links.forEach(function(a){var e=document.querySelector(a.getAttribute('href'));if(e&&e.getBoundingClientRect().top<=lim)cur=a;});
if(window.innerHeight+window.scrollY>=document.documentElement.scrollHeight-2)cur=links[links.length-1];
links.forEach(function(a){a.classList.toggle('on',a===cur);if(a===cur)a.setAttribute('aria-current','true');else a.removeAttribute('aria-current');});}
addEventListener('scroll',upd,{passive:true});addEventListener('resize',upd);upd();})();
</script>
"""


def projects_page(css, text, projects):
    groups = [(s, [p for p in projects if p["Section"] == s]) for s in SECTIONS]
    extra = sorted({p["Section"] for p in projects} - set(SECTIONS))
    groups += [(s, [p for p in projects if p["Section"] == s]) for s in extra]
    groups = [(s, ps) for s, ps in groups if ps]
    pills = "".join(f'<li><a href="#{SECTION_ID.get(s, slug(s))}">{E(SECTION_PILL.get(s, s))}</a></li>' for s, _ in groups)
    secs = []
    for s, ps in groups:
        wide = " wide" if s == "Marketing & Development" else ""
        cards = "\n".join(card(p, s) for p in ps)
        secs.append(f'<section class="proj{wide}" id="{SECTION_ID.get(s, slug(s))}">\n<h2>{E(s)}</h2>\n<div class="grid">\n{cards}\n</div>\n</section>')
    items = {"@context": "https://schema.org", "@type": "ItemList", "name": "Selected Projects by Jacob Bronstein",
             "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                  "item": {"@type": "CreativeWork", "name": p["Title"],
                                           **({"url": p["Link"]} if p["Link"] else {})}}
                                 for i, p in enumerate(projects)]}
    intro = text.get("Selected Projects Intro", "")
    return (head("Selected Projects | Jacob Bronstein", intro, "/selected-projects", css, jsonld(items)) + header(1)
            + '<main>\n<section class="page-title pt-sub"><h1>Selected Projects</h1>'
            + (f'<p class="intro">{E(intro)}</p>' if intro else "") + "</section>\n"
            + f'<nav class="subbar" aria-label="Sections"><ul class="subnav">{pills}</ul></nav>\n'
            + "\n".join(secs) + "\n</main>\n" + footer(text) + STICKY_JS + END)


def contact_page(css, text):
    intro = text.get("Contact Intro", "")
    conf = text.get("Contact Confirmation", "Thank you for reaching out.")
    return head("Contact | Jacob Bronstein", intro, "/contact", css) + header(2) + f"""<main>
<section class="contact">
<h1>Contact</h1>
<p>{E(intro)}</p>
<form id="cf" method="post" action="/api/contact">
<div class="pair">
<div class="f"><label for="n">Name <span class="req">(required)</span></label><input id="n" name="name" required autocomplete="name"></div>
<div class="f"><label for="e">Email <span class="req">(required)</span></label><input id="e" name="email" required type="email" autocomplete="email"></div>
</div>
<div class="f"><label for="s">Subject <span class="req">(required)</span></label><input id="s" name="subject" required></div>
<div class="f"><label for="m">Message <span class="req">(required)</span></label><textarea id="m" name="message" required rows="6"></textarea></div>
<div class="hp" aria-hidden="true"><label for="w">Leave this empty</label><input id="w" name="website" tabindex="-1" autocomplete="off"></div>
<input type="hidden" name="t" id="t">
<div class="cf-turnstile" data-sitekey="0x4AAAAAAG0iDb1f-AOWy2yt" data-size="flexible" style="margin:4px 0 16px"></div>
<button type="submit">Send</button>
<p class="note" id="note" aria-live="polite"></p>
</form>
<p class="sent" id="sent" role="status" tabindex="-1" hidden><span class="ck" aria-hidden="true">&#x2713;&#xFE0E;</span>{E(conf)}</p>
</section>
</main>
""" + footer(text) + """<script>
(function(){var f=document.getElementById('cf'),ok=document.getElementById('sent'),note=document.getElementById('note');
document.getElementById('t').value=Date.now();
f.addEventListener('submit',function(e){e.preventDefault();note.textContent='';
fetch(f.action,{method:'POST',body:new FormData(f)}).then(function(r){if(!r.ok)throw r.status;f.style.display='none';ok.hidden=false;ok.focus();})
.catch(function(c){if(window.turnstile)turnstile.reset();note.textContent='Sorry, the message did not go through. Please try again in a moment.'+(typeof c==='number'?' (Error '+c+')':'');});});})();
</script>
<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>
""" + END


def llms_txt(text, projects, services):
    lines = [f"# {text.get('Footer Name', 'Jacob Bronstein')}", "", f"> {text.get('Selected Projects Intro', '')}", "",
             f"Website: {SITE}/", ""]
    if text.get("LinkedIn URL"):
        lines += [f"LinkedIn: {text['LinkedIn URL']}", ""]
    lines += ["## Services", ""] + [f"- {s['Service']}: {s['Description']}" for s in services] + [""]
    for sec in SECTIONS:
        ps = [p for p in projects if p["Section"] == sec]
        if not ps:
            continue
        lines += [f"## {sec}", ""]
        for p in ps:
            bits = [x for x in (p.get("Credit"), p.get("Accolade")) if x]
            line = f"- [{p['Title']}]({p['Link']})" if p["Link"] else f"- {p['Title']}"
            lines.append(line + (": " + "; ".join(bits) if bits else ""))
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- build

def main():
    d = load()
    text = {r["Item"]: r["Text"] for r in d["site-text"] if r.get("Item")}
    projects = shown(d["projects"])
    projects.sort(key=lambda p: (SECTIONS.index(p["Section"]) if p["Section"] in SECTIONS else 99, num(p.get("Order"))))
    seen = set()
    for p in projects:
        a = p.get("Anchor") or slug(p["Title"])
        while a in seen:
            a += "-2"
        seen.add(a)
        p["_anchor"] = a

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(os.path.join(ROOT, "img"), os.path.join(OUT, "img"))
    css_text = open(os.path.join(ROOT, "src", "site.css"), encoding="utf-8").read()
    css = f"site.{hashlib.sha1(css_text.encode()).hexdigest()[:8]}.css"
    open(os.path.join(OUT, css), "w", encoding="utf-8").write(css_text)

    pages = {
        "index.html": home_page(d, css, text, projects),
        "selected-projects.html": projects_page(css, text, projects),
        "contact.html": contact_page(css, text),
    }
    for name, body in pages.items():
        open(os.path.join(OUT, name), "w", encoding="utf-8").write(outbound(body))

    open(os.path.join(OUT, "llms.txt"), "w", encoding="utf-8").write(llms_txt(text, projects, shown(d["services"])))
    today = date.today().isoformat()
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{today}</lastmod></url>" for p in ("/", "/selected-projects", "/contact"))
    open(os.path.join(OUT, "sitemap.xml"), "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    for f in ("_redirects", "_headers", "favicon.ico", "favicon.png", "apple-touch-icon.png"):
        shutil.copy(os.path.join(ROOT, "src", f), os.path.join(OUT, f))

    print(f"Built {len(projects)} projects into dist/")
    for w in WARN:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
