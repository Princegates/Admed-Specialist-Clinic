#!/usr/bin/env python3
"""Builds public/services/<slug>.html from tools/services_content.py.

The header, top bar, footer, chat widget and icon sprite are copied from public/index.html
so the service pages always match the home page. Run after changing either file:

    python3 tools/build_services.py
"""
import datetime
import html
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PUBLIC = os.path.join(ROOT, "public")
sys.path.insert(0, HERE)
from services_content import SERVICES  # noqa: E402

# The address the site is published at. Change it (or run with SITE_URL=https://yourdomain.com) when the clinic gets
# its own domain, then run this script again: canonical links, social previews, structured data and the sitemap follow.
# The address the site is published at (the domain is registered and served by Cloudflare).
SITE_URL = os.environ.get("SITE_URL", "https://www.admedspecialistclinic.com").rstrip("/")
e = html.escape
SITE_NAME = "ADMed Specialist Clinic"
TITLE_SUFFIX = " | " + SITE_NAME
OG_IMAGE = SITE_URL + "/assets/img/og.jpg"
CLINIC_ID = SITE_URL + "/#clinic"

# What each service is called in search results (the page heading keeps the short name)
SEO_DESCRIPTIONS = {
    "dialysis": "ADMed Specialist Clinic: Exceptional Dialysis Care, A Better Quality of Life. Hemodialysis in Spintex, Accra with a doctor present, nephrologist consults, renal nutrition and lab monitoring. Call 024 356 0080.",
}
SEO_NAMES = {
    "cardiac": "Cardiac Clinic & Cardiology",
    "nephrology": "Nephrology & Kidney Care",
    "dialysis": "Dialysis Treatment Centre",
    "dialysis-access": "Dialysis Access Procedures",
    "orthopaedic": "Orthopaedic Care",
    "gynaecology": "Gynaecology Clinic",
    "haematology": "Haematology Services",
    "urology": "Urology Clinic",
    "internal-medicine": "Internal Medicine",
    "physician-specialist": "Physician Specialist Consultation",
    "medical-laboratory": "Medical Laboratory Services",
}


def site_data():
    """Reads the settings and news entries from public/assets/js/config.js (needs Node.js)."""
    js = ("const w={};new Function('window',require('fs').readFileSync(process.argv[1],'utf8'))(w);"
          "process.stdout.write(JSON.stringify(w.ADMED))")
    try:
        out = subprocess.run(["node", "-e", js, os.path.join(PUBLIC, "assets", "js", "config.js")],
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)
    except Exception as ex:  # pragma: no cover
        print("warning: could not read config.js with Node (%s); articles and sitemap entries skipped" % ex)
        return {"news": [], "hours": [], "social": {}}


CFG = site_data()


def url(path):
    return SITE_URL + "/" + path.lstrip("/")


def full_title(base):
    """Page title for search results: add the clinic name when it fits."""
    for suffix in (TITLE_SUFFIX, " | ADMed"):
        if len(base + suffix) <= 64:
            return base + suffix
    return base


def trim(text, limit=155):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return cut + "\u2026"


def ld_script(data):
    return '<script type="application/ld+json">%s</script>' % json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def breadcrumbs(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": url(p)} for i, (n, p) in enumerate(items)]}


def seo_block(path, title, desc, kind="website", graph=None, noindex=False, extra=""):
    """Canonical link, robots, social-preview tags and structured data for one page."""
    u = url(path)
    robots = "noindex,follow" if noindex else "index,follow,max-image-preview:large,max-snippet:-1"
    parts = [
        '<link rel="canonical" href="%s">' % e(u),
        '<meta name="robots" content="%s">' % robots,
        '<meta property="og:type" content="%s">' % kind,
        '<meta property="og:site_name" content="%s">' % SITE_NAME,
        '<meta property="og:locale" content="en_GB">',
        '<meta property="og:title" content="%s">' % e(title),
        '<meta property="og:description" content="%s">' % e(desc),
        '<meta property="og:url" content="%s">' % e(u),
        '<meta property="og:image" content="%s">' % OG_IMAGE,
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="ADMed Specialist Clinic, Spintex, Accra: a white clinic building with a red tiled roof and a yellow door">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % e(title),
        '<meta name="twitter:description" content="%s">' % e(desc),
        '<meta name="twitter:image" content="%s">' % OG_IMAGE,
    ]
    if extra:
        parts.append(extra)
    if graph:
        parts.append(ld_script({"@context": "https://schema.org", "@graph": graph}))
    return "\n  ".join(parts)


GOOGLE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "")   # optional Search Console HTML-tag token


def faq_items():
    """Question and answer pairs from the FAQ section of public/index.html (plain text)."""
    raw = open(os.path.join(PUBLIC, "index.html"), encoding="utf-8").read()
    phone = CFG.get("phone", "")
    out = []
    for q, a in re.findall(r"<details[^>]*><summary>(.*?)</summary><p>(.*?)</p></details>", raw, re.S):
        a = re.sub(r'<a data-href="tel" data-bind="phone"></a>', phone, a)
        a = re.sub(r"<[^>]+>", "", a)
        out.append({"@type": "Question", "name": html.unescape(q).strip(),
                    "acceptedAnswer": {"@type": "Answer", "text": html.unescape(re.sub(r"\s+", " ", a)).strip()}})
    return out


def clinic_graph():
    soc = [v for v in (CFG.get("social") or {}).values() if v]
    days = {"Monday": "Mon", "Saturday": "Sat"}
    return [
        {"@type": "WebSite", "@id": SITE_URL + "/#website", "url": url(""), "name": SITE_NAME, "inLanguage": "en-GB",
         "publisher": {"@id": CLINIC_ID}},
        {
            "@type": "MedicalClinic", "@id": CLINIC_ID, "name": SITE_NAME, "alternateName": "ADMed Specialist Hospital",
            "slogan": "An Ease to Medical Care", "url": url(""),
            "description": "Specialist clinic in Spintex, Accra, Ghana offering cardiac, nephrology, dialysis, orthopaedic, gynaecology, haematology, urology, internal medicine, physician specialist and laboratory services.",
            "logo": SITE_URL + "/assets/img/logo.png", "image": OG_IMAGE,
            "telephone": "+233243560080", "email": "info@admedspecialistclinic.com",
            "address": {"@type": "PostalAddress", "streetAddress": "6 Worship Curve, Spintex Road (off Coca-Cola Roundabout)",
                        "addressLocality": "Spintex, Accra", "addressRegion": "Greater Accra", "addressCountry": "GH"},
            "geo": {"@type": "GeoCoordinates", "latitude": 5.6402194, "longitude": -0.1061823},
            "hasMap": CFG.get("mapsUrl") or "",
            "areaServed": [{"@type": "City", "name": "Accra"}, {"@type": "AdministrativeArea", "name": "Greater Accra Region"}],
            "openingHoursSpecification": [{"@type": "OpeningHoursSpecification",
                "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"], "opens": "06:00", "closes": "18:00"}],
            "isAcceptingNewPatients": True,
            "medicalSpecialty": ["Cardiovascular", "Nephrology", "Musculoskeletal", "Gynecologic", "Hematologic", "Urologic", "InternalMedicine", "LaboratoryScience"],
            "availableService": [
                {"@type": "MedicalTherapy", "name": "Haemodialysis (dialysis treatment)"},
                {"@type": "MedicalProcedure", "name": "AV fistula creation"},
                {"@type": "MedicalProcedure", "name": "AV graft creation"},
                {"@type": "MedicalProcedure", "name": "Central venous catheter insertion"},
                {"@type": "MedicalProcedure", "name": "Pacemaker implantation"},
                {"@type": "MedicalProcedure", "name": "IVC filter placement"},
                {"@type": "MedicalTest", "name": "Medical laboratory investigations"},
            ],
            "sameAs": soc,
        },
        {"@type": "FAQPage", "@id": SITE_URL + "/#faq", "mainEntity": faq_items(), "isPartOf": {"@id": SITE_URL + "/#website"}},
    ]


