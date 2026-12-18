#!/usr/bin/env python3
"""
საიტის დამატებითი გვერდების აწყობა index.html-იდან.

გაშვება (index.html-ის ყოველი ცვლილების შემდეგ):
    python3 build.py

ქმნის:
    en/index.html                       — ინგლისური ვერსია (ტექსტები index.html-ის I18N.en-იდან)
    projects/<slug>/index.html          — პროექტის გვერდი ქართულად
    en/projects/<slug>/index.html       — პროექტის გვერდი ინგლისურად
    sitemap.xml                         — ყველა გვერდი, hreflang-ით
"""
import datetime
import html
import json
import os
import re

SITE = "https://lasha-metreveli.github.io"
ROOT = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today().isoformat()

src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()


def write(rel_path, text):
    path = os.path.join(ROOT, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("✓", rel_path)


def sub1(pattern, repl, text):
    """ზუსტად ერთი ჩანაცვლება — თუ ვერ იპოვა, აწყობა ჩერდება."""
    new, n = re.subn(pattern, lambda m: repl, text, count=1)
    if n != 1:
        raise SystemExit(f"ვერ ვიპოვე: {pattern}")
    return new


# ---------- თარგმანები index.html-იდან ----------
def read_i18n(lang):
    m = re.search(r"\n      " + lang + r": \{(.*?)\n      \}", src, re.S)
    pairs = re.findall(r'"([\w.]+)":\s*"((?:[^"\\]|\\.)*)"', m.group(1))
    return {k: json.loads('"' + v + '"') for k, v in pairs}


EN = read_i18n("en")


# ---------- 0. პროექტებისა და კონტაქტის ბლოკების წინასწარი აწყობა (SEO) ----------
# ბარათებს JavaScript ავსებს; აქ იგივე კოდი Node.js-ით ეშვება და შედეგი პირდაპირ HTML-ში ჩაიწერება,
# რომ საძიებო სისტემებმა და JavaScript-ის გარეშე ვიზიტორებმაც დაინახონ. Node.js თუ არ გაქვს, ეს ნაბიჯი გამოტოვდება.
def prerender(html_src, lang):
    import subprocess
    start = html_src.index("    const CONFIG = {")
    end = html_src.index("    /* ---------- ენა ---------- */")
    code = html_src[start:end]
    runner = (
        "const els={};const document={documentElement:{lang:%s},"
        "getElementById:id=>(els[id]=els[id]||{innerHTML:''})};"
        "const localStorage={getItem(){return null},setItem(){}};const window={};\n%s\n"
        "renderProjects();renderContact();"
        "process.stdout.write(JSON.stringify({projects:els['projects-grid'].innerHTML,contact:els['contact-links'].innerHTML}));"
    ) % (json.dumps(lang), code)
    try:
        out = subprocess.run(["node", "-e", runner], capture_output=True, text=True, check=True).stdout
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        print("⚠ prerender გამოტოვდა:", getattr(e, "stderr", e))
        return html_src
    data = json.loads(out)
    for name, inner in data.items():
        # ბარათები უკვე ჩანს — reveal ანიმაცია საჭირო არ არის
        inner = inner.replace(" reveal\"", "\"").strip()
        html_src = re.sub(r"<!-- PRERENDER:%s -->.*?<!-- /PRERENDER -->" % name,
                          lambda m: f"<!-- PRERENDER:{name} -->{inner}<!-- /PRERENDER -->", html_src, flags=re.S)
    return html_src


src = prerender(src, "ka")
# ProfilePage-ის განახლების თარიღი — ყოველი აწყობისას დღევანდელი
src = re.sub(r'"dateModified": "[^"]*"', f'"dateModified": "{TODAY}T12:00:00+04:00"', src, count=1)
open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(src)
print("✓ index.html (prerender)")


# ---------- 1. ინგლისური მთავარი გვერდი ----------
def build_en_home():
    s = src
    s = sub1(r'<html lang="ka"', '<html lang="en"', s)

    # data-i18n ელემენტების ტექსტი
    def text_repl(m):
        key = m.group(3)
        return m.group(1) + html.escape(EN.get(key, m.group(4)), quote=False) + m.group(5)

    s = re.sub(r'(<(\w+)\b[^>]*\bdata-i18n="([^"]+)"[^>]*>)([^<]*)(</\2>)', text_repl, s)

    # data-i18n-aria ატრიბუტები
    def aria_repl(m):
        tag = m.group(0)
        val = html.escape(EN.get(m.group(1), ""), quote=True)
        return re.sub(r'aria-label="[^"]*"', f'aria-label="{val}"', tag)

    s = re.sub(r'<[^>]*\bdata-i18n-aria="([^"]+)"[^>]*>', aria_repl, s)

    title = html.escape(EN["meta.title"], quote=True)
    desc = html.escape(EN["meta.desc"], quote=True)
    s = sub1(r"<title>[^<]*</title>", f"<title>{title}</title>", s)
    s = sub1(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{desc}">', s)
    s = sub1(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{title}">', s)
    s = sub1(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{desc}">', s)
    s = sub1(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{title}">', s)
    s = sub1(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{desc}">', s)
    s = sub1(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{SITE}/en/">', s)
    s = sub1(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{SITE}/en/">', s)
    s = sub1(r'<meta property="og:locale" content="ka_GE">', '<meta property="og:locale" content="en_US">', s)
    s = sub1(r'<meta property="og:locale:alternate" content="en_US">', '<meta property="og:locale:alternate" content="ka_GE">', s)
    s = sub1(
        r'<a class="icon-btn" id="lang-toggle" href="/en/" hreflang="en" aria-label="[^"]*">EN</a>',
        f'<a class="icon-btn" id="lang-toggle" href="/" hreflang="ka" aria-label="{html.escape(EN["aria.lang"], quote=True)}">ქა</a>',
        s,
    )
    s = prerender(s, "en")
    write("en/index.html", s)


# ---------- 2. პროექტების გვერდები ----------
PROJECTS = [
    {
        "slug": "medical-ge",
        "name": "medical.ge",
        "live": "https://medical-ge.netlify.app",
        "repo": "https://github.com/lasha-metreveli/final-project",
        "stack": ["Next.js 16", "React 19", "TypeScript", "PostgreSQL", "Prisma", "Better Auth",
                  "Formik", "Zod", "SCSS Modules", "Vitest", "Swagger / OpenAPI", "Netlify"],
        "ka": {
            "title": "medical.ge — ექიმთან ვიზიტის ონლაინ დაჯავშნა",
            "desc": "medical.ge — ლაშა მეტრეველის პროექტი: ექიმთან ვიზიტის დაჯავშნის პლატფორმა Next.js-ზე, React-ზე, TypeScript-სა და PostgreSQL-ზე.",
            "lead": "ვებ-აპლიკაცია, რომელიც ექიმთან ვიზიტის დაჯავშნას სატელეფონო ზარებისა და რიგების გარეშე შესაძლებელს ხდის. პაციენტი პოულობს ექიმს, ხედავს თავისუფალ დროს და თავად ჯავშნის ვიზიტს.",
            "sections": [
                ("როლები", [
                    "<b>პაციენტი</b> — ექიმის ძებნა, ვიზიტის დაჯავშნა და გაუქმება, დიაგნოზისა და დანიშნულების ნახვა.",
                    "<b>ექიმი</b> — სამუშაო საათებისა და განრიგის მართვა, დიაგნოზისა და დანიშნულების ჩაწერა.",
                    "<b>კლინიკა</b> — ექიმების მოთხოვნების დადასტურება, ექიმებისა და ვიზიტების მართვა.",
                    "<b>ადმინისტრატორი</b> — ახალი კლინიკების დამტკიცება და რედაქტირება.",
                ]),
                ("რა გავაკეთე", [
                    "REST API Next.js Route Handlers-ით და PostgreSQL ბაზა Prisma ORM-ით (CRUD ვიზიტებზე, ექიმებზე, კლინიკებსა და პროფილებზე).",
                    "ავტორიზაცია Better Auth-ით და როლების შემოწმება ყველა გვერდსა და API მოთხოვნაზე.",
                    "თავისუფალი დროის სლოტების გამოთვლა ექიმის განრიგიდან და ორმაგი ჯავშნისგან დაცვა სერვერზე.",
                    "ფორმები Formik-ით, ვალიდაცია Zod სქემებით — ბრაუზერშიც და API-შიც.",
                    "API დოკუმენტაცია OpenAPI-ით და Swagger UI-ით, ლოგიკის ტესტები Vitest-ით.",
                    "რესპონსიული დიზაინი SCSS მოდულებით, CSS Grid-ითა და Flexbox-ით.",
                ]),
            ],
        },
        "en": {
            "title": "medical.ge — Online Doctor Appointment Booking",
            "desc": "medical.ge by Lasha Metreveli: a doctor appointment booking platform built with Next.js, React, TypeScript and PostgreSQL.",
            "lead": "A web app that lets patients book a doctor's appointment without phone calls or queues. Patients find a doctor, see free time slots and book a visit themselves.",
            "sections": [
                ("Roles", [
                    "<b>Patient</b> — find a doctor, book and cancel visits, see diagnoses and prescriptions.",
                    "<b>Doctor</b> — manage working hours and schedule, record diagnoses and prescriptions.",
                    "<b>Clinic</b> — approve doctors' requests, manage doctors and appointments.",
                    "<b>Admin</b> — approve and edit new clinics.",
                ]),
                ("What I built", [
                    "A REST API with Next.js Route Handlers and a PostgreSQL database with Prisma ORM (CRUD for appointments, doctors, clinics and profiles).",
                    "Authentication with Better Auth and role checks on every page and API request.",
                    "Free time-slot calculation from the doctor's schedule, with server-side protection against double booking.",
                    "Forms with Formik and validation with Zod schemas, both in the browser and in the API.",
                    "API documentation with OpenAPI and Swagger UI; logic covered by Vitest tests.",
                    "Responsive design with SCSS modules, CSS Grid and Flexbox.",
                ]),
            ],
        },
    },
    {
        "slug": "skyresort",
        "name": "SkyResort",
        "live": "https://skyresort.skyresort.workers.dev",
        "repo": "https://github.com/lasha-metreveli/weather",
        "stack": ["Angular", "TypeScript", "RxJS", "ngx-translate", "Open-Meteo API",
                  "OpenWeatherMap API", "Leaflet", "OpenStreetMap", "Cloudflare Workers"],
        "ka": {
            "title": "SkyResort — ამინდი საქართველოს კურორტებზე",
            "desc": "SkyResort — ლაშა მეტრეველის პროექტი: საქართველოს მთისა და ზღვის კურორტების ამინდის საიტი Angular-სა და TypeScript-ზე.",
            "lead": "ამინდის საიტი საქართველოს მთისა და ზღვის კურორტებისთვის: 7-დღიანი პროგნოზი, თოვლი, წყლის ტემპერატურა და ტემპერატურის რუკა. ხელმისაწვდომია ქართულად, ინგლისურად და რუსულად.",
            "sections": [
                ("შესაძლებლობები", [
                    "კურორტების ბარათები და თითოეული კურორტის საათობრივი და 7-დღიანი პროგნოზი (Open-Meteo Forecast და Marine API).",
                    "ცოცხალი ძებნა მთელ მსოფლიოში: ქალაქები, სოფლები და კურორტები, საქართველოს ადგილები პირველ რიგში.",
                    "ნაპოვნი ადგილის გვერდი Wikipedia-ს აღწერით, ამჟამინდელი ამინდით, პროგნოზითა და რუკით.",
                    "ტემპერატურის რუკა Leaflet-ზე და OpenStreetMap-ზე.",
                ]),
                ("რა გავაკეთე", [
                    "Angular-ის აპლიკაცია მოდულური სტრუქტურით: core სერვისები, გვერდები და გაზიარებული კომპონენტები.",
                    "რამდენიმე API-ის (Open-Meteo, OpenWeatherMap, Photon, Wikipedia) მონაცემების გაერთიანება RxJS-ით.",
                    "სამენოვანი ინტერფეისი ngx-translate-ით.",
                    "გამოქვეყნება Cloudflare Workers-ზე.",
                ]),
            ],
        },
        "en": {
            "title": "SkyResort — Weather for Georgia's Resorts",
            "desc": "SkyResort by Lasha Metreveli: a weather site for Georgia's mountain and seaside resorts built with Angular and TypeScript.",
            "lead": "A weather site for Georgia's mountain and seaside resorts: 7-day forecast, snow, water temperature and a temperature map. Available in Georgian, English and Russian.",
            "sections": [
                ("Features", [
                    "Resort cards with hourly and 7-day forecasts for each resort (Open-Meteo Forecast and Marine APIs).",
                    "Live worldwide search for cities, villages and resorts, with Georgian places listed first.",
                    "A page for any searched place with a Wikipedia description, current weather, forecast and map.",
                    "A temperature map built on Leaflet and OpenStreetMap.",
                ]),
                ("What I built", [
                    "An Angular app with a modular structure: core services, routed pages and shared components.",
                    "Combining data from several APIs (Open-Meteo, OpenWeatherMap, Photon, Wikipedia) with RxJS.",
                    "A three-language interface with ngx-translate.",
                    "Deployment to Cloudflare Workers.",
                ]),
            ],
        },
    },
]

UI = {
    "ka": {"home": "მთავარი", "back": "← ყველა პროექტი", "stack": "ტექნოლოგიები",
           "live": "საიტის ნახვა", "code": "კოდი GitHub-ზე", "other": "EN", "theme": "თემის შეცვლა",
           "author": "ავტორი", "name": "ლაშა მეტრეველი", "locale": "ka_GE"},
    "en": {"home": "Home", "back": "← All projects", "stack": "Tech stack",
           "live": "Visit site", "code": "Code on GitHub", "other": "ქა", "theme": "Toggle theme",
           "author": "Author", "name": "Lasha Metreveli", "locale": "en_US"},
}

STYLE = re.search(r"<style>.*?</style>", src, re.S).group(0)
HEAD_COMMON = src[src.index("  <!-- Favicon"):src.index("  <style>")]  # favicon, fonts, theme script

PAGE_CSS = """
  <style>
    .case { padding: 120px 0 72px; }
    .case .container { max-width: 820px; }
    .case .crumbs { font-family: var(--font-mono); font-size: 13px; color: var(--faint); }
    .case .crumbs a { color: var(--muted); text-decoration: none; }
    .case .crumbs a:hover { color: var(--accent); }
    .case h1 { font-size: clamp(30px, 5vw, 46px); line-height: 1.12; letter-spacing: -.02em; margin: 18px 0 16px; }
    .case .lead { font-size: 18px; color: var(--muted); line-height: 1.7; }
    .case h2 { font-size: 22px; margin: 44px 0 14px; }
    .case ul.points { padding-left: 20px; display: grid; gap: 10px; color: var(--muted); line-height: 1.65; }
    .case ul.points b { color: var(--text); font-weight: 600; }
    .case .actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 28px; }
    .case .author { margin-top: 56px; padding-top: 24px; border-top: 1px solid var(--border); color: var(--faint); font-size: 14px; }
    .case .author a { color: var(--accent); text-decoration: none; }
  </style>"""


def project_page(p, lang):
    c, ui = p[lang], UI[lang]
    other = "ka" if lang == "en" else "en"
    prefix = "/en" if lang == "en" else ""
    other_prefix = "/en" if other == "en" else ""
    url = f"{SITE}{prefix}/projects/{p['slug']}/"
    url_ka = f"{SITE}/projects/{p['slug']}/"
    url_en = f"{SITE}/en/projects/{p['slug']}/"
    home = f"{prefix}/"
    title = html.escape(f"{c['title']} | {ui['name']}", quote=True)
    desc = html.escape(c["desc"], quote=True)

    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": p["name"],
                "url": p["live"],
                "description": c["lead"],
                "applicationCategory": "WebApplication",
                "operatingSystem": "Web",
                "codeRepository": p["repo"],
                "author": {"@type": "Person", "@id": f"{SITE}/#person",
                           "name": "Lasha Metreveli", "url": f"{SITE}/"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui["name"], "item": f"{SITE}{home}"},
                    {"@type": "ListItem", "position": 2, "name": p["name"], "item": url},
                ],
            },
        ],
    }

    sections = "".join(
        f'\n        <h2>{html.escape(h)}</h2>\n        <ul class="points">'
        + "".join(f"\n          <li>{item}</li>" for item in items)
        + "\n        </ul>"
        for h, items in c["sections"]
    )
    tags = "".join(f"<li>{html.escape(t)}</li>" for t in p["stack"])

    return f"""<!DOCTYPE html>
<html lang="{lang}" data-theme="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <meta name="description" content="{desc}">
  <meta name="author" content="Lasha Metreveli">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="{url}">
  <link rel="alternate" hreflang="ka" href="{url_ka}">
  <link rel="alternate" hreflang="en" href="{url_en}">
  <link rel="alternate" hreflang="x-default" href="{url_ka}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Lasha Metreveli">
  <meta property="og:url" content="{url}">
  <meta property="og:title" content="{title}">
  <meta property="og:description" content="{desc}">
  <meta property="og:locale" content="{ui['locale']}">
  <meta property="og:image" content="{SITE}/og-image.png?v=2">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{SITE}/og-image.png?v=2">
  <script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=2)}
  </script>

{HEAD_COMMON}{STYLE}{PAGE_CSS}
</head>

<body>
  <header class="header" id="header">
    <div class="container header-inner">
      <a href="{home}" class="logo" aria-label="LM — {ui['name']}, {'მთავარი' if lang == 'ka' else 'home'}">
        <span class="logo-mark" aria-hidden="true">LM</span>
        <span class="logo-text">{ui['name']}</span>
      </a>
      <div class="nav-tools">
        <a class="icon-btn" href="{other_prefix}/projects/{p['slug']}/" hreflang="{other}">{ui['other']}</a>
        <button class="icon-btn" id="theme-toggle" type="button" aria-label="{ui['theme']}">
          <svg class="theme-icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>
          <svg class="theme-icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
      </div>
    </div>
  </header>

  <main class="case">
    <div class="container">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="{home}">{ui['home']}</a> / <a href="{home}#projects">{ui['back'][2:]}</a> / {html.escape(p['name'])}</nav>
      <article>
        <h1>{html.escape(c['title'])}</h1>
        <p class="lead">{html.escape(c['lead'])}</p>
        <div class="actions">
          <a class="btn btn-primary" href="{p['live']}" target="_blank" rel="noopener">{ui['live']}</a>
          <a class="btn btn-ghost" href="{p['repo']}" target="_blank" rel="noopener">{ui['code']}</a>
        </div>{sections}
        <h2>{ui['stack']}</h2>
        <ul class="tags">{tags}</ul>
        <p class="author">{ui['author']}: <a href="{home}" rel="author">{ui['name']}</a> · <a href="{home}#projects">{ui['back']}</a></p>
      </article>
    </div>
  </main>

  <script>
    (function () {{
      var root = document.documentElement;
      document.getElementById("theme-toggle").addEventListener("click", function () {{
        var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", next);
        try {{ localStorage.setItem("theme", next); }} catch (e) {{}}
      }});
    }})();
  </script>
</body>
</html>
"""


# ---------- 3. sitemap ----------
def build_sitemap():
    pairs = [("/", "/en/", "1.0")] + [
        (f"/projects/{p['slug']}/", f"/en/projects/{p['slug']}/", "0.8") for p in PROJECTS
    ]
    urls = []
    for ka, en, prio in pairs:
        alts = (f'    <xhtml:link rel="alternate" hreflang="ka" href="{SITE}{ka}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="en" href="{SITE}{en}"/>\n'
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE}{ka}"/>\n')
        for path in (ka, en):
            urls.append(f"  <url>\n    <loc>{SITE}{path}</loc>\n{alts}"
                        f"    <lastmod>{TODAY}</lastmod>\n    <priority>{prio}</priority>\n  </url>")
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
          '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
          + "\n".join(urls) + "\n</urlset>\n")


build_en_home()
for p in PROJECTS:
    write(f"projects/{p['slug']}/index.html", project_page(p, "ka"))
    write(f"en/projects/{p['slug']}/index.html", project_page(p, "en"))
build_sitemap()
