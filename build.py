#!/usr/bin/env python3
"""Build the GetBookkeepers static site (getbookkeepers.com) from pages/**/*.md into dist/."""

from __future__ import annotations

import base64
import datetime as dt
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
PAGES_DIR = ROOT / "pages"
STATIC_DIR = ROOT / "static"
DIST_DIR = ROOT / "dist"

SITE_NAME = "GetBookkeepers"
SITE_URL = "https://www.getbookkeepers.com"
# The real Staff Financial Group hiring request form (Get Started). Every page's one CTA points here.
GET_STARTED_URL = "/get-started/"
SF_URL = "https://www.stafffinancial.com/"
HIRING_CLUB_URL = "https://100xrecruiting.com/hiring-club/join?b=stafffinancial"
SF_ORG_ID = "https://www.stafffinancial.com/#organization"
PROOF = "Led by a Big 4 CPA who has been placing accounting and finance talent since 1998."
TEMPS_URL = "https://www.stafffinancial.com/temps.html"
SALARY_GUIDE_URL = "https://www.stafffinancial.com/salary-guide-2027"
BOOKKEEPER_RECRUITERS_URL = "https://www.stafffinancial.com/bookkeeper-recruiters"
# Public Turnstile site key for this site's own widget. Unset until it is saved on Render.
TURNSTILE_SITEKEY = os.environ.get("GETBOOKKEEPERS_TURNSTILE_SITEKEY", "").strip()
PHONES = ("404-250-0790", "678-777-5627")
JOBS_URL = "https://100xjobs.com/"
# Google Analytics 4 measurement ID for getbookkeepers.com.
GA_ID = "G-MY4ZXB0KK6"
# One switch for candidate search. Today this is the public metro feed.
# Replace it when the shared full-database contract is ready.
CANDIDATE_SEARCH_URL = "https://100xrecruiting.com/api/public/candidates/search"
FAQ_HEADING = "## Frequently asked questions"
MAX_DESC = 150
MAX_TITLE = 60
KINDS = {"home", "service", "hub", "role", "local", "area", "city", "industry", "salary", "faq", "page", "lead", "search"}
# Pages that get Article schema (guides), matching how oneminuteinterviewtips marks up its guides.
ARTICLE_KINDS = {"role", "local", "area", "city", "industry", "salary"}
ATLANTA, FAQ, ROLES_HUB, IND_HUB, SALARY, JOBS_PAGE = (
    "/atlanta/", "/faq/", "/roles/", "/industries/", "/bookkeeper-salary/", "/job-seekers/")
DEFAULT_PROFILE_QUERIES = "bookkeeper|full charge bookkeeper|accounting bookkeeper"
FEED_API = CANDIDATE_SEARCH_URL
BOOKKEEP_RE = re.compile(r"bookkeep", re.I)
CARD_EXCLUDE_RE = re.compile(
    r"office manager|assistant|asst|owner|founder|co-owner|server|virtual|coach|operations manager|\bVA\b", re.I)
CARD_AT_RE = re.compile(r"\s(at|@)\s|@", re.I)
CARD_MIN = 3
CARD_MAX = 12
TICKER_MAX = 24
FULL_CHARGE_RE = re.compile(r"full.?charge", re.I)


def _towns(*names: str) -> tuple[str, ...]:
    return tuple(n.lower() for n in names)


# Home city plus towns a bookkeeper would realistically commute from. See the city page plan.
CITY_CATCHMENT = {
    "/atlanta/alpharetta-ga/": _towns("Alpharetta", "Milton"),
    "/atlanta/athens-ga/": _towns("Athens", "Watkinsville"),
    "/atlanta/buckhead-ga/": _towns("Buckhead", "Atlanta"),
    "/atlanta/cumberland-ga/": _towns("Cumberland", "Smyrna", "Mableton", "Vinings", "Austell"),
    "/atlanta/cumming-ga/": _towns("Cumming", "Forsyth"),
    "/atlanta/duluth-ga/": _towns("Duluth", "Suwanee", "Lawrenceville", "Buford", "Snellville"),
    "/atlanta/johns-creek-ga/": _towns("Johns Creek"),
    "/atlanta/marietta-ga/": _towns("Marietta", "Kennesaw", "Acworth", "Woodstock", "Powder Springs", "Canton"),
    "/atlanta/midtown-ga/": _towns("Midtown", "Atlanta"),
    "/atlanta/norcross-ga/": _towns("Norcross", "Peachtree Corners", "Lilburn", "Tucker"),
    "/atlanta/roswell-ga/": _towns("Roswell"),
    "/atlanta/sandy-springs-ga/": _towns("Sandy Springs", "Dunwoody"),
}
ATLANTA_CATCHMENT = _towns("Atlanta", "Decatur", "East Point", "College Park", "Lithonia", "Stone Mountain", "Douglasville", "Union City")
AREA_CATCHMENT = {
    "/atlanta/north-fulton-forsyth/": _towns("Alpharetta", "Milton", "Roswell", "Johns Creek", "Cumming", "Forsyth"),
    "/atlanta/gwinnett-norcross-duluth/": _towns("Norcross", "Peachtree Corners", "Lilburn", "Tucker", "Duluth", "Suwanee", "Lawrenceville", "Buford", "Snellville"),
    "/atlanta/buckhead-midtown-sandy-springs/": _towns("Buckhead", "Midtown", "Sandy Springs", "Dunwoody", "Atlanta"),
    "/atlanta/cumberland-marietta/": _towns("Cumberland", "Smyrna", "Mableton", "Vinings", "Austell", "Marietta", "Kennesaw", "Acworth", "Woodstock", "Powder Springs", "Canton"),
}
# Copy rules (see the copy-and-page-rules-check skill). The build fails if rendered text breaks one.
BANNED = [
    ("\u2014", "em dash"), ("\u2013", "en dash"), (r"\bpermanent\b", "say Direct Hire"),
    (r"\bprojects?\b", "say job"), (r"\bscout\b", "never Scout"), (r"zip\s?apply", "promote 100X"),
    (r"\bfree\b", "no free claims"), (r"video resume", "say video intro"), ("\u2122", "no TM"),
    (r"\bclaude\b", "no vendor names"),
    (r"since 2005", "no since 2005"), (r"over 20 years", "no over 20 years"),
    (r"almost 30 years", "no almost 30 years"), (r"\bNorthPoint\b", "NorthPoint stays in schema only"),
    (r"\bblind", "no blind"),
]

# Same @id stafffinancial.com already publishes, so this site does not mint a second organization.
# NorthPoint stays on that node as parentOrganization and is not repeated in visible copy.
AGENCY = {
    "@type": "EmploymentAgency",
    "@id": SF_ORG_ID,
    "name": "Staff Financial Group",
    "url": SF_URL,
    "telephone": "+1-404-250-0790",
    "address": {"@type": "PostalAddress", "addressLocality": "Atlanta", "addressRegion": "GA", "addressCountry": "US"},
    "sameAs": [SF_URL],
    "parentOrganization": {"@type": "Organization", "name": "NorthPoint Search Group", "url": "https://www.northpointsearchgroup.com/"},
}
AGENCY_REF = {"@id": SF_ORG_ID}
DEFAULT_AREA = [{"@type": "City", "name": "Atlanta"}, {"@type": "AdministrativeArea", "name": "Georgia"},
                {"@type": "Country", "name": "United States"}]

SLUG_PATH_RE = re.compile(r"^/(?:[a-z0-9]+(?:-[a-z0-9]+)*/)*$")


# ---------- loading ----------