# ---- the home page's own head block (between the seo markers) is rebuilt here
HOME_TITLE = "ADMed Specialist Clinic, Accra | Dialysis, Kidney & Heart Care"
HOME_DESC = "Specialist clinic in Spintex, Accra: cardiac, kidney and dialysis care, orthopaedic, gynaecology, haematology, urology and lab services. Call 024 356 0080."
_home_path = os.path.join(PUBLIC, "index.html")
_home = open(_home_path, encoding="utf-8").read()
_block = "\n  ".join([
    "<!-- seo:start (generated by tools/build_services.py: do not edit by hand) -->",
    "<title>%s</title>" % e(HOME_TITLE),
    '<meta name="description" content="%s">' % e(HOME_DESC),
    '<link rel="preload" as="image" href="assets/photos/clinic-building-full.jpg?v=2" fetchpriority="high">',
    seo_block("", HOME_TITLE, HOME_DESC, graph=clinic_graph(),
              extra=('<meta name="google-site-verification" content="%s">' % e(GOOGLE_VERIFICATION)) if GOOGLE_VERIFICATION else ""),
    "<!-- seo:end -->",
])
_home = re.sub(r"<!-- seo:start.*?<!-- seo:end -->", lambda m: _block, _home, flags=re.S)
open(_home_path, "w", encoding="utf-8").write(_home)

home = open(_home_path, encoding="utf-8").read()
SEO_REG = {}   # generated page (path inside public/) -> how to build its head tags


def between(start, end):
    a = home.index(start)
    b = home.index(end, a)
    return home[a:b]


def to_sub(fragment):
    """Rewrite links copied from the home page so they work from /services/."""
    fragment = fragment.replace('href="#', 'href="../index.html#')
    fragment = fragment.replace('src="assets/', 'src="../assets/')
    fragment = fragment.replace('<use href="../index.html#', '<use href="#')   # icon references stay local
    fragment = fragment.replace('href="cookies.html"', 'href="../cookies.html"')
    fragment = fragment.replace('href="surgical-collaboration.html"', 'href="../surgical-collaboration.html"')
    fragment = fragment.replace('href="careers.html"', 'href="../careers.html"')
    fragment = fragment.replace('href="insights/"', 'href="../insights/"')
    return fragment


sprite = between("<!-- Icon sprite -->", '<a class="skip"')
header = to_sub(between("<!-- Top bar -->", '<main id="main">'))
chat = to_sub(between("<!-- Chat -->", '<script src="assets/js/config.js">'))
e = html.escape

SELECT_QS = {s["slug"]: "../index.html?service=" + quote(s["select"]) + "#book" for s in SERVICES}


def footer(current, prefix=""):
    foot = to_sub(between("<!-- Footer -->", "<!-- Chat -->"))
    items = "".join(
        '<li><a href="%s%s.html">%s</a></li>' % (prefix, s["slug"], e(s["name"])) for s in SERVICES
    )
    foot = re.sub(r'<ul id="footerSpecs"></ul>', '<ul id="footerSpecs">%s</ul>' % items, foot)
    return foot


def bullets(items, cls="checks"):
    return '<ul class="%s">%s</ul>' % (cls, "".join("<li>%s</li>" % e(i) for i in items))


def article(s):
    out = []
    for p in s["intro"]:
        out.append('<p class="lead-p">%s</p>' % e(p))
    if s.get("day"):
        out.append('<p class="day"><svg class="ic"><use href="#i-calendar"/></svg> <strong>Clinic day:</strong> %s</p>' % e(s["day"]))
    if s.get("figure"):
        out.append('<figure class="svc-fig"><img src="../assets/photos/%s" alt="%s" width="1080" height="810" loading="lazy"></figure>' % (e(s["figure"][0]), e(s["figure"][1])))
    if s.get("cards"):
        out.append("<h2>%s</h2>" % e(s.get("cards_h", "What we offer")) + '<div class="values">%s</div>' % "".join('<div class="value"><h3>%s</h3><p>%s</p></div>' % (e(h), e(b)) for h, b in s["cards"]))
    if s.get("posters"):
        out.append('<div class="svc-posters">%s</div>' % "".join(
            '<figure class="svc-poster"><a href="../assets/photos/%s" target="_blank" rel="noopener"><img src="../assets/photos/%s" alt="%s" width="1080" height="1080" loading="lazy"></a></figure>' % (e(f), e(f), e(a))
            for f, a in s["posters"]))
    if s.get("poster"):
        out.append('<figure class="svc-poster"><a href="../assets/photos/%s" target="_blank" rel="noopener"><img src="../assets/photos/%s" alt="%s" width="854" height="1280" loading="lazy"></a></figure>' % (e(s["poster"][0]), e(s["poster"][0]), e(s["poster"][1])))
    if not s.get("offers"):
        offers_html = ""
    elif s.get("offers_ids"):
        offers_html = '<ul class="checks">%s</ul>' % "".join('<li><a class="more-link" href="#%s">%s</a></li>' % (i, e(o)) for o, i in zip(s["offers"], s["offers_ids"]))
    else:
        offers_html = bullets(s["offers"])
    if s.get("offers"):
        out.append("<h2>%s</h2>" % e(s.get("offers_h", "What we offer")) + offers_html)
    for sec in s["sections"]:
        out.append('<h2%s>%s</h2>' % (' id="%s"' % sec["id"] if sec.get("id") else "", e(sec["h"])))
        for p in sec.get("p", []):
            out.append("<p>%s</p>" % e(p))
        if sec.get("jump"):
            out.append('<ul class="dots">%s</ul>' % "".join('<li><a class="more-link" href="#%s">%s</a></li>' % (e(i), e(h)) for h, i in sec["jump"]))
        if sec.get("bullets"):
            out.append(bullets(sec["bullets"], "dots"))
        if sec.get("link"):
            out.append('<p><a class="more-link" href="%s">%s &rarr;</a></p>' % (e(sec["link"][1]), e(sec["link"][0])))
        if sec.get("download"):
            out.append(download_box(sec["download"], "../"))
        for lk in sec.get("links", []):
            out.append('<p><a class="more-link" href="%s">%s &rarr;</a></p>' % (e(lk[1]), e(lk[0])))
    if s.get("faq"):
        out.append("<h2>Frequently asked questions</h2>" + "".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(a)) for q, a in s["faq"]))
    if s.get("see"):
        out.append("<h2>When should I book?</h2><p>Consider booking a consultation if you have:</p>" + bullets(s["see"], "dots"))
    if s.get("emergency"):
        out.append('<div class="emergency-note"><svg class="ic"><use href="#i-alert"/></svg><p><strong>Emergency?</strong> %s</p></div>' % e(s["emergency"]))
    out.append(
        '<p class="small-print">This page gives general information and does not replace advice from a doctor. '
        "To discuss your own situation, please book a consultation.</p>"
    )
    return "\n        ".join(out)


