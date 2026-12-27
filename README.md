# GetBookkeepers

Static lead site for [getbookkeepers.com](https://www.getbookkeepers.com), a Staff Financial Group service that helps businesses hire bookkeepers (Temp, Contract, Temp-to-Hire, Direct Hire, Payrolling). Every "Get Started" button goes to `/get-started/` on this site. The form posts to the public inquiry API with `source=getbookkeepers`.

## Layout

- `pages/**/*.md`: one file per page. Front matter sets the title, description, h1, lede, path, image, and related links. A `## Frequently asked questions` section with `### Question` headings becomes FAQ markup and FAQPage schema.
- `static/`: CSS, SVG art, and binary images and the homepage promo video stored as `.b64` (decoded at build time). The homepage plays `/media/getbookkeepers-promo.mp4` in the hero band.
- `build.py`: renders `dist/` with canonical URLs, OG/Twitter tags, JSON-LD (EmploymentAgency referenced at `https://www.stafffinancial.com/#organization`, WebSite, WebPage, BreadcrumbList, Service, FAQPage), server-rendered bookkeeper cards, `robots.txt`, `sitemap.xml`, `llms.txt`, and `404.html`. It fails if the copy breaks a rule (dashes, "permanent", "project", "free", "since 2005", and so on).
- `scripts/make_art.py`: regenerates the logo, favicons, page illustrations, and per-page OG images (needs Pillow). Run it after adding a page.
- `scripts/check.py`: link crawl, one H1 per page, unique titles and descriptions, JSON-LD parsing, canonicals, orphan pages, internal-link rules by page kind (cities link to their area, nearby cities, services, and the Atlanta hub), description length, the job seeker CTA, and the pricing guard. Add `--external` to check outside links and the live 100X profile feed.
- `static/js/profiles.js` and `static/js/ticker.js`: the profile carousel and the auto-scrolling profile strip, both loaded live from the public 100X candidate feed and hidden if fewer than 3 profiles load.
- `serve.py`: local server for `dist/`. `/` returns 200. `/index.html` returns a 301 to `/` and keeps any query string.
- `scripts/test_seo.py`: checks the homepage title, h1, `/` 200, and `/index.html` 301.
- `render.yaml`: Render static site (build `pip install -r requirements.txt && python build.py`, publish `dist`) with getbookkeepers.com and www.getbookkeepers.com. Render skips a redirect when a file already exists at that path, and the homepage file is `index.html`, so `/index.html` needs `serve.py` (or another host rule) to 301.

## Build and preview

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pillow
.venv/bin/python build.py
.venv/bin/python scripts/check.py --external
.venv/bin/python scripts/test_seo.py
.venv/bin/python serve.py
```

## Before launch

- No bill rates, fees, or pricing anywhere on the site (salary data from the 2026 Salary Guide is fine). `scripts/check.py` fails the build check if pricing appears.
- Set `GA_ID` in `build.py` to the GA4 measurement ID for getbookkeepers.com. Clicks on Get Started then send a `generate_lead` event.