def parse_front_matter(text: str, name: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        raise ValueError(f"{name}: missing front matter")
    _, fm, body = text.split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"')
    return meta, body.strip()


def split_faq(body: str, name: str) -> tuple[str, list[tuple[str, str]]]:
    if FAQ_HEADING not in body:
        return body, []
    main, faq_md = body.split(FAQ_HEADING, 1)
    faqs = []
    for block in re.split(r"^### ", faq_md, flags=re.M)[1:]:
        q, _, a = block.partition("\n")
        if not a.strip():
            raise SystemExit(f"{name}: FAQ '{q}' has no answer")
        faqs.append((q.strip(), a.strip()))
    return main.strip(), faqs


def plain(md_text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md_text)
    return re.sub(r"[*_`#>]", "", text).strip()


def split_list(value: str) -> list[str]:
    return [p.strip() for p in value.split(",") if p.strip()]


def load_pages() -> list[dict]:
    pages, paths, titles, descs = [], set(), set(), set()
    required = ("title", "description", "h1", "lede", "path", "kicker", "image", "crumb", "kind", "date", "anchor")
    for src in sorted(PAGES_DIR.rglob("*.md")):
        meta, body = parse_front_matter(src.read_text(encoding="utf-8"), src.name)
        for f in required:
            if not meta.get(f):
                raise SystemExit(f"{src.name} is missing '{f}'")
        if not SLUG_PATH_RE.match(meta["path"]):
            raise SystemExit(f"{src.name}: bad path {meta['path']}")
        for seen, key in ((paths, "path"), (titles, "title"), (descs, "description")):
            if meta[key] in seen:
                raise SystemExit(f"{src.name}: duplicate {key}")
            seen.add(meta[key])
        if len(meta["description"]) > MAX_DESC:
            raise SystemExit(f"{src.name}: description is {len(meta['description'])} chars (max {MAX_DESC})")
        if len(meta["title"]) > MAX_TITLE:
            raise SystemExit(f"{src.name}: title is {len(meta['title'])} chars (max {MAX_TITLE})")
        if meta["kind"] not in KINDS:
            raise SystemExit(f"{src.name}: unknown kind {meta['kind']}")
        if not (STATIC_DIR / "images" / meta["image"]).is_file():
            raise SystemExit(f"{src.name}: image {meta['image']} not found")
        main, faqs = split_faq(body, src.name)
        pages.append({**meta, "body": main, "faqs": faqs, "date": dt.date.fromisoformat(meta["date"]),
                      "services": split_list(meta.get("services", "")), "roles": split_list(meta.get("roles", "")),
                      "order": int(meta.get("order", "50")), "og_image": f"og-{Path(meta['image']).stem}.png"})
    by = {p["path"]: p for p in pages}
    for p in pages:
        if p["kind"] == "city" and p.get("area") in by:
            p["area_crumb"] = by[p["area"]]["crumb"]
    return pages


def of_kind(pages: list[dict], kind: str) -> list[dict]:
    return sorted((p for p in pages if p["kind"] == kind), key=lambda p: (p["order"], p["path"]))


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["extra", "sane_lists"])


# ---------- page parts ----------

def started_url(page: dict) -> str:
    """Get Started on this site, tagged source=getbookkeepers, with the page's role and city when we know them."""
    if page.get("cta_url"):
        return page["cta_url"]
    role = "Bookkeeper"
    if page["path"] == "/roles/full-charge-bookkeeper/":
        role = "Full-charge bookkeeper"
    elif page["path"] == "/roles/payroll-specialist/":
        role = "Payroll specialist"
    elif page["path"] == "/roles/staff-accountant/":
        role = "Staff accountant"
    elif page["path"] == "/roles/accounts-payable-and-receivable-clerks/":
        role = "AP or AR clerk"
    params = {"source": "getbookkeepers", "role": role}
    if page.get("city"):
        params["location"] = f"{page['city']}, GA"
    elif page["path"] == ATLANTA or page.get("kind") in ("area", "local"):
        params["location"] = "Atlanta, GA"
    return GET_STARTED_URL + "?" + urllib.parse.urlencode(params)


def cta_button(label: str = "Get Started", url: str = GET_STARTED_URL, extra: str = "") -> str:
    kind = "get-started" if url == GET_STARTED_URL or url.startswith(GET_STARTED_URL) else "find-jobs"
    return f'<a class="btn btn-cta{extra}" href="{html.escape(url)}" data-cta="{kind}">{html.escape(label)}</a>'


def ga_snippet() -> str:
    if not GA_ID:
        return ""
    return f"""
  <script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{GA_ID}');
  document.addEventListener('click',function(e){{var a=e.target.closest('[data-cta]');if(a){{gtag('event','generate_lead',{{cta:a.dataset.cta,page:location.pathname}});}}}});</script>"""


def article_meta(page: dict) -> str:
    if page.get("kind") not in ARTICLE_KINDS:
        return ""
    d = page["date"].isoformat()
    return f'\n  <meta property="article:published_time" content="{d}">\n  <meta property="article:modified_time" content="{d}">'


def nav_html(page: dict, pages: list[dict]) -> str:
    def menu(label: str, href: str, items: list[dict], current: bool, extra: tuple[tuple[str, str], ...] = ()) -> str:
        links = "".join(f'<a href="{p["path"]}">{html.escape(p["crumb"])}</a>' for p in items)
        links += "".join(f'<a href="{url}">{html.escape(text)}</a>' for text, url in extra)
        cur = ' aria-current="page"' if current else ""
        return (f'<div class="nav-item has-menu"><a class="nav-top" href="{href}"{cur}>{label}</a>'
                f'<div class="nav-menu{" nav-menu-wide" if len(items) > 8 else ""}">{links}</div></div>')

    path, kind = page["path"], page.get("kind")
    areas = of_kind(pages, "area")
    atl_items = [p for p in pages if p["path"] == ATLANTA] + areas + of_kind(pages, "city")
    return (
        menu("Ways to hire", "/#ways-to-hire", of_kind(pages, "service"), kind == "service")
        + menu("Roles", ROLES_HUB, of_kind(pages, "role"), path.startswith(ROLES_HUB))
        + menu("Industries", IND_HUB, of_kind(pages, "industry"), path.startswith(IND_HUB))
        + menu("Atlanta", ATLANTA, atl_items, path.startswith(ATLANTA))
        + f'<div class="nav-item"><a class="nav-top" href="{SALARY}"{" aria-current=\"page\"" if path == SALARY else ""}>Salary data</a></div>'
        + f'<div class="nav-item"><a class="nav-top" href="{FAQ}"{" aria-current=\"page\"" if path == FAQ else ""}>FAQ</a></div>'
    )


def brand_html(extra: str = "") -> str:
    return (f'<a class="brand{extra}" href="/" aria-label="GetBookkeepers.com home">'
            '<img src="/images/sfg-mark.png" alt="GetBookkeepers.com" width="38" height="45">'
            '<span class="brand-text"><span class="brand-name">GetBookkeepers.com</span>'
            '<span class="brand-tag">Powered by Staff Financial Group</span></span></a>')