def aside(current):
    links = "".join(
        '<li><a href="%s.html"%s>%s</a></li>'
        % (s["slug"], ' class="on" aria-current="page"' if s["slug"] == current else "", e(s["name"]))
        for s in SERVICES
    )
    return """
      <aside class="svc-aside">
        <div class="aside-card aside-card--cta">
          <h3>Book an appointment</h3>
          <p>Send a request and we will call you to confirm a time.</p>
          <a class="btn btn--primary btn--block" href="%s">Book an Appointment</a>
          <a class="aside-call" data-need="phone" data-href="tel"><svg class="ic"><use href="#i-phone"/></svg> Call <span data-bind="phone"></span></a>
        </div>
        <div class="aside-card">
          <h3>Our services</h3>
          <ul class="aside-list">%s</ul>
        </div>
        <div class="aside-card" data-need="hours">
          <h3>Opening hours</h3>
          <div data-bind="hoursList"></div>
        </div>
      </aside>""" % ("%(book)s", links)


PAGE = """<!doctype html>
<html lang="en" class="no-js">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>%(seo_title)s</title>
  <meta name="description" content="%(desc)s">
  <meta name="theme-color" content="#FCA901">
  <script>
    (function(){try{var t=localStorage.getItem("admed-theme");if(!t&&window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches)t="dark";if(t==="dark"||t==="light")document.documentElement.setAttribute("data-theme",t);}catch(e){}})();
  </script>
  <link rel="icon" href="/favicon.ico?v=2" sizes="48x48">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png?v=2">
  <link rel="icon" type="image/png" sizes="192x192" href="/assets/img/icon-192.png?v=2">
  <link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png?v=2">
  <link rel="manifest" href="/site.webmanifest">
  @@SEO@@
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Open+Sans:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="../assets/css/styles.css">
</head>
<body data-base="../index.html">

<!-- Icon sprite -->
%(sprite)s
<a class="skip" href="#main">Skip to content</a>

%(header)s
<main id="main">

<section class="svc-banner%(bcls)s">
  <div class="svc-banner__img" style="background-image:url('../assets/photos/%(photo)s');background-position:%(pos)s" role="img" aria-label="%(title)s"></div>
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Home</a><span aria-hidden="true">/</span><a href="../index.html#services">Services</a><span aria-hidden="true">/</span><span aria-current="page">%(name)s</span></nav>
    <h1>%(title)s</h1>
    <p class="lead">%(banner)s</p>
    <div class="svc-banner__cta">
      <a class="btn btn--primary" href="%(book)s"><svg class="ic"><use href="#i-calendar"/></svg> Book an Appointment</a>
      <a class="btn btn--light" data-need="phone" data-href="tel"><svg class="ic"><use href="#i-phone"/></svg> Call us</a>
    </div>
  </div>
</section>

<section class="section">
  <div class="container svc-layout">
    <article class="svc-article">
        %(article)s
    </article>%(aside)s
  </div>
</section>

</main>

%(footer)s
%(chat)s
<script src="../assets/js/config.js"></script>
<script src="../assets/js/main.js"></script>
</body>
</html>
"""


def download_box(d, prefix):
    if not d:
        return ""
    return ('<p class="dl-box"><a class="btn btn--primary" href="%s%s" download><svg class="ic" aria-hidden="true"><use href="#i-download"/></svg> %s</a>'
            '<span>%s</span></p>' % (prefix, e(d[1]), e(d[0]), e(d[2]) if len(d) > 2 else "")).replace('<svg class="ic" aria-hidden="true"><use href="#i-download"/></svg> ', '')

out_dir = os.path.join(PUBLIC, "services")
os.makedirs(out_dir, exist_ok=True)
for s in SERVICES:
    title = s["name"]
    seo_name = SEO_NAMES.get(s["slug"], s["name"])
    seo_title = "%s in Spintex, Accra" % seo_name
    desc = SEO_DESCRIPTIONS.get(s["slug"]) or trim("%s at ADMed Specialist Clinic, Spintex, Accra. %s" % (seo_name, s["tile"]))
    SEO_REG["services/%s.html" % s["slug"]] = {
        "path": "services/%s" % s["slug"], "kind": "website",
        "crumbs": [("Home", ""), ("Services", "#services"), (s["name"], "services/%s" % s["slug"])],
        "faq": s.get("faq"),
        "page": "MedicalWebPage", "name": seo_name}
    book = SELECT_QS[s["slug"]]
    page = PAGE % {
        "bcls": " svc-banner--right" if s.get("banner_right") else "",
        "title": e(title),
        "seo_title": e(full_title(seo_title)),
        "name": e(s["name"]),
        "desc": e(desc),
        "sprite": sprite,
        "header": header,
        "photo": s["photo"],
        "pos": s.get("pos", "center top"),
        "banner": e(s["banner"]),
        "book": book,
        "article": article(s),
        "aside": aside(s["slug"]).replace("%(book)s", book),
        "footer": footer(s["slug"]),
        "chat": chat,
    }
    with open(os.path.join(out_dir, s["slug"] + ".html"), "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote services/%s.html" % s["slug"])


# ---------------------------------------------------------------- cookie policy (site root)
COOKIE_TABLE = [
    ("Day / night mode choice", "Local storage in your browser (admed-theme)", "Remembers whether you chose day or night mode.", "Until you clear your browser data", "Our site"),
    ("Google Fonts", "Fonts loaded from Google servers", "Displays the site's typeface. Google receives your IP address and browser details when the font files load.", "Set by Google", "Google"),
    ("Your cookie choice", "Local storage in your browser (admed-consent)", "Remembers whether you accepted third-party content or chose necessary only, so we do not ask on every visit.", "Until you clear your browser data", "Our site"),
    ("Google Maps", "Embedded map on the Contact section", "Shows our location. The map only loads after you accept. Google may then set cookies and receive data about your visit.", "Set by Google", "Google"),
    ("Appointment and job application forms", "Form data sent when you press Send Request or Submit Application", "Delivers your request or application to the clinic by email. The details you type are passed to our form service, Web3Forms, for that purpose only.", "Not stored in your browser", "Web3Forms"),
]
COOKIE_SECTIONS = [
    ("What are cookies?", [
        "Cookies are small text files that a website places on your device. Websites also use similar technologies, such as your browser's local storage, to remember choices you make. They are widely used to make websites work and to give site owners information about how they are used."]),
    ("How we use cookies and similar technologies", [
        "This website does not set advertising or analytics cookies of its own. It uses your browser's local storage to remember your day or night mode and your cookie choice, and it relies on a few services provided by other companies. These are listed in the table below."]),
    ("Services from other companies", [
        "When you use our website, content from other companies may load, and those companies may use cookies or collect information according to their own policies. We do not control this. Please read their policies for details:"]),
    ("Links to other websites", [
        "Our pages link to WhatsApp, Facebook, Instagram, Google Maps and our website developer. These sites have their own cookie and privacy policies, which apply once you leave our website."]),
    ("Your choices", [
        "The first time you visit, a notice asks whether to accept third-party content or use necessary storage only. You can change your choice at any time with the Cookie settings link at the bottom of every page.",
        "You can also delete cookies and site data, or block them, in your browser settings. If you clear this site's data, the site will forget your day or night mode and cookie choices.",
        "Most browsers explain how to manage cookies in their Help or Settings pages."]),
    ("Changes to this policy", [
        "We may update this policy if the way the website works changes. The date at the top of the page shows when it was last updated."]),
]


def cookie_page():
    def to_root(fragment):
        fragment = fragment.replace('href="#', 'href="index.html#')
        fragment = fragment.replace('<use href="index.html#', '<use href="#')
        return fragment

    tmpl = PAGE.replace("../", "")
    head = tmpl[: tmpl.index('<main id="main">')]
    tail = tmpl[tmpl.index("</main>"):]
    rows = "".join(
        "<tr><td data-label=\"Item\"><strong>%s</strong></td><td data-label=\"Type\">%s</td><td data-label=\"Purpose\">%s</td><td data-label=\"How long\">%s</td><td data-label=\"Provider\">%s</td></tr>"
        % tuple(e(c) for c in row)
        for row in COOKIE_TABLE
    )
    table = (
        '<div class="policy-table-wrap"><table class="policy-table"><thead><tr><th>Item</th><th>Type</th><th>Purpose</th><th>How long</th><th>Provider</th></tr></thead><tbody>%s</tbody></table></div>' % rows
    )
    links = (
        '<ul class="dots"><li><a href="https://policies.google.com/privacy" target="_blank" rel="noopener">Google Privacy Policy</a></li>'
        '<li><a href="https://web3forms.com/privacy" target="_blank" rel="noopener">Web3Forms privacy information</a></li></ul>'
    )
    body = []
    for h, paras in COOKIE_SECTIONS:
        body.append("<h2>%s</h2>" % e(h))
        for p in paras:
            body.append("<p>%s</p>" % e(p))
        if h.startswith("How we use"):
            body.append(table)
        if h.startswith("Services from"):
            body.append(links)
    body.append('<h2>Contact us</h2><p>If you have a question about this policy, contact us at <a data-href="mail" data-bind="email"></a> or call <a data-href="tel" data-bind="phone"></a>.</p>')
    main = """<main id="main">
<section class="svc-banner svc-banner--plain">
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span aria-hidden="true">/</span><span aria-current="page">Cookie Policy</span></nav>
    <h1>Cookie Policy</h1>
    <p class="lead">How ADMed Specialist Clinic's website uses cookies and similar technologies.</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article policy">
      <p class="small-print" style="border:0;padding:0;margin:0 0 1.4em">Last updated: %(updated)s</p>
      %(body)s
    </article>
  </div>
</section>
"""
    page = head % {
        "title": "Cookie Policy",
        "desc": "How ADMed Specialist Clinic's website uses cookies, local storage and services from other companies.",
    } if False else None
    return head, tail, main, body, to_root


head_t, tail_t, main_t, body_t, to_root = cookie_page()


class _Head(str):
    """Head template that falls back to the page title for the search-result title."""
    def __mod__(self, d):
        d = dict(d)
        d.setdefault("seo_title", full_title(d.get("title", "")))
        return str.__mod__(self, d)


head_t = _Head(head_t)
import datetime
updated = datetime.date.today().strftime("%d %B %Y").lstrip("0")
sprite_r, header_r, chat_r = sprite, to_root(between("<!-- Top bar -->", '<main id="main">')), to_root(between("<!-- Chat -->", '<script src="assets/js/config.js">'))
foot_r = to_root(between("<!-- Footer -->", "<!-- Chat -->"))
foot_r = re.sub(r'<ul id="footerSpecs"></ul>', '<ul id="footerSpecs">%s</ul>' % "".join('<li><a href="services/%s.html">%s</a></li>' % (s["slug"], e(s["name"])) for s in SERVICES), foot_r)
head_filled = head_t % {"title": "Cookie Policy", "desc": "How ADMed Specialist Clinic's website uses cookies, local storage and services from other companies.", "sprite": sprite_r, "header": header_r}
page = head_filled + (main_t % {"updated": updated, "body": "\n      ".join(body_t)}) + "\n</main>\n\n" + foot_r + "\n" + chat_r + '\n<script src="assets/js/config.js"></script>\n<script src="assets/js/main.js"></script>\n</body>\n</html>\n'
with open(os.path.join(PUBLIC, "cookies.html"), "w", encoding="utf-8") as f:
    f.write(page)
print("wrote cookies.html")