def page_shell(page: dict, content: str, schema: list[dict], pages: list[dict], scripts: str = "") -> str:
    url = SITE_URL + page["path"]
    t, d = html.escape(page["title"]), html.escape(page["description"])
    og_img = f"{SITE_URL}/images/{page['og_image']}"
    ld = json.dumps({"@context": "https://schema.org", "@graph": schema}, ensure_ascii=False, indent=1)
    services, roles, inds, areas = (of_kind(pages, k) for k in ("service", "role", "industry", "area"))

    def col(title: str, items: list[tuple[str, str]]) -> str:
        return f'<div><h2 class="footer-h">{title}</h2><ul>' + "".join(f'<li><a href="{h}">{html.escape(l)}</a></li>' for h, l in items) + "</ul></div>"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{t}</title>
  <meta name="description" content="{d}">
  <link rel="canonical" href="{url}">
  <meta name="robots" content="index, follow">
  <meta name="theme-color" content="#0b1f3d">
  <link rel="icon" href="/favicon.png" type="image/png" sizes="32x32">
  <link rel="icon" href="/favicon.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:type" content="{'article' if page.get('kind') in ARTICLE_KINDS else 'website'}">{article_meta(page)}
  <meta property="og:locale" content="en_US">
  <meta property="og:title" content="{t}">
  <meta property="og:description" content="{d}">
  <meta property="og:url" content="{url}">
  <meta property="og:image" content="{og_img}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{t}">
  <meta name="twitter:description" content="{d}">
  <meta name="twitter:image" content="{og_img}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Outfit:wght@500;600;700&display=swap">
  <link rel="stylesheet" href="/css/styles.css">
  <script type="application/ld+json">
{ld}
  </script>{ga_snippet()}
</head>
<body>
  <a class="skip" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="wrap header-inner">
      {brand_html()}
      <nav class="nav" aria-label="Main">{nav_html(page, pages)}</nav>
      {cta_button("Search jobs", page["cta_url"], " btn-sm header-cta") if page.get("cta_url") else cta_button(url=started_url(page), extra=" btn-sm header-cta")}
    </div>
  </header>
  <main id="main">
{content}
  </main>
  <footer class="site-footer">
    <div class="wrap footer-grid">
      <div class="footer-about">
        {brand_html(" brand-footer")}
        <p>GetBookkeepers is a service of <a href="{SF_URL}">Staff Financial Group</a>. {html.escape(PROOF)}</p>
        <p><a href="tel:+14042500790">{PHONES[0]}</a> &middot; <a href="tel:+16787775627">{PHONES[1]}</a></p>
      </div>
      {col("Ways to hire", [(p["path"], p["crumb"]) for p in services])}
      {col("Roles", [(ROLES_HUB, "All bookkeeper roles")] + [(p["path"], p["crumb"]) for p in roles])}
      {col("Industries", [(IND_HUB, "All industries")] + [(p["path"], p["crumb"]) for p in inds])}
      {col("Atlanta", [(ATLANTA, "Metro Atlanta")] + [(p["path"], p["crumb"]) for p in areas] + [(SALARY, "Bookkeeper salary data"), (FAQ, "FAQ"), (JOBS_PAGE, "Bookkeeping jobs")])}
      {col("Atlanta cities", [(p["path"], p["crumb"]) for p in of_kind(pages, "city")])}
    </div>
    <div class="wrap footer-base">Atlanta, GA &middot; &copy; {dt.date.today().year} Staff Financial Group. Powered by Staff Financial Group. All rights reserved. &middot; <a href="{TEMPS_URL}">Browse available talent</a> &middot; <a href="{SALARY_GUIDE_URL}">2026 Salary Guide</a></div>
  <p class="social-li" style="text-align:center;margin:14px 0 0;"><a href="https://www.linkedin.com/in/guscawley/" target="_blank" rel="noopener" style="color:inherit;text-decoration:underline;">LinkedIn</a></p></footer>{scripts}