# ---------------------------------------------------------------- General Surgery Collaboration (site root)
COLLAB_TITLE = "General Surgery Collaboration"
COLLAB_LEAD = "Partnering with Independent General Surgeons"
COLLAB_BODY = [
    "ADMed Specialist Clinic welcomes professional collaboration with qualified private general surgeons seeking a suitable clinical environment to provide surgical care to their patients.",
    "We aim to foster partnerships built on mutual respect, professional integrity, patient safety, and a shared commitment to quality healthcare. Through these partnerships, surgeons may explore opportunities to utilise the clinic\u2019s available facilities and support services for appropriate surgical procedures, subject to prior assessment, agreed arrangements, and the clinic\u2019s operational and regulatory requirements.",
    "At ADMed Specialist Clinic, we recognise the importance of maintaining high professional standards, protecting patient confidentiality, ensuring informed consent, and respecting the clinical independence of collaborating surgeons. All partnerships will be guided by applicable professional and ethical standards, relevant regulatory requirements, and appropriate patient-care standards.",
]
COLLAB_CLOSE = [
    "Partner with ADMed Specialist Clinic to support accessible, coordinated, and patient-centred surgical care.",
    "For professional enquiries and collaboration opportunities, please contact our management team.",
]
collab_body = "\n      ".join("<p>%s</p>" % e(p) for p in COLLAB_BODY)
collab_cta = (
    '<div class="collab-cta">' + "".join("<p>%s</p>" % (("<strong>%s</strong>" % e(p)) if i == 0 else e(p)) for i, p in enumerate(COLLAB_CLOSE))
    + '<a class="btn btn--primary" data-need="email" data-href="mail" data-subject="Enquiry about surgical collaboration"><svg class="ic"><use href="#i-mail"/></svg> Enquire About Surgical Collaboration</a></div>'
)
collab_main = """<main id="main">
<section class="svc-banner svc-banner--plain svc-banner--collab">
  <div class="svc-banner__img" style="background-image:url('assets/photos/surgery-banner.jpg');background-position:center 40%%" role="img" aria-label="The ADMed operating theatre, with a surgical team at work and a C-arm imaging unit"></div>
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span aria-hidden="true">/</span><span aria-current="page">%s</span></nav>
    <span class="svc-banner__tag">For surgeons</span>
    <h1>%s</h1>
    <p class="lead">%s</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article">
      %s
      <div class="svc-pair">
        <figure><img src="assets/photos/surgery-theatre-1.jpg" width="960" height="1280" loading="lazy" alt="A surgical team working at the operating table in the ADMed theatre, with a C-arm imaging unit beside them"></figure>
        <figure><img src="assets/photos/surgery-theatre-2.jpg" width="960" height="1280" loading="lazy" alt="Theatre staff in scrubs preparing sterile drapes and instruments in the ADMed operating theatre"></figure>
      </div>
      %s
    </article>
  </div>
</section>
""" % (e(COLLAB_TITLE), e(COLLAB_TITLE), e(COLLAB_LEAD), collab_body, collab_cta)
collab_desc = "ADMed Specialist Clinic welcomes collaboration with qualified private general surgeons, subject to prior assessment and agreed arrangements."
collab_head = head_t % {"title": COLLAB_TITLE, "desc": collab_desc, "sprite": sprite_r, "header": header_r}
collab_page = collab_head + collab_main + "\n</main>\n\n" + foot_r + "\n" + chat_r + '\n<script src="assets/js/config.js"></script>\n<script src="assets/js/main.js"></script>\n</body>\n</html>\n'
with open(os.path.join(PUBLIC, "surgical-collaboration.html"), "w", encoding="utf-8") as f:
    f.write(collab_page)
print("wrote surgical-collaboration.html")


# ---------------------------------------------------------------- Health Insights article page (site root)
# One page serves every article: it reads ?id=... and the entry in assets/js/config.js (news).
insight_main = """<main id="main">
<section class="svc-banner svc-banner--plain">
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span aria-hidden="true">/</span><a href="index.html#updates">News, Updates &amp; Health Insights</a><span aria-hidden="true">/</span><span aria-current="page" id="insightCrumb">Article</span></nav>
    <p class="svc-banner__tag">Health Insights</p>
    <h1 id="insightTitle">Health Insights</h1>
    <p class="lead" id="insightLead"></p>
    <p class="insight-date" id="insightDate"></p>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article" id="insightBody"><p>Loading&hellip;</p></article>
    <div class="collab-cta" style="max-width:760px"><p><strong>Have a question about your own health?</strong></p><p>Book a consultation and a specialist will help.</p><a class="btn btn--primary" href="index.html#book">Book an Appointment</a></div>
  </div>
</section>
"""
insight_head = head_t % {"title": "Health Insights", "desc": "Health advice from the ADMed Specialist Clinic team.", "sprite": sprite_r, "header": header_r}
insight_page = insight_head + insight_main + "\n</main>\n\n" + foot_r + "\n" + chat_r + '\n<script src="assets/js/config.js"></script>\n<script src="assets/js/main.js"></script>\n</body>\n</html>\n'
with open(os.path.join(PUBLIC, "insight.html"), "w", encoding="utf-8") as f:
    f.write(insight_page)
print("wrote insight.html")


# ---------------------------------------------------------------- Careers page (site root)
CAREERS_VALUES = [
    ("Patient-Centred Care", "We prioritise the dignity, safety, rights, and well-being of every patient, recognising the importance of compassionate and respectful care."),
    ("Professional Excellence", "We encourage high standards of practice, accountability, competence, and continuous improvement across all areas of our operations."),
    ("Teamwork and Collaboration", "We believe that effective healthcare delivery depends on collaboration among clinical professionals, administrative personnel, and other support teams."),
    ("Integrity and Ethical Practice", "We uphold honesty, confidentiality, respect, professional accountability, and ethical conduct in our relationships with patients, colleagues, and partners."),
    ("Learning and Development", "We value knowledge sharing, skills development, and opportunities for professional growth, subject to available programmes and resources."),
]
CAREERS_AREAS = [
    "Medical specialists and visiting consultants",
    "Registered nurses and other qualified clinical professionals",
    "Dialysis and renal care professionals",
    "Medical laboratory professionals",
    "Healthcare administration and patient services",
    "Finance, operations, and other administrative support functions",
]
CAREERS_CANDIDATES = [
    "Professional competence and a commitment to quality service delivery.",
    "Compassion, empathy, and respect for patients and colleagues.",
    "Integrity, confidentiality, and sound ethical judgement.",
    "Effective communication and a willingness to work collaboratively.",
    "Commitment to patient safety and continuous professional improvement.",
    "The qualifications, experience, and professional registration required for the relevant position.",
]
CAREERS_DOCS = [
    "An updated curriculum vitae (CV).",
    "A cover letter indicating the position being applied for.",
    "Copies of relevant academic and professional certificates.",
    "Evidence of current professional registration or licensing, where applicable.",
    "Details of relevant work experience and professional references, where requested.",
]


def _ul(items, cls="checks"):
    return '<ul class="%s">%s</ul>' % (cls, "".join("<li>%s</li>" % e(i) for i in items))


def _ol(items):
    return '<ol class="steps">%s</ol>' % "".join("<li>%s</li>" % e(i) for i in items)


def _p(*paras):
    return "".join("<p>%s</p>" % e(x) for x in paras)


careers_values_html = "".join('<div class="value"><h3>%s</h3><p>%s</p></div>' % (e(h), e(b)) for h, b in CAREERS_VALUES)
position_opts = "".join("<option>%s</option>" % e(a) for a in CAREERS_AREAS)

careers_form = (
    '<form class="card form careers-form" id="apply" data-careers novalidate aria-labelledby="ctitle">'
    '<h3 id="ctitle">Apply or express your interest</h3>'
    '<input class="hp" type="checkbox" name="botcheck" tabindex="-1" autocomplete="off" aria-hidden="true">'
    '<div class="form__row"><label>Full name<input name="name" type="text" autocomplete="name" required></label>'
    '<label>Email address<input name="email" type="email" autocomplete="email" required></label></div>'
    '<div class="form__row"><label>Phone number<input name="phone" type="tel" autocomplete="tel" required></label>'
    '<label>Position or area<select name="position" id="careerPosition" required><option value="">Select a position</option>'
    + position_opts +
    '<option>Expression of interest (no current vacancy)</option></select></label></div>'
    '<label>Professional registration or licence number <span class="opt">(if applicable)</span><input name="registration" type="text"></label>'
    '<label>Link to your CV and documents <span class="opt">(optional)</span><input name="cv_link" type="url" inputmode="url" placeholder="https://"></label>'
    '<p class="form-hint">Upload your CV and certificates to Google Drive, Dropbox or similar, set the link to be viewable by anyone with it, and paste it above. You can also email them to <a data-href="mail" data-bind="email"></a> after you submit.</p>'
    '<label>Cover letter or message<textarea name="message" rows="5" placeholder="Tell us about yourself and the position you are applying for."></textarea></label>'
    '<label class="consent"><input type="checkbox" name="consent" required> <span>I confirm the information I have provided is accurate, and I agree that ADMed Specialist Clinic may use it to consider my application and to contact me about it.</span></label>'
    '<button class="btn btn--primary btn--block" type="submit">Submit Application</button>'
    '<p class="form-note" role="status" aria-live="polite"></p>'
    '</form>'
)

careers_main = """<main id="main">
<section class="svc-banner svc-banner--plain svc-banner--collab">
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="index.html">Home</a><span aria-hidden="true">/</span><span aria-current="page">Careers</span></nav>
    <span class="svc-banner__tag">Careers</span>
    <h1>Careers at ADMed Specialist Clinic</h1>
    <p class="lead">Build Your Career. Make a Difference in Healthcare.</p>
    <div class="svc-banner__cta"><a class="btn btn--primary" href="#apply">Apply Now</a><a class="btn btn--light" href="#vacancies">Current Vacancies</a></div>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article careers">
""" + _p(
    "At ADMed Specialist Clinic, we believe that quality healthcare begins with dedicated, compassionate, and skilled professionals who are committed to making a meaningful difference in the lives of patients.",
    "We are committed to fostering a professional and supportive working environment where teamwork, integrity, respect, continuous learning, and patient safety are valued. Our approach recognises that every member of our team plays an important role in delivering coordinated, ethical, and patient-centred healthcare services.",
) + """
      <h2>Why Join ADMed Specialist Clinic?</h2>
""" + _p("We seek individuals who share our commitment to professional excellence and responsible healthcare delivery. At ADMed, we value:") + '<div class="values">' + careers_values_html + """</div>
      <h2>Career Opportunities</h2>
""" + _p("ADMed Specialist Clinic welcomes applications from qualified, appropriately licensed, and motivated professionals across relevant healthcare and support disciplines.", "Potential areas of employment include:") + _ul(CAREERS_AREAS) + _p("Available positions will be advertised as vacancies arise, based on the clinic\u2019s operational requirements and staffing needs.") + """
      <h2 id="vacancies">Current Vacancies</h2>
""" + _p("We invite prospective applicants to review our published vacancies for details of available positions, responsibilities, qualifications, experience requirements, employment arrangements, and application deadlines.", "Each vacancy will include specific instructions on how to apply and the documents required.") + """
      <div class="vacancies" id="vacancyList"></div>
      <h3>No suitable vacancy available?</h3>
""" + _p("Qualified professionals may submit an expression of interest for consideration when relevant opportunities arise. Submission of an expression of interest does not guarantee an interview or employment.") + """
      <h2>Our Ideal Candidates</h2>
""" + _p("We seek individuals who demonstrate:") + _ul(CAREERS_CANDIDATES) + _p("All clinical appointments are subject to verification of the applicable qualifications, registration, licensing, and other professional requirements.") + """
      <h2>How to Apply</h2>
""" + _p("Interested candidates should follow the application instructions provided in the relevant vacancy announcement.", "Unless otherwise stated, applicants should prepare the following documents:") + _ol(CAREERS_DOCS) + _p("Applications should be submitted through the application channel specified in the vacancy announcement. Applicants are encouraged to ensure that all information provided is accurate and complete.", "For general recruitment enquiries or expressions of interest, you can use the form below or contact the clinic through its designated recruitment contact.") + """
      """ + careers_form + """
      <h2>Fair and Confidential Recruitment</h2>
""" + _p(
    "ADMed Specialist Clinic is committed to a professional, fair, and transparent recruitment process. Applications are assessed against relevant qualifications, experience, competencies, and the requirements of the position.",
    "We seek to provide equal consideration to qualified applicants without unfair discrimination and in accordance with applicable Ghanaian employment laws and regulations.",
    "Information submitted by applicants will be handled confidentially and processed for legitimate recruitment purposes in accordance with applicable data protection requirements. Access to applicant information will be restricted to authorised persons involved in the recruitment process.",
    "Only shortlisted candidates may be contacted for further assessment or interview. Where necessary, the clinic may verify qualifications, professional registration, employment history, and references, subject to applicable requirements.",
    "Submission of an application does not constitute an offer of employment.",
) + """
    </article>
  </div>
</section>
"""
careers_head = head_t % {"title": "Careers & Jobs in Spintex, Accra", "desc": "Build your career with ADMed Specialist Clinic in Spintex, Accra. See how to apply or send an expression of interest.", "sprite": sprite_r, "header": header_r}
careers_page = careers_head + careers_main + "\n</main>\n\n" + foot_r + "\n" + chat_r + '\n<script src="assets/js/config.js"></script>\n<script src="assets/js/main.js"></script>\n</body>\n</html>\n'
with open(os.path.join(PUBLIC, "careers.html"), "w", encoding="utf-8") as f:
    f.write(careers_page)
print("wrote careers.html")


# ---------------------------------------------------------------- Health Insights: one real page per article + a hub
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def nice_date(d):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", d or "")
    return "%d %s %s" % (int(m.group(3)), MONTHS[int(m.group(2)) - 1], m.group(1)) if m else (d or "")