</body>
</html>
"""


def crumb_trail(page: dict) -> list[tuple[str, str]]:
    trail = [("/", "Home")]
    p = page["path"]
    if page["kind"] == "role":
        trail.append((ROLES_HUB, "Bookkeeper roles"))
    elif page["kind"] == "industry":
        trail.append((IND_HUB, "Industries"))
    elif page["kind"] == "area":
        trail.append((ATLANTA, "Atlanta"))
    elif page["kind"] == "city":
        trail.append((ATLANTA, "Atlanta"))
        if page.get("area") and page["area"] != ATLANTA:
            trail.append((page["area"], page["area_crumb"]))
    if p != "/":
        trail.append((p, page["crumb"]))
    return trail


def h1_html(page: dict) -> str:
    h1 = html.escape(page["h1"])
    acc = page.get("h1_accent")
    if acc and html.escape(acc) in h1:
        h1 = h1.replace(html.escape(acc), f'<span class="accent">{html.escape(acc)}</span>', 1)
    return h1


def home_search_hero(page: dict) -> str:
    """White hero with one job-title box and one green action."""
    return f"""    <section class="hire-hero">
      <div class="wrap hire-hero-inner">
        <p class="eyebrow"><span class="dot"></span>{html.escape(page['kicker'])}</p>
        <h1>{h1_html(page)}</h1>
        <p class="lede">{html.escape(page['lede'])}</p>
        <form class="hire-search" action="/candidates/" method="get">
          <label class="hire-label" for="job-title">Job title</label>
          <div class="hire-row">
            <input id="job-title" name="title" type="search" placeholder="Bookkeeper" required autocomplete="off" enterkeyhint="search">
            <button class="btn btn-go" type="submit">Preview candidates</button>
          </div>
        </form>
      </div>
    </section>"""


def hero(page: dict) -> str:
    if page["path"] == "/":
        return home_search_hero(page)
    cta_url = page.get("cta_url") or started_url(page)
    cta_label = page.get("cta_label", "Get Started")
    crumbs = ""
    if page["path"] != "/":
        crumbs = '<nav class="crumbs" aria-label="Breadcrumb">' + " / ".join(
            f'<a href="{h}">{html.escape(l)}</a>' for h, l in crumb_trail(page)[:-1]
        ) + f' / <span aria-current="page">{html.escape(page["crumb"])}</span></nav>'
    return f"""    <section class="hero">
      <div class="wrap hero-grid">
        <div class="hero-copy">
          {crumbs}
          <p class="eyebrow"><span class="dot"></span>{html.escape(page['kicker'])}</p>
          <h1>{h1_html(page)}</h1>
          <p class="lede">{html.escape(page['lede'])}</p>
          <div class="hero-actions">{cta_button(cta_label, cta_url, ' btn-lg')}<span class="hero-note">{html.escape(page.get('cta_note', 'Tell us about the job. A shortlist comes back in 48 to 72 hours.'))}</span></div>
        </div>
        <figure class="hero-art"><img src="/images/{page['image']}" alt="{html.escape(page.get('image_alt') or page['h1'])}" width="800" height="520"></figure>
      </div>
    </section>"""


VIDEO_NAME = "Atlanta Bookkeeper Staffing | Year-End Help, Top Grading, Succession Planning | GetBookkeepers.com"
VIDEO_DESC = (
    "Hire a bookkeeper in Greater Atlanta for year-end help, top grading, or succession planning. "
    "GetBookkeepers, a Staff Financial Group service, places bookkeepers through Temp, Contract, "
    "Temp-to-Hire, Direct Hire, or Payrolling. Get started at getbookkeepers.com."
)
VIDEO_MP4 = "/media/getbookkeepers-promo.mp4"
VIDEO_POSTER = "/media/getbookkeepers-promo-poster.jpg"


def promo_video_html(page: dict) -> str:
    """Homepage promo, below the search. Controls only, no autoplay."""
    if page["path"] != "/":
        return ""
    return (
        '    <section class="promo-band">\n'
        '      <div class="wrap promo-video">\n'
        f'        <video class="promo-video-player" controls playsinline preload="metadata" poster="{VIDEO_POSTER}" width="1280" height="720">\n'
        f'          <source src="{VIDEO_MP4}" type="video/mp4">\n'
        f'          Your browser does not play this video. You can <a href="{VIDEO_MP4}">download it</a>.\n'
        "        </video>\n"
        "      </div>\n"
        "    </section>"
    )


def request_dialog_html() -> str:
    """Request résumé: candidate on the left, a short two-column form on the right, one green Submit.
    Same public inquiry API Staff Financial uses. Like the Get Started form, it needs this site's Turnstile key;
    without it the right side shows the phone numbers instead of a form that 100X would refuse."""
    calls = (f'<p>Call <a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a> '
             "and tell us which candidate you want.</p>")
    if TURNSTILE_SITEKEY:
        right = f"""<form id="requestForm" data-turnstile-sitekey="{html.escape(TURNSTILE_SITEKEY)}" method="post" novalidate>
            <div class="form-row">
              <label>Your name *<input name="name" required autocomplete="name"></label>
              <label>Company *<input name="company" required autocomplete="organization"></label>
            </div>
            <div class="form-row">
              <label>Work email *<input type="email" name="email" required autocomplete="email"></label>
              <label>Phone<input type="tel" name="phone" autocomplete="tel"></label>
            </div>
            <label>What do you need?<textarea name="need" rows="3" placeholder="The job, the start date, anything we should know"></textarea></label>
            <p class="form-error" id="requestError" role="alert" hidden></p>
            <button class="btn-go" type="submit">Submit</button>
          </form>
          <p class="alert-success" id="requestSent" role="status" hidden>Request received. Our team will send the résumé and follow up.</p>"""
    else:
        right = f'<div class="lead-fallback">{calls}</div>'
    return f"""    <div class="request-dialog" id="requestDialog" role="dialog" aria-modal="true" aria-labelledby="requestTitle" hidden>
      <div class="request-box">
        <button type="button" class="request-close" data-close-request aria-label="Close">&times;</button>
        <div class="request-grid">
          <div class="request-candidate" id="requestCandidate"></div>
          <div class="request-side">
            <h2 id="requestTitle">Request résumé</h2>
            <p class="request-sub">Tell us who you are and what you need. We will know which candidate you asked about.</p>
            {right}
          </div>
        </div>
      </div>
    </div>"""


def candidates_shell() -> str:
    def pill(name: str, label: str) -> str:
        return (
            f'<div class="talent-pill-wrap"><button type="button" class="talent-pill" data-filter="{name}" aria-expanded="false">{label} '
            f'<span class="facet-count" data-count="{name}">0</span></button>'
            f'<div class="talent-panel" id="panel-{name}" hidden></div></div>'
        )
    return f"""    <section class="talent-results" id="talentApp" data-search-url="{html.escape(CANDIDATE_SEARCH_URL)}">
      <div class="wrap">
        <h2>Explore our talent network</h2>
        <div class="talent-filters" id="talentFilters">
          {pill("location", "Location")}
          {pill("skills", "Skills")}
          {pill("edu", "Education")}
          {pill("years", "Years of Experience")}
          <button type="button" class="talent-clear" id="clearFilters">Clear Filters <span class="facet-count" data-count="clear">0</span></button>
        </div>
        <p class="talent-count" id="talentCount" aria-live="polite">Loading candidates.</p>
        <p class="talent-busy" id="talentBusy" hidden>Search is busy, try again in a moment <button type="button" class="btn btn-go" id="tryAgain">Try again</button></p>
        <div class="talent-grid" id="talentGrid"></div>
        <p class="talent-empty" id="talentEmpty" hidden></p>
        <noscript><p>Call <a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a> to preview candidates.</p></noscript>
      </div>
    </section>
{request_dialog_html()}"""



TICKER_QUERIES = DEFAULT_PROFILE_QUERIES


def clean_title(title: str) -> str:
    return re.sub(r"^[^A-Za-z0-9]+", "", title or "").strip()


def usable_card(c: dict, extra: re.Pattern | None = None) -> bool:
    """Bookkeeper titles only. Drops Director of Finance, Financial Analyst, office managers, and owners."""
    title = clean_title(c.get("title") or "")
    url = c.get("resume_url") or ""
    if not url.startswith("https://100xrecruiting.com/") or not title or len(title) > 48:
        return False
    if CARD_AT_RE.search(title) or not BOOKKEEP_RE.search(title) or CARD_EXCLUDE_RE.search(title):
        return False
    if extra and not extra.search(title):
        return False
    return True


def _filter_self_check() -> None:
    samples = (
        ("Director of Finance", False), ("Financial Analyst", False),
        ("Bookkeeper / Office Manager", False), ("Owner / Bookkeeper", False),
        ("Owner / Bookkeeper And Accountant", False), ("Admin Asst/Bookkeeper", False),
        ("Founder Full Charge Bookkeeper", False), ("Bookkeeper", True),
        ("Full Charge Bookkeeper", True), ("Bookkeeper / Accountant", True),
    )
    for title, ok in samples:
        got = usable_card({"title": title, "resume_url": "https://100xrecruiting.com/x"})
        if bool(got) != ok:
            raise SystemExit(f"card filter self-check failed for {title!r}")


def card_city(location: str) -> str:
    return (location or "").split(",")[0].strip().lower()


def clean_loc(location: str) -> str:
    parts = []
    for part in (location or "").split(",")[:2]:
        part = part.strip()
        if not part:
            continue
        if re.fullmatch(r"[A-Za-z]{2}", part):
            parts.append(part.upper())
        elif part.islower():
            parts.append(part.title())
        else:
            parts.append(part)
    return ", ".join(parts)


SKILL_OK = re.compile(
    r"bookkeep|account|payroll|reconcil|audit|\btax\b|invoice|payable|receivable|ledger|billing|"
    r"quickbooks|\bqbo\b|excel|\bword\b|outlook|powerpoint|\boffice\b|sheets|quickbook|"
    r"\bsap\b|oracle|netsuite|dynamics|xero|freshbooks|\bsage\b|peachtree|\badp\b|paychex|gusto|"
    r"intacct|blackline|workday|expensify|concur|yardi|appfolio|buildium|\bsql\b|software|"
    r"spreadsheet|\bgaap\b|journal|general ledger|\bgl\b|\bap\b|\bar\b|fixed asset|bank rec|"
    r"\berp\b|microsoft",
    re.I,
)


def chip_ok(value: str) -> bool:
    text = str(value or "").strip()
    if not text or len(text) > 28 or re.search(r"[$]|rate|per hour|\bfee\b", text, re.I):
        return False
    return bool(SKILL_OK.search(text))


def years_bits(c: dict, long: bool) -> str:
    try:
        n = float(c.get("years") or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    num = str(int(n)) if n == int(n) else str(n)
    return f"{num} yrs experience" if long else f"{num} yrs"


def catchment_for(page: dict) -> tuple[str, ...] | None:
    if page["kind"] == "city":
        return CITY_CATCHMENT.get(page["path"])
    if page["kind"] == "area":
        return AREA_CATCHMENT.get(page["path"])
    if page["path"] == ATLANTA:
        return ATLANTA_CATCHMENT
    return None


def queries_for(page: dict) -> list[str]:
    if page.get("profiles"):
        return [q.strip() for q in page["profiles"].split("|") if q.strip()]
    if page["kind"] in ("home", "role", "city", "area") or page["path"] in (ROLES_HUB, ATLANTA):
        return DEFAULT_PROFILE_QUERIES.split("|")
    return []


def extra_title_re(page: dict) -> re.Pattern | None:
    if page["path"] == "/roles/full-charge-bookkeeper/":
        return FULL_CHARGE_RE
    return None


def fetch_query(q: str) -> list[dict]:
    rows: list[dict] = []
    for page in range(1, 12):
        url = FEED_API + "?" + urllib.parse.urlencode({"q": q, "keywords": q, "page": page, "metro": "atlanta", "af": "1"})
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = None
        for _ in range(4):
            try:
                with urllib.request.urlopen(req, timeout=40) as resp:
                    data = json.loads(resp.read().decode())
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 502, 503) and _ < 3:
                    time.sleep(1.5 * (_ + 1))
                    continue
                print(f"  feed warning: {q} page {page}: {exc}")
                return rows
            except Exception as exc:
                print(f"  feed warning: {q} page {page}: {exc}")
                return rows
            if data.get("warming") and not data.get("results"):
                time.sleep(2)
                continue
            break
        batch = (data or {}).get("results") or []
        rows.extend(batch)
        if not batch or page >= int((data or {}).get("pages") or 1):
            break
    return rows


def resume_resolves(url: str) -> bool:
    """GET the résumé link and follow redirects. Keep a 200 that is a real profile, not a login or a not-found page."""
    if not url.startswith("https://100xrecruiting.com/"):
        return False
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                final = resp.geturl()
                code = getattr(resp, "status", 200)
                body = resp.read(200000).decode("utf-8", "replace")
            path = urllib.parse.urlparse(final).path
            if code != 200 or path.startswith("/login") or "profile not found" in body.lower():
                return False
            return True
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503) and attempt < 4:
                time.sleep(1.5 * (attempt + 1))
                continue
            return False
        except Exception:
            if attempt < 2:
                time.sleep(1)
                continue
            return False
    return False


def live_resume_urls(rows: list[dict]) -> set[str]:
    urls = []
    seen = set()
    for c in rows:
        url = c.get("resume_url") or ""
        if url in seen or not usable_card(c):
            continue
        seen.add(url)
        urls.append(url)
    found: set[str] = set()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for url, ok in pool.map(lambda u: (u, resume_resolves(u)), urls):
            if ok:
                found.add(url)
    print(f"  résumé links: {len(found)} live, {len(urls) - len(found)} dead, {len(urls)} checked")
    return found


def select_cards(rows: list[dict], page: dict, live: set[str]) -> list[dict]:
    extra = extra_title_re(page)
    towns = catchment_for(page)
    home = (page.get("city") or "").lower()
    seen, passed = set(), []
    for c in rows:
        key = c.get("id") or c.get("resume_url")
        url = c.get("resume_url") or ""
        if key in seen or url not in live or not usable_card(c, extra):
            continue
        if towns is not None and card_city(c.get("location") or "") not in towns:
            continue
        seen.add(key)
        passed.append(c)
    passed.sort(key=lambda c: (0 if home and card_city(c.get("location") or "") == home else 1, clean_title(c.get("title") or "")))
    return passed


def profile_queries(page: dict) -> str:
    return "|".join(queries_for(page)) or DEFAULT_PROFILE_QUERIES


def had_js_cards(page: dict) -> bool:
    return page["kind"] in ("home", "role") or page["path"] == ROLES_HUB


def wants_cards(page: dict) -> bool:
    return had_js_cards(page) or page["kind"] in ("city", "area") or page["path"] == ATLANTA


def supply_sentence(page: dict, n: int) -> str:
    # No "updated" date. A Render static site does not rebuild on a schedule from this repo.
    if page["kind"] == "city":
        where = f"within commute of {page['city']}"
    elif page["kind"] == "area":
        where = f"within commute of {page['crumb']}"
    elif page["path"] == ATLANTA:
        where = "within commute of Atlanta"
    elif page["path"] == "/roles/full-charge-bookkeeper/":
        return f"{n} full-charge bookkeepers in metro Atlanta in our database."
    else:
        where = "in metro Atlanta"
    noun = "bookkeeper" if n == 1 else "bookkeepers"
    return f"{n} {noun} {where} in our database."


def card_html(c: dict) -> str:
    title = clean_title(c.get("title") or "")
    chips = []
    for raw in (c.get("systems") or []) + (c.get("skills") or []):
        if len(chips) >= 4:
            break
        if chip_ok(raw) and raw not in chips:
            chips.append(str(raw).strip())
    bits = [clean_loc(c.get("location") or ""), years_bits(c, True)]
    meta = " &middot; ".join(html.escape(b) for b in bits if b)
    chip_html = "".join(f'<span class="chip">{html.escape(s)}</span>' for s in chips)
    return (
        f'<a class="profile" href="{html.escape(c["resume_url"])}" target="_blank" rel="noopener nofollow">'
        '<img class="card-logo" src="/images/logo.svg" alt="" width="210" height="28">'
        '<span class="profile-kicker">Profile</span>'
        f'<strong class="profile-title">{html.escape(title)}</strong>'
        + (f'<span class="profile-meta">{meta}</span>' if meta else "")
        + (f'<span class="chips">{chip_html}</span>' if chip_html else "")
        + '<span class="profile-cta">View resume &rarr;</span></a>'
    )


def tick_html(c: dict, hide: bool) -> str:
    bits = [clean_loc(c.get("location") or ""), years_bits(c, False)]
    meta = " &middot; ".join(html.escape(b) for b in bits if b)
    hidden = ' tabindex="-1" aria-hidden="true"' if hide else ""
    return (
        f'<a class="tick" href="{html.escape(c["resume_url"])}" target="_blank" rel="noopener nofollow"{hidden}>'
        '<span class="tick-dot" aria-hidden="true"></span>'
        f'<strong>{html.escape(clean_title(c.get("title") or ""))}</strong>'
        + (f"<span>{meta}</span>" if meta else "") + "</a>"
    )


def profiles_heading(page: dict) -> str:
    if page.get("profiles_heading"):
        return page["profiles_heading"]
    if page["kind"] == "city":
        return f"Bookkeepers within commute of {page['city']}"
    if page["kind"] == "area":
        return f"Bookkeepers within commute of {page['crumb']}"
    if page["path"] == ATLANTA:
        return "Bookkeepers within commute of Atlanta"
    return "Bookkeepers in our metro Atlanta database"


def profiles_html(page: dict, cards: list[dict]) -> str:
    """Server-rendered bookkeeper cards, plus a JS refresh. No empty shell when a new page has fewer than 3."""
    if not wants_cards(page):
        return ""
    show = len(cards) >= CARD_MIN
    if not show and not had_js_cards(page):
        return ""
    queries = html.escape(profile_queries(page))
    towns = catchment_for(page)
    cities = f' data-cities="{"|".join(towns)}"' if towns else ""
    must = ' data-title-must="full.?charge"' if extra_title_re(page) else ""
    hidden = "" if show else " hidden"
    shown = cards[:CARD_MAX]
    track = "".join(card_html(c) for c in shown)
    supply = f'<p class="profiles-supply">{html.escape(supply_sentence(page, len(cards)))}</p>' if show else ""
    return f"""    <section class="profiles" data-queries="{queries}"{cities}{must} aria-labelledby="profiles-h"{hidden}>
      <div class="wrap profiles-head">
        <div><h2 id="profiles-h">{html.escape(profiles_heading(page))}</h2>
        <p>Real, profiles from Staff Financial Group's metro Atlanta candidate database. No names, employers, or schools. Click a card to see the resume.</p>
        {supply}</div>
        <div class="profiles-ctrl"><button type="button" class="pbtn" data-dir="-1" aria-label="Previous profiles">&#8249;</button><button type="button" class="pbtn" data-dir="1" aria-label="Next profiles">&#8250;</button></div>
      </div>
      <div class="profiles-track" tabindex="0" aria-label="Candidate profiles">{track}</div>
      <p class="wrap profiles-foot"><a href="{TEMPS_URL}">Browse all available talent at Staff Financial Group</a></p>
    </section>"""


def ticker_html(page: dict, cards: list[dict]) -> str:
    """Bookkeeper-only strip. Server-rendered when the snapshot has 3 or more, otherwise the JS fallback stays hidden."""
    if page["kind"] not in ("home", "role") and page["path"] != ROLES_HUB:
        return ""
    show = len(cards) >= CARD_MIN
    hidden = "" if show else " hidden"
    shown = cards[:TICKER_MAX]
    once = "".join(tick_html(c, False) for c in shown)
    copy = "".join(tick_html(c, True) for c in shown)
    rail = f'<div class="ticker-set">{once}</div><div class="ticker-set" aria-hidden="true">{copy}</div>' if show else ""
    seconds = max(40, len(shown) * 5)
    style = f' style="--ticker-time: {seconds}s"' if show else ""
    return f"""    <section class="ticker" data-queries="{html.escape(TICKER_QUERIES)}" aria-label="Bookkeeper profiles available in metro Atlanta"{hidden}>
      <div class="ticker-label"><a href="{TEMPS_URL}">Available now<span> in metro Atlanta</span></a></div>
      <div class="ticker-window"><div class="ticker-rail"{style}>{rail}</div></div>
    </section>"""


def load_card_snapshots(pages: list[dict]) -> tuple[dict[str, list[dict]], list[dict], list[str]]:
    _filter_self_check()
    needed = set(DEFAULT_PROFILE_QUERIES.split("|"))
    for page in pages:
        needed.update(queries_for(page))
    feed = {q: fetch_query(q) for q in sorted(needed)}
    every = [c for rows in feed.values() for c in rows]
    live = live_resume_urls(every)
    metro_rows = []
    for q in DEFAULT_PROFILE_QUERIES.split("|"):
        metro_rows.extend(feed.get(q, []))
    metro = select_cards(metro_rows, {"path": "/", "kind": "home"}, live)
    by_path: dict[str, list[dict]] = {}
    report: list[str] = []
    for page in pages:
        if not wants_cards(page):
            by_path[page["path"]] = []
            continue
        rows = []
        for q in queries_for(page):
            rows.extend(feed.get(q, []))
        cards = select_cards(rows, page, live)
        by_path[page["path"]] = cards
        if len(cards) >= CARD_MIN:
            report.append(f"  cards {page['path']}: {len(cards)} match, {min(len(cards), CARD_MAX)} in the HTML")
        elif had_js_cards(page):
            report.append(f"  cards {page['path']}: snapshot {len(cards)} (under 3), JS fallback kept")
        else:
            report.append(f"  cards {page['path']}: snapshot {len(cards)} (under 3), section omitted")
    report.insert(0, f"  ticker: {len(metro)} metro bookkeepers")
    return by_path, metro, report


def faq_html(faqs: list[tuple[str, str]]) -> str:
    if not faqs:
        return ""
    items = "".join(f"<details><summary>{html.escape(q)}</summary>{md(a)}</details>" for q, a in faqs)
    return f'<section class="faq" aria-labelledby="faq-h"><h2 id="faq-h">Frequently asked questions</h2>{items}</section>'


def link_groups(page: dict, pages: list[dict]) -> list[tuple[str, list[str], bool]]:
    """Internal-link plan by page kind: (heading, paths, as_cards). check.py verifies the required links."""
    paths = lambda k: [p["path"] for p in of_kind(pages, k)]  # noqa: E731
    services, roles, inds, areas = paths("service"), paths("role"), paths("industry"), paths("area")
    me, kind = page["path"], page["kind"]
    others = lambda xs: [x for x in xs if x != me]  # noqa: E731
    if kind == "home":
        return [("Bookkeeper role guides", roles, True), ("Bookkeeping by industry", inds, True),
                ("Hiring in metro Atlanta", areas, True), ("More", [ROLES_HUB, IND_HUB, ATLANTA, SALARY, FAQ, JOBS_PAGE], False)]
    if kind == "service":
        return [("Bookkeeper roles that fit this hire type", page["roles"], True),
                ("Other ways to hire a bookkeeper", others(services), True), ("More", [ATLANTA, SALARY, IND_HUB, FAQ], False)]
    if kind == "role":
        return [("Best ways to hire for this role", page["services"], True),
                ("Other bookkeeper roles", others(roles), True), ("More", [ROLES_HUB, ATLANTA, SALARY, IND_HUB, FAQ], False)]
    if kind == "hub" and me == ROLES_HUB:
        return [("Role guides", roles, True), ("Ways to hire a bookkeeper", services, True),
                ("More", [IND_HUB, ATLANTA, SALARY, FAQ], False)]
    if kind == "hub":
        return [("Industry guides", inds, True), ("Ways to hire a bookkeeper", services, True),
                ("More", [ROLES_HUB, ATLANTA, SALARY, FAQ], False)]
    cities = paths("city")
    if kind == "city":
        more = [x for x in [page.get("area"), ATLANTA, SALARY, IND_HUB, FAQ] if x]
        return [(f"Nearby cities", split_list(page.get("nearby", "")), True),
                (f"Ways to hire a bookkeeper in {page['city']}", services, True),
                ("Bookkeeper roles", roles, False), ("More", list(dict.fromkeys(more)), False)]
    if kind == "local":
        return [("Metro Atlanta areas", areas, True), ("Metro Atlanta cities", cities, True), ("Ways to hire a bookkeeper in Atlanta", services, True),
                ("Bookkeeper roles we fill in Atlanta", roles, True), ("More", [SALARY, IND_HUB, FAQ], False)]
    if kind == "area":
        return [("Cities in this area", [p["path"] for p in of_kind(pages, "city") if p.get("area") == me], True),
                ("Other metro Atlanta areas", others(areas), True), ("Ways to hire a bookkeeper", services, True),
                ("Bookkeeper roles", roles, False), ("More", [ATLANTA, SALARY, IND_HUB, FAQ], False)]
    if kind == "industry":
        return [("Roles this industry hires most", page["roles"], True), ("Ways to hire", page["services"], True),
                ("Other industry guides", others(inds), False), ("Hire a bookkeeper near you in metro Atlanta", cities, False),
                ("More", [IND_HUB, ATLANTA, SALARY, FAQ], False)]
    if kind == "salary":
        return [("Hire for these roles", roles, True), ("Ways to hire a bookkeeper", services, True),
                ("More", [ATLANTA, IND_HUB, FAQ], False)]
    if kind == "faq":
        return [("Ways to hire a bookkeeper", services, True), ("Bookkeeper role guides", roles, True),
                ("Industry guides", inds, False), ("More", [ROLES_HUB, ATLANTA, SALARY], False)]
    return [("What employers look for, by role", [ROLES_HUB] + roles, False), ("Pay data", [SALARY], False)]


def related_html(page: dict, pages: list[dict], by_path: dict[str, dict]) -> str:
    out = []
    for heading, paths, as_cards in link_groups(page, pages):
        for p in paths:
            if p not in by_path:
                raise SystemExit(f"{page['path']}: linked page {p} does not exist")
        if as_cards:
            cards = "".join(
                f'<a class="card card-link" href="{p}"><span class="card-kicker">{html.escape(by_path[p]["kicker"])}</span>'
                f'<strong>{html.escape(by_path[p]["anchor"])}</strong><span>{html.escape(by_path[p]["description"])}</span></a>'
                for p in paths)
            out.append(f'<h2>{html.escape(heading)}</h2><div class="cards">{cards}</div>')
        else:
            pills = "".join(f'<a class="pill" href="{p}">{html.escape(by_path[p]["anchor"])}</a>' for p in paths)
            out.append(f'<h2 class="h-small">{html.escape(heading)}</h2><div class="pills">{pills}</div>')
    return f'<section class="related" aria-label="Related pages">{"".join(out)}</section>'


def form_html() -> str:
    if not TURNSTILE_SITEKEY:
        return (
            '<div class="lead-fallback"><p>Call us or use the form soon.</p>'
            f'<p><a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a></p></div>'
        )
    options = ("Temp", "Contract", "Temp-to-Hire", "Direct Hire", "Payrolling", "Not sure yet")
    opts = "".join(f"<option>{html.escape(o)}</option>" for o in options)
    return f"""<form class="lead-form" id="get-started-form" data-human-check data-form="talent-request" data-turnstile-sitekey="{html.escape(TURNSTILE_SITEKEY)}" method="post">