def render_body(items):
    out, in_list = [], False
    for raw in items:
        s = str(raw)
        li = s.startswith("- ")
        if in_list and not li:
            out.append("</ul>")
            in_list = False
        if li:
            if not in_list:
                out.append('<ul class="dots">')
                in_list = True
            out.append("<li>%s</li>" % e(s[2:]))
        elif s.startswith("## "):
            out.append("<h2>%s</h2>" % e(s[3:]))
        else:
            out.append("<p>%s</p>" % e(s))
    if in_list:
        out.append("</ul>")
    return "\n        ".join(out)


INSIGHTS = sorted([n for n in CFG.get("news", []) if n.get("type") == "insight" and n.get("id") and n.get("body")],
                  key=lambda n: n.get("date", ""), reverse=True)
SERVICE_NAMES = {s["slug"]: s["name"] for s in SERVICES}
sub_head_t = PAGE[: PAGE.index('<main id="main">')]
sub_tail = "\n</main>\n\n%(footer)s\n%(chat)s\n<script src=\"../assets/js/config.js\"></script>\n<script src=\"../assets/js/main.js\"></script>\n</body>\n</html>\n"
os.makedirs(os.path.join(PUBLIC, "insights"), exist_ok=True)
_stale = set(f for f in os.listdir(os.path.join(PUBLIC, "insights")) if f.endswith(".html")) - {"index.html"}


def write_sub(rel, head, main):
    with open(os.path.join(PUBLIC, rel), "w", encoding="utf-8") as f:
        f.write(head + main + sub_tail % {"footer": footer("insights", "../services/"), "chat": chat})
    print("wrote", rel)


for n in INSIGHTS:
    rel = "insights/%s.html" % n["id"]
    _stale.discard(n["id"] + ".html")
    title = n["title"]
    desc = trim(n.get("summary") or title)
    others = [o for o in INSIGHTS if o["id"] != n["id"]][:3]
    more = ""
    if others:
        more = '<h2>More health insights</h2><ul class="dots">%s</ul>' % "".join(
            '<li><a class="more-link" href="%s.html">%s</a></li>' % (o["id"], e(o["title"])) for o in others)
    svc = ""
    if n.get("service") in SERVICE_NAMES:
        svc = '<p><a class="more-link" href="../services/%s.html">Learn more about our %s service &rarr;</a></p>' % (n["service"], e(SERVICE_NAMES[n["service"]]))
    main = """<main id="main">
<section class="svc-banner svc-banner--plain">
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Home</a><span aria-hidden="true">/</span><a href="./">Health Insights</a><span aria-hidden="true">/</span><span aria-current="page">%(crumb)s</span></nav>
    <p class="svc-banner__tag">Health Insights</p>
    <h1>%(title)s</h1>
    <p class="lead">%(lead)s</p>
    <p class="insight-date">%(date)s</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article" id="articleBody">
        %(dl)s
        %(body)s
        %(svc)s
        <p class="small-print">This article gives general information and does not replace advice from a doctor. To discuss your own situation, please book a consultation.</p>
        %(more)s
    </article>
    <div class="collab-cta" style="max-width:760px"><p><strong>Have a question about your own health?</strong></p><p>Book a consultation and a specialist will help.</p><a class="btn btn--primary" href="../index.html#book">Book an Appointment</a></div>
  </div>
</section>
""" % {"crumb": e(title), "title": e(title), "lead": e(n.get("summary", "")), "date": e(nice_date(n.get("date"))),
       "body": render_body(n["body"]), "svc": svc, "more": more, "dl": download_box(n.get("download"), "../")}
    head = sub_head_t % {"title": e(title), "seo_title": e(full_title(title)), "desc": e(desc), "sprite": sprite, "header": header}
    write_sub(rel, head, main)
    SEO_REG[rel] = {"path": "insights/%s" % n["id"], "kind": "article", "article": n,
                    "crumbs": [("Home", ""), ("Health Insights", "insights/"), (title, "insights/%s" % n["id"])]}

# hub
hub_items = "".join(
    '<li class="insight-list__item"><p class="insight-list__date">%s</p><h2><a href="%s.html">%s</a></h2><p>%s</p><a class="news__more" href="%s.html">Read the full article <span aria-hidden="true">&rarr;</span></a></li>'
    % (e(nice_date(n.get("date"))), n["id"], e(n["title"]), e(n.get("summary", "")), n["id"]) for n in INSIGHTS)
hub_main = """<main id="main">
<section class="svc-banner svc-banner--plain">
  <div class="container svc-banner__in">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Home</a><span aria-hidden="true">/</span><span aria-current="page">Health Insights</span></nav>
    <p class="svc-banner__tag">Health Insights</p>
    <h1>Health Insights</h1>
    <p class="lead">Plain-language advice from the ADMed Specialist Clinic team on kidney health, dialysis, blood pressure and more.</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <ul class="insight-list">%s</ul>
    <p class="small-print">These articles give general information and do not replace advice from a doctor.</p>
  </div>
</section>
""" % hub_items
hub_head = sub_head_t % {"title": "Health Insights", "seo_title": "Health Insights: Kidney, Dialysis & Heart Advice | ADMed",
                         "desc": "Patient guides from ADMed Specialist Clinic, Accra: kidney failure, dialysis, AV fistula, dialysis catheter, blood pressure and seeing a specialist.",
                         "sprite": sprite, "header": header}
write_sub("insights/index.html", hub_head, hub_main)
SEO_REG["insights/index.html"] = {"path": "insights/", "kind": "website", "page": "CollectionPage",
                                  "crumbs": [("Home", ""), ("Health Insights", "insights/")]}
for f in _stale:   # articles removed from config.js
    os.remove(os.path.join(PUBLIC, "insights", f))
    print("removed insights/" + f)

# other pages
SEO_REG["cookies.html"] = {"path": "cookies", "kind": "website", "page": "WebPage", "crumbs": [("Home", ""), ("Cookie Policy", "cookies")]}
SEO_REG["careers.html"] = {"path": "careers", "kind": "website", "page": "WebPage", "crumbs": [("Home", ""), ("Careers", "careers")]}
SEO_REG["surgical-collaboration.html"] = {"path": "surgical-collaboration", "kind": "website", "page": "WebPage",
                                         "crumbs": [("Home", ""), ("General Surgery Collaboration", "surgical-collaboration")]}
SEO_REG["insight.html"] = {"path": "insight", "kind": "website", "noindex": True, "crumbs": []}