<p class="form-note">Tell us the job. There is no commitment. If this form does not send, call <a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a>.</p>
<noscript><p>This form sends with JavaScript. Call <a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a>.</p></noscript>
<input class="hp" type="text" name="hp_website" tabindex="-1" autocomplete="off" aria-hidden="true">
<input type="hidden" name="source" value="getbookkeepers">
<div class="form-row">
<label>First name *<input name="first_name" required autocomplete="given-name"></label>
<label>Last name *<input name="last_name" required autocomplete="family-name"></label>
</div>
<div class="form-row">
<label>Work email *<input type="email" name="email" required autocomplete="email"></label>
<label>Phone<input type="tel" name="phone" autocomplete="tel"></label>
</div>
<div class="form-row">
<label>Company *<input name="company" required autocomplete="organization"></label>
<label>Your title<input name="your_title" autocomplete="organization-title"></label>
</div>
<div class="form-row">
<label>Role *<input name="role_title" required value="Bookkeeper"></label>
<label>Hire type *<select name="hire_type" required><option value="" selected>Select</option>{opts}</select></label>
</div>
<div class="form-row">
<label>Location *<input name="location" required placeholder="Atlanta, GA"></label>
<label>Timeline<select name="timeline"><option value="" selected>Select</option><option>As soon as you can</option><option>1 month</option><option>1 to 3 months</option><option>Planning ahead, 3 or more months</option></select></label>
</div>
<label>Anything else<textarea name="notes" rows="4"></textarea></label>
<button class="btn btn-cta btn-lg" type="submit">Get Started</button>
<p class="alert-success" role="status" hidden>Request received. We will be in touch.</p>
<p class="form-error" role="alert" hidden>The form did not send. Call {PHONES[0]} or {PHONES[1]}.</p>
</form>"""


def aside_html(page: dict) -> str:
    if page["path"] == GET_STARTED_URL:
        return f"""<aside class="side"><div class="side-card"><h2>Prefer to talk?</h2>