# ---------------------------------------------------------------- finish: put the SEO tags into every generated page
def finish(rel, info):
    fp = os.path.join(PUBLIC, rel)
    page = open(fp, encoding="utf-8").read()
    title = html.unescape(re.search(r"<title>(.*?)</title>", page, re.S).group(1))
    desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1))
    u = url(info["path"])
    graph = []
    if info.get("crumbs"):
        bc = breadcrumbs(info["crumbs"])
        bc["@id"] = u + "#breadcrumb"
        if info["kind"] == "article":
            n = info["article"]
            graph.append({"@type": "Article", "@id": u + "#article", "headline": n["title"], "description": desc,
                          "datePublished": n.get("date"), "dateModified": n.get("date"), "inLanguage": "en-GB",
                          "mainEntityOfPage": {"@type": "WebPage", "@id": u}, "url": u,
                          "image": OG_IMAGE, "author": {"@id": CLINIC_ID}, "publisher": {"@id": CLINIC_ID},
                          "isPartOf": {"@id": SITE_URL + "/#website"}, "breadcrumb": {"@id": bc["@id"]}})
        else:
            graph.append({"@type": info.get("page", "WebPage"), "@id": u + "#webpage", "url": u, "name": title,
                          "description": desc, "inLanguage": "en-GB", "isPartOf": {"@id": SITE_URL + "/#website"},
                          "about": {"@id": CLINIC_ID}, "publisher": {"@id": CLINIC_ID}, "breadcrumb": {"@id": bc["@id"]}})
        graph.append(bc)
        if info.get("faq"):
            graph.append({"@type": "FAQPage", "@id": u + "#faq", "isPartOf": {"@id": u + "#webpage"},
                          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in info["faq"]]})
    block = seo_block(info["path"], title, desc, kind=info["kind"], graph=graph or None, noindex=info.get("noindex", False))
    open(fp, "w", encoding="utf-8").write(page.replace("@@SEO@@", block))


for rel, info in SEO_REG.items():
    finish(rel, info)

# ---------------------------------------------------------------- sitemap.xml and robots.txt
entries = [("", None)]
entries += [("services/%s" % s["slug"], None) for s in SERVICES]
entries += [("insights/", None)] + [("insights/%s" % n["id"], n.get("date")) for n in INSIGHTS]
entries += [("surgical-collaboration", None), ("careers", None), ("cookies", None)]
xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for path, last in entries:
    xml.append("  <url><loc>%s</loc>%s</url>" % (url(path), "<lastmod>%s</lastmod>" % last if last else ""))
xml.append("</urlset>")
open(os.path.join(PUBLIC, "sitemap.xml"), "w", encoding="utf-8").write("\n".join(xml) + "\n")
open(os.path.join(PUBLIC, "robots.txt"), "w", encoding="utf-8").write(
    "User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: %s\n" % url("sitemap.xml"))
print("wrote sitemap.xml (%d urls) and robots.txt" % len(entries))


# ---------------------------------------------------------------- 404 page and cache / security headers
notfound_main = """<main id="main">
<section class="svc-banner svc-banner--plain">
  <div class="container svc-banner__in">
    <p class="svc-banner__tag">Page not found</p>
    <h1>We could not find that page</h1>
    <p class="lead">The address may have changed or been typed wrongly. These links will help you find what you need.</p>
  </div>
</section>
<section class="section">
  <div class="container">
    <article class="svc-article">
      <ul class="checks">
        <li><a class="more-link" href="/">ADMed Specialist Clinic home page</a></li>
        <li><a class="more-link" href="/#services">Our services</a></li>
        <li><a class="more-link" href="/#book">Book an appointment</a></li>
        <li><a class="more-link" href="/insights/">Health insights</a></li>
        <li><a class="more-link" href="/#contact">Opening hours and location</a></li>
      </ul>
      <p>You can also call us on <a data-href="tel" data-bind="phone"></a>.</p>
    </article>
  </div>
</section>
"""
nf_head = head_t % {"title": "Page not found", "seo_title": "Page not found | ADMed Specialist Clinic", "desc": "This page could not be found.", "sprite": sprite_r, "header": header_r}
nf_page = nf_head + notfound_main + "\n</main>\n\n" + foot_r + "\n" + chat_r + '\n<script src="/assets/js/config.js"></script>\n<script src="/assets/js/main.js"></script>\n</body>\n</html>\n'
# a 404 can be served for any address, so every link and file must be absolute
nf_page = re.sub(r'(href|src)="(?!https?:|mailto:|tel:|/|#|data:)([^"]*)"', lambda m: '%s="/%s"' % (m.group(1), m.group(2)), nf_page)
nf_page = nf_page.replace('href="/index.html#', 'href="/#').replace('href="#', 'href="/#')
nf_page = nf_page.replace('<use href="/#', '<use href="#')
nf_page = nf_page.replace('<body>', '<body data-base="/">', 1) if '<body data-base' not in nf_page else nf_page
nf_page = nf_page.replace('<meta name="theme-color"', '<meta name="robots" content="noindex"><meta name="theme-color"', 1)
with open(os.path.join(PUBLIC, "404.html"), "w", encoding="utf-8") as f:
    f.write(nf_page)
print("wrote 404.html")

open(os.path.join(PUBLIC, "_headers"), "w", encoding="utf-8").write("""/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: SAMEORIGIN
  Permissions-Policy: camera=(), microphone=(), geolocation=()

/assets/photos/*
  Cache-Control: public, max-age=604800

/assets/img/*
  Cache-Control: public, max-age=604800

/assets/css/*
  Cache-Control: public, max-age=3600, must-revalidate

/assets/js/*
  Cache-Control: public, max-age=3600, must-revalidate
""")
print("wrote _headers")


# ---------------------------------------------------------------- clean internal links
# Point every internal page link straight at its final address (no .html, no index.html), so visitors and
# search engines are not sent through a redirect first. Runs over every page, including index.html.
_HREF = re.compile(r'(?<![\w-])href="([^"#?][^"]*?)([#?][^"]*)?"')


def _clean_links(rel, text):
    here = os.path.dirname(rel)

    def fix(m):
        path, tail = m.group(1), m.group(2) or ""
        if re.match(r"(https?:|mailto:|tel:|data:|javascript:|/)", path):
            return m.group(0)
        target = os.path.normpath(os.path.join(here, path)).replace("\\", "/")
        if path.endswith("/"):
            new = "/" + (target + "/" if target != "." else "")
        elif target.endswith("index.html"):
            new = "/" + target[: -len("index.html")]
        elif target.endswith(".html"):
            new = "/" + target[:-5]
        else:
            return m.group(0)
        return 'href="%s%s"' % (new, tail)

    return _HREF.sub(fix, text)


_changed = 0
for _root, _dirs, _files in os.walk(PUBLIC):
    for _f in _files:
        if not _f.endswith(".html"):
            continue
        _fp = os.path.join(_root, _f)
        _rel = os.path.relpath(_fp, PUBLIC).replace("\\", "/")
        _old = open(_fp, encoding="utf-8").read()
        _new = _clean_links(_rel, _old)
        if _new != _old:
            open(_fp, "w", encoding="utf-8").write(_new)
            _changed += 1
print("cleaned internal links in %d pages" % _changed)