<p><a href="tel:+14042500790">{PHONES[0]}</a><br><a href="tel:+16787775627">{PHONES[1]}</a></p>
<p>Temp, Contract, Temp-to-Hire, Direct Hire, or Payrolling.</p></div></aside>"""
    if page.get("cta_url"):
        return f"""<aside class="side"><div class="side-card"><h2>Find your next job</h2>
<p>{html.escape(page.get('cta_note', ''))}</p>{cta_button(page['cta_label'], page['cta_url'])}</div></aside>"""
    return f"""<aside class="side"><div class="side-card"><p class="side-eyebrow">For hiring managers</p><h2>Start a bookkeeper search</h2>
<ul><li>Shortlist in 48 to 72 hours</li><li>A screening questionnaire built with you</li><li>Temp, Contract, Temp-to-Hire, Direct Hire, or Payrolling</li></ul>
{cta_button(url=started_url(page))}<p class="side-phone">Prefer to talk? <a href="tel:+14042500790">{PHONES[0]}</a> or <a href="tel:+16787775627">{PHONES[1]}</a></p></div></aside>"""


def cta_band(page: dict) -> str:
    if page.get("cta_url") or page["path"] == GET_STARTED_URL:
        return ""
    return f"""    <section class="cta-band">
      <div class="wrap cta-inner">
        <div><p class="eyebrow eyebrow-dark"><span class="dot"></span>Ready to hire?</p><h2>Tell us about your bookkeeping job</h2><p>Send it through the Get Started form. Staff Financial Group follows up, builds a screening questionnaire with you, and sends a shortlist in 48 to 72 hours.</p></div>
        {cta_button(url=started_url(page), extra=' btn-lg btn-light')}
      </div>
    </section>"""


# ---------- schema ----------

def schema_for(page: dict, pages: list[dict]) -> list[dict]:
    url = SITE_URL + page["path"]
    graph: list[dict] = [
        AGENCY,
        {"@type": "WebSite", "@id": f"{SITE_URL}/#website", "url": f"{SITE_URL}/", "name": SITE_NAME,
         "publisher": AGENCY_REF, "brand": {"@type": "Brand", "name": "GetBookkeepers"}, "inLanguage": "en-US"},
    ]
    web_type = ["WebPage", "CollectionPage"] if page["kind"] in ("hub", "local") else "WebPage"
    web = {"@type": web_type, "@id": f"{url}#webpage",
           "url": url, "name": page["title"], "description": page["description"],
           "isPartOf": {"@id": f"{SITE_URL}/#website"}, "about": AGENCY_REF, "inLanguage": "en-US",
           "primaryImageOfPage": f"{SITE_URL}/images/{page['og_image']}", "dateModified": page["date"].isoformat(),
           "breadcrumb": {"@id": f"{url}#breadcrumb"}}
    graph.append({"@type": "BreadcrumbList", "@id": f"{url}#breadcrumb", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE_URL + h} for i, (h, n) in enumerate(crumb_trail(page), 1)]})
    if page["path"] == "/":
        graph.append({
            "@type": "VideoObject",
            "@id": f"{SITE_URL}/#promo-video",
            "name": VIDEO_NAME,
            "description": VIDEO_DESC,
            "thumbnailUrl": SITE_URL + VIDEO_POSTER,
            "contentUrl": SITE_URL + VIDEO_MP4,
            "uploadDate": "2026-11-28",
            "duration": "PT29S",
        })
    part_kind = {ROLES_HUB: "role", IND_HUB: "industry", ATLANTA: "area"}.get(page["path"])
    if part_kind:
        parts = of_kind(pages, part_kind) + (of_kind(pages, "city") if part_kind == "area" else [])
        web["hasPart"] = [{"@type": "Article", "headline": p["h1"], "url": SITE_URL + p["path"]} for p in parts]
    graph.append(web)
    if page["kind"] in ARTICLE_KINDS:
        graph.append({"@type": "Article", "@id": f"{url}#article", "headline": page["h1"], "description": page["description"],
                      "datePublished": page["date"].isoformat(), "dateModified": page["date"].isoformat(),
                      "image": f"{SITE_URL}/images/{page['og_image']}", "author": AGENCY_REF,
                      "publisher": AGENCY_REF, "mainEntityOfPage": {"@id": f"{url}#webpage"},
                      "inLanguage": "en-US"})
    service = {"@type": "Service", "@id": f"{url}#service", "name": page.get("h1") or page["title"],
               "serviceType": page.get("service_type") or "Bookkeeper staffing",
               "description": page["description"], "provider": AGENCY_REF, "url": url,
               "audience": {"@type": "BusinessAudience", "audienceType": "Employers hiring bookkeepers"}}
    if page["kind"] == "city":
        service["areaServed"] = [{"@type": "City", "name": f"{page['city']}, Georgia"},
                                 {"@type": "AdministrativeArea", "name": f"{page['county']}, Georgia"}]
        service["hasOfferCatalog"] = {"@type": "OfferCatalog", "name": "Ways to hire", "itemListElement": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "name": n}}
            for n in ("Temp", "Contract", "Temp-to-Hire", "Direct Hire", "Payrolling")]}
    elif page.get("area_served"):
        service["areaServed"] = [{"@type": "Place", "name": a} for a in split_list(page["area_served"])]
    else:
        service["areaServed"] = DEFAULT_AREA
    graph.append(service)
    if page["faqs"]:
        graph.append({"@type": "FAQPage", "@id": f"{url}#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in page["faqs"]]})
    return graph


# ---------- checks and output ----------

def check_copy(path: str, page_html: str) -> list[str]:
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page_html, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    meta = html.unescape(" ".join(re.findall(r'content="([^"]*)"', page_html)))
    problems = []
    for pattern, why in BANNED:
        for m in re.finditer(pattern, text + " " + meta, flags=re.I):
            ctx = (text + " " + meta)[max(0, m.start() - 30): m.end() + 30].replace("\n", " ")
            problems.append(f"{path}: {why}: ...{ctx}...")
    return problems


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_static() -> None:
    for src in STATIC_DIR.rglob("*"):
        if src.is_dir():
            continue
        dest = DIST_DIR / src.relative_to(STATIC_DIR)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".b64":
            dest.with_suffix("").write_bytes(base64.b64decode(src.read_text()))
        else:
            shutil.copy2(src, dest)


def llms_txt(pages: list[dict]) -> str:
    lines = [f"# {SITE_NAME}", "",
             "> GetBookkeepers (getbookkeepers.com) helps businesses hire bookkeepers through Temp, Contract, Temp-to-Hire, "
             "Direct Hire, and Payrolling. It is a service of Staff Financial Group. "
             f"{PROOF}", "",
             "## Key facts",
             f"- Start a search: Get Started form at {SITE_URL}{GET_STARTED_URL}",
             f"- Phone: {PHONES[0]} or {PHONES[1]}",
             "- Shortlist timing: a shortlist 48 to 72 hours after the hiring request",
             "- Screening: a questionnaire built with the employer for each job; answers come with every resume",
             "- Video intros: every candidate is invited to record an optional video intro",
             "- Direct Hire placements carry Staff Financial Group's replacement guarantee",
             "- Temp, Contract, and Payrolling: Staff Financial Group is the Employer of Record (weekly payroll, tax withholdings, workers comp, W-2) and sends one invoice",
             f"- Salary data: Staff Financial Group 2026 Salary Guide, {SALARY_GUIDE_URL}",
             f"- Main site: {SF_URL}", f"- Bookkeeping job seekers: 100X Jobs at {JOBS_URL}"]
    sections = [("Ways to hire", "service"), ("Role guides", "role"), ("Industry guides", "industry"),
                ("Metro Atlanta", "local"), ("Metro Atlanta areas", "area"), ("Metro Atlanta cities", "city")]
    listed = set()
    for title, kind in sections:
        lines += ["", f"## {title}"]
        for p in of_kind(pages, kind):
            lines.append(f"- [{p['h1']}]({SITE_URL}{p['path']}): {p['description']}")
            listed.add(p["path"])
    lines += ["", "## Other pages"]
    for p in sorted(pages, key=lambda p: p["path"]):
        if p["path"] not in listed:
            lines.append(f"- [{p['h1']}]({SITE_URL}{p['path']}): {p['description']}")
    return "\n".join(lines) + "\n"


def build() -> int:
    pages = load_pages()
    by_path = {p["path"]: p for p in pages}
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir()
    copy_static()
    by_cards, metro_cards, card_report = load_card_snapshots(pages)
    problems: list[str] = []
    for page in pages:
        body_html = md(page["body"])
        profiles = profiles_html(page, by_cards.get(page["path"], []))
        ticker = ticker_html(page, metro_cards)
        form = form_html() if page["path"] == GET_STARTED_URL else ""
        video = promo_video_html(page)
        search = candidates_shell() if page["path"] == "/candidates/" else ""
        content = (ticker + "\n" + hero(page) + "\n" + video + "\n" + search + "\n" + profiles
                   + f'\n    <div class="wrap content-grid"><article class="prose">{body_html}{form}{faq_html(page["faqs"])}</article>{aside_html(page)}</div>\n'
                   + f'    <div class="wrap">{related_html(page, pages, by_path)}</div>\n' + cta_band(page))
        scripts = f'\n  <script>window.GB_CANDIDATE_SEARCH_URL={json.dumps(CANDIDATE_SEARCH_URL)};</script>'
        scripts += '\n  <script src="/js/profiles.js" defer></script>' if profiles else ""
        if ticker:
            scripts += '\n  <script src="/js/ticker.js" defer></script>'
        if page["path"] == "/candidates/":
            if TURNSTILE_SITEKEY:
                scripts += '\n  <script src="/js/human-check.js" defer></script>'
            scripts += '\n  <script src="/js/candidates.js" defer></script>'
        if TURNSTILE_SITEKEY and form:
            scripts += '\n  <script src="/js/human-check.js" defer></script>\n  <script src="/js/get-started.js" defer></script>'
        out = page_shell(page, content, schema_for(page, pages), pages, scripts)
        problems += check_copy(page["path"], out)
        write(DIST_DIR / page["path"].lstrip("/") / "index.html", out)
    if problems:
        raise SystemExit("Copy rule violations:\n" + "\n".join(problems))
    nf = {"path": "/404/", "title": "Page not found | GetBookkeepers", "description": "This page does not exist.",
          "og_image": "og-default.png", "kind": "page"}
    write(DIST_DIR / "404.html", page_shell(
        nf, '<section class="hero"><div class="wrap"><h1>Page not found</h1><p class="lede">Try the <a href="/">home page</a> or the <a href="/faq/">FAQ</a>.</p></div></section>',
        [AGENCY], pages).replace('content="index, follow"', 'content="noindex"').replace(f'  <link rel="canonical" href="{SITE_URL}/404/">\n', ""))
    write(DIST_DIR / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    write(DIST_DIR / "llms.txt", llms_txt(pages))
    urls = "\n".join(f"  <url><loc>{SITE_URL}{p['path']}</loc><lastmod>{p['date'].isoformat()}</lastmod></url>"
                     for p in sorted(pages, key=lambda p: (p["path"] != "/", p["path"])))
    write(DIST_DIR / "sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{urls}\n</urlset>\n")
    print("Candidate cards:")
    print("\n".join(card_report))
    print(f"Built {len(pages)} pages into {DIST_DIR}")
    for p in sorted(pages, key=lambda p: p["path"]):
        print(f"  {p['path']:46} {p['title']}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(build())
    except Exception as exc:
        print(f"Build failed: {exc}", file=sys.stderr)
        sys.exit(1)
