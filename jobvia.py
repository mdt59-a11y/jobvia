"""Jobvia - free automated job board. One file.
Usage:  python jobvia.py fetch   (collect jobs)
        python jobvia.py build   (generate site into dist/)
        python jobvia.py index   (notify Google + IndexNow after deploy)
"""
import os, sys, json, re, html, hashlib, datetime, shutil, time, urllib.request, urllib.parse, urllib.error
import xml.etree.ElementTree as ET, email.utils

# ======================= CONFIG =======================
SITE = os.environ.get("SITE_URL", "https://jobvia.pages.dev").rstrip("/")
CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "mdwnt3959@gmail.com")   # change to your site email
W3F_KEY = os.environ.get("WEB3FORMS_KEY", "PUT_WEB3FORMS_KEY")         # free key from web3forms.com
INDEXNOW_KEY = os.environ.get("INDEXNOW_KEY", "c7a41f0e9b2d4a68b35e1d7f90a2c486")
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "50"))                  # new jobs per day; raise slowly
EXPIRE_DAYS = 30
# section -> (flag, language of the section)
SECTIONS = {"us": ("🇺🇸", "en"), "gb": ("🇬🇧", "en"), "ca": ("🇨🇦", "en"),
            "fr": ("🇫🇷", "fr"), "de": ("🇩🇪", "de"), "es": ("🇪🇸", "es"), "sa": ("🇸🇦", "ar"), "ae": ("🇦🇪", "ar"),
            "remote": ("🌍", "en"), "gov": ("🏛️", "en")}
NAMES = {
 "us": {"en": "United States", "fr": "États-Unis", "de": "USA", "ar": "أمريكا"},
 "gb": {"en": "United Kingdom", "fr": "Royaume-Uni", "de": "Vereinigtes Königreich", "ar": "بريطانيا"},
 "ca": {"en": "Canada", "fr": "Canada", "de": "Kanada", "ar": "كندا"},
 "fr": {"en": "France", "fr": "France", "de": "Frankreich", "ar": "فرنسا"},
 "de": {"en": "Germany", "fr": "Allemagne", "de": "Deutschland", "ar": "ألمانيا"},
 "es": {"en": "Spain", "fr": "Espagne", "de": "Spanien", "ar": "إسبانيا"},
 "sa": {"en": "Saudi Arabia", "fr": "Arabie saoudite", "de": "Saudi-Arabien", "ar": "السعودية"},
 "ae": {"en": "United Arab Emirates", "fr": "Émirats arabes unis", "de": "Vereinigte Arabische Emirate", "ar": "الإمارات"},
 "remote": {"en": "Remote", "fr": "Télétravail", "de": "Remote", "ar": "عن بعد"},
 "gov": {"en": "Government & public sector", "fr": "Secteur public", "de": "Öffentlicher Dienst", "ar": "وظائف حكومية"},
}
T = {
 "en": {"tag": "Real jobs from official sources, updated every day", "search": "Search title, company, city",
        "apply": "Apply on the official site", "latest": "Latest jobs", "browse": "Browse by country",
        "posted": "Posted", "none": "No jobs match your search.", "post": "Post a job", "contact": "Contact",
        "privacy": "Privacy", "about": "About", "company": "Company", "where": "Location", "all": "All jobs in",
        "h1": "Find the job. Skip the fake ones.", "sub": "Every listing links to the employer's or government's own application page."},
 "fr": {"tag": "De vraies offres issues de sources officielles, chaque jour", "search": "Poste, entreprise, ville",
        "apply": "Postuler sur le site officiel", "latest": "Dernières offres", "browse": "Parcourir par pays",
        "posted": "Publié le", "none": "Aucune offre ne correspond.", "post": "Publier une offre", "contact": "Contact",
        "privacy": "Confidentialité", "about": "À propos", "company": "Entreprise", "where": "Lieu", "all": "Toutes les offres :",
        "h1": "Trouvez l'emploi. Évitez les fausses offres.", "sub": "Chaque offre renvoie vers la page de candidature officielle."},
 "de": {"tag": "Echte Jobs aus offiziellen Quellen, täglich aktuell", "search": "Titel, Firma, Stadt",
        "apply": "Auf der offiziellen Seite bewerben", "latest": "Neueste Jobs", "browse": "Nach Land stöbern",
        "posted": "Veröffentlicht", "none": "Keine passenden Jobs gefunden.", "post": "Job veröffentlichen", "contact": "Kontakt",
        "privacy": "Datenschutz", "about": "Über uns", "company": "Unternehmen", "where": "Ort", "all": "Alle Jobs in",
        "h1": "Finde den Job. Ohne Fake-Anzeigen.", "sub": "Jede Anzeige führt zur offiziellen Bewerbungsseite."},
 "ar": {"tag": "وظائف حقيقية من مصادر رسمية، تتحدث يوميا", "search": "ابحث عن وظيفة أو شركة",
        "apply": "قدّم عبر الموقع الرسمي", "latest": "أحدث الوظائف", "browse": "تصفح حسب الدولة",
        "posted": "تاريخ النشر", "none": "لا توجد وظائف مطابقة.", "post": "انشر وظيفة", "contact": "تواصل معنا",
        "privacy": "الخصوصية", "about": "عن الموقع", "company": "الشركة", "where": "المكان", "all": "كل الوظائف في",
        "h1": "لقِ وظيفتك. وتجنّب الوظائف الوهمية.", "sub": "كل إعلان يفتح صفحة التقديم الرسمية عند الجهة صاحبة الوظيفة."},
}
X = {
 "en": {"f_all": "All", "f_company": "Companies", "f_gov": "Government", "f_remote": "Remote", "f_intern": "Internships",
        "filters": "Filters", "results": "results"},
 "fr": {"f_all": "Tout", "f_company": "Entreprises", "f_gov": "Secteur public", "f_remote": "Télétravail", "f_intern": "Stages",
        "filters": "Filtres", "results": "résultats"},
 "de": {"f_all": "Alle", "f_company": "Unternehmen", "f_gov": "Öffentlich", "f_remote": "Remote", "f_intern": "Praktika",
        "filters": "Filter", "results": "Ergebnisse"},
 "ar": {"f_all": "الكل", "f_company": "شركات", "f_gov": "حكومية", "f_remote": "عن بعد", "f_intern": "تدريب وطلاب",
        "filters": "الفلاتر", "results": "نتيجة"},
}
for _l in T: T[_l].update(X[_l])
X2 = {
 "en": {"today": "Today", "yesterday": "Yesterday", "qf": "Quick filters", "ctry": "Countries", "adlang": "Ad language",
        "clear": "Clear filters", "showmore": "Show more", "seeall": "See all results", "jtype": "Job type", "sh1": "Search jobs",
        "st_jobs": "jobs", "st_ctry": "countries", "st_upd": "Updated daily", "any": "Any",
        "hint": "Try fewer words or clear the filters.", "sug": "Suggestions"},
 "fr": {"today": "Aujourd'hui", "yesterday": "Hier", "qf": "Filtres rapides", "ctry": "Pays", "adlang": "Langue de l'annonce",
        "clear": "Effacer les filtres", "showmore": "Voir plus", "seeall": "Voir tous les résultats", "jtype": "Type d'offre", "sh1": "Rechercher des offres",
        "st_jobs": "offres", "st_ctry": "pays", "st_upd": "Mis à jour chaque jour", "any": "Tous",
        "hint": "Essayez moins de mots ou effacez les filtres.", "sug": "Suggestions"},
 "de": {"today": "Heute", "yesterday": "Gestern", "qf": "Schnellfilter", "ctry": "Länder", "adlang": "Sprache der Anzeige",
        "clear": "Filter zurücksetzen", "showmore": "Mehr anzeigen", "seeall": "Alle Ergebnisse anzeigen", "jtype": "Jobtyp", "sh1": "Jobs suchen",
        "st_jobs": "Jobs", "st_ctry": "Länder", "st_upd": "Täglich aktualisiert", "any": "Alle",
        "hint": "Weniger Wörter versuchen oder Filter zurücksetzen.", "sug": "Vorschläge"},
 "ar": {"today": "اليوم", "yesterday": "أمس", "qf": "فلاتر سريعة", "ctry": "الدول", "adlang": "لغة الإعلان",
        "clear": "مسح الفلاتر", "showmore": "عرض المزيد", "seeall": "عرض كل النتائج", "jtype": "نوع الوظيفة", "sh1": "ابحث عن وظائف",
        "st_jobs": "وظيفة", "st_ctry": "دول", "st_upd": "يتحدث يوميا", "any": "الكل",
        "hint": "جرّب كلمات أقل أو امسح الفلاتر.", "sug": "اقتراحات"},
}
for _l in T: T[_l].update(X2[_l])
ES_NAMES = {"us": "Estados Unidos", "gb": "Reino Unido", "ca": "Canadá", "fr": "Francia", "de": "Alemania", "es": "España",
            "sa": "Arabia Saudita", "ae": "Emiratos Árabes Unidos", "remote": "Remoto", "gov": "Sector público"}
for _k, _v in ES_NAMES.items(): NAMES[_k]["es"] = _v
T["es"] = {
 "tag": "Empleos reales de fuentes oficiales, actualizados cada día", "search": "Puesto, empresa o ciudad",
 "apply": "Solicitar en el sitio oficial", "latest": "Últimas ofertas", "browse": "Explorar por país", "posted": "Publicado",
 "none": "No hay ofertas que coincidan con tu búsqueda.", "post": "Publicar oferta", "contact": "Contacto", "privacy": "Privacidad",
 "about": "Acerca de", "company": "Empresa", "where": "Ubicación", "all": "Todas las ofertas en",
 "h1": "Encuentra tu empleo. Evita las ofertas falsas.",
 "sub": "Cada oferta enlaza con la página de solicitud del empleador o del organismo público.",
 "f_all": "Todo", "f_company": "Empresas", "f_gov": "Sector público", "f_remote": "Remoto", "f_intern": "Prácticas",
 "filters": "Filtros", "results": "resultados", "today": "Hoy", "yesterday": "Ayer", "qf": "Filtros rápidos", "ctry": "Países",
 "adlang": "Idioma del anuncio", "clear": "Borrar filtros", "showmore": "Ver más", "seeall": "Ver todos los resultados",
 "jtype": "Tipo de empleo", "sh1": "Buscar empleos", "st_jobs": "ofertas", "st_ctry": "países", "st_upd": "Actualizado a diario",
 "any": "Cualquiera", "hint": "Prueba con menos palabras o borra los filtros.", "sug": "Sugerencias"}
X3 = {
 "en": {"when": "Posted", "t1": "Today", "t3": "Last 3 days", "t7": "Last 7 days", "t30": "Last 30 days"},
 "fr": {"when": "Publié", "t1": "Aujourd'hui", "t3": "3 derniers jours", "t7": "7 derniers jours", "t30": "30 derniers jours"},
 "de": {"when": "Veröffentlicht", "t1": "Heute", "t3": "Letzte 3 Tage", "t7": "Letzte 7 Tage", "t30": "Letzte 30 Tage"},
 "es": {"when": "Publicado", "t1": "Hoy", "t3": "Últimos 3 días", "t7": "Últimos 7 días", "t30": "Últimos 30 días"},
 "ar": {"when": "تاريخ النشر", "t1": "اليوم", "t3": "آخر 3 أيام", "t7": "آخر 7 أيام", "t30": "آخر 30 يوما"},
}
for _l in T: T[_l].update(X3[_l])
X4 = {
 "en": {"showres": "Show results", "close": "Close", "source": "Source", "tr_note": "Translated automatically. The employer's original ad may differ.", "tr_orig": "Original title"},
 "fr": {"showres": "Voir les résultats", "close": "Fermer", "source": "Source", "tr_note": "Traduit automatiquement. L'annonce originale de l'employeur peut différer.", "tr_orig": "Titre original"},
 "de": {"showres": "Ergebnisse anzeigen", "close": "Schließen", "source": "Quelle", "tr_note": "Automatisch übersetzt. Die Originalanzeige des Arbeitgebers kann abweichen.", "tr_orig": "Originaltitel"},
 "es": {"showres": "Ver resultados", "close": "Cerrar", "source": "Fuente", "tr_note": "Traducido automáticamente. El anuncio original del empleador puede diferir.", "tr_orig": "Título original"},
 "ar": {"showres": "عرض النتائج", "close": "إغلاق", "source": "المصدر", "tr_note": "تمت الترجمة تلقائيا. قد يختلف إعلان الجهة الأصلي.", "tr_orig": "العنوان الأصلي"},
}
for _l in T: T[_l].update(X4[_l])
LANGNAME = {"es": "Español", "en": "English", "fr": "Français", "de": "Deutsch", "ar": "العربية"}
THEME = {"es": ("Tema", "Auto", "Claro", "Oscuro"), "en": ("Theme", "Auto", "Light", "Dark"), "fr": ("Thème", "Auto", "Clair", "Sombre"),
         "de": ("Design", "Auto", "Hell", "Dunkel"), "ar": ("المظهر", "تلقائي", "نهاري", "ليلي")}
MORE = {"es": "Más", "en": "More", "fr": "Plus", "de": "Mehr", "ar": "المزيد"}
THEME_JS = "<script>try{var t=localStorage.getItem('jv-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"
ADS = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7536212124980971" crossorigin="anonymous"></script>'
PRICES = [("Standard listing", "$49", "30 days on your country page"),
          ("Featured listing", "$99", "Pinned on top for 14 days + homepage slot"),
          ("Banner", "$149", "Site-wide banner for 30 days")]

# Keyless public feeds. (url, source name, country code, location). Edit freely: add any employer's public RSS here.
GOV_FEEDS = [
 ("https://careers.who.int/careersection/feed/joblist.rss?lang=en&portal=14105024709&searchtype=3&f=null&s=3|D&a=null&multiline=true", "WHO", "CH", "International"),
 ("https://www.jobs.act.gov.au/rss/subscribe?search_page_449671_submit_button=all", "ACT Government", "AU", "Canberra"),   # feed is alive but sometimes answers 403 to GitHub servers
]
# sources whose terms ask for a visible, followed link back
ATTR = {"RemoteOK", "WeWorkRemotely", "Himalayas", "Remotive", "Jobicy", "WorkingNomads"}
CC = {"us": "US", "gb": "GB", "ca": "CA", "fr": "FR", "de": "DE", "es": "ES", "sa": "SA", "ae": "AE"}

# Keyless public job boards of companies (Greenhouse / Lever / Ashby). Token = first path part of the careers URL:
#   boards.greenhouse.io/stripe -> "stripe" | jobs.lever.co/spotify -> "spotify" | jobs.ashbyhq.com/notion -> "notion"
# A wrong or empty token is skipped silently, so add as many as you like.
GREENHOUSE = ["stripe", "airbnb", "discord", "databricks", "figma", "coinbase", "robinhood", "instacart", "lyft",
  "dropbox", "asana", "duolingo", "okta", "datadog", "mongodb", "cloudflare", "squarespace", "gitlab", "twilio",
  "pinterest", "reddit", "elastic", "affirm", "brex", "gusto", "webflow", "vercel", "anthropic", "airtable",
  "carta", "chime", "samsara", "monzo", "deliveroo", "gocardless", "algolia", "faire", "dashlane", "artefact", "crossbeam", "fanaticscollectibles", "sharkninjaoperatingllc", "peloton", "toast", "hubspotjobs",
  "tabby", "careem", "propertyfinder",
  "glovo", "typeform", "travelperk", "cabify", "wallapop"]          # last five = Spanish companies (best-guess names)          # last three = Gulf companies (names are best guesses, bad ones are skipped)
LEVER = ["spotify", "palantir", "qonto", "shieldai", "outreach", "foodics", "tamara", "swvl", "salla"]
ASHBY = ["notion", "ramp", "linear", "openai", "cohere", "deel", "supabase", "mercury", "elevenlabs",
         "alan", "sentry", "posthog", "huspy"]
MAX_PER_COMPANY = int(os.environ.get("MAX_PER_COMPANY", "10"))   # variety: no company floods the site
MAX_PER_TITLE = int(os.environ.get("MAX_PER_TITLE", "2"))        # "Role - Korean", "Role - Greek" ... counts once
BLOCK = set()                                                    # lowercase company names to never list
COUNTRY_RX = {
 "us": r"united states|\busa\b|\bu\.s\.|\bus\b|new york|san francisco|seattle|austin|boston|chicago|los angeles|denver|atlanta|\bnyc\b|texas|california",
 "gb": r"united kingdom|\buk\b|\bgb\b|london|england|scotland|wales|manchester|edinburgh|bristol|cambridge|belfast",
 "ca": r"canada|toronto|vancouver|montreal|montréal|ottawa|calgary|ontario|quebec|québec",
 "fr": r"\bfrance\b|\bparis\b|lyon|marseille|toulouse|bordeaux|nantes|lille",
 "de": r"germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|köln|cologne|stuttgart",
 "es": r"\bspain\b|españa|madrid|barcelona|valencia|sevilla|seville|bilbao|málaga|malaga|zaragoza",
 "sa": r"saudi|\bksa\b|riyadh|jeddah|dammam|khobar|neom|mecca|medina",
 "ae": r"united arab emirates|\buae\b|dubai|abu dhabi|sharjah|ajman",
}
INTERN_RX = re.compile(r"\b(prácticas|practicas|becario|intern|internship|working student|werkstudent|praktikum|praktikant|stage|stagiaire|alternance|apprenti|apprentice|trainee|co-op|student)\b", re.I)

DB = "data/jobs.json"
TODAY = datetime.date.today()
TODAY_S = TODAY.isoformat()
E = html.escape
OUT = "dist"
JOBS = []
LANGS = ["en", "fr", "de", "es", "ar"]
HOME = {"en": "/", "fr": "/fr/", "de": "/de/", "es": "/es/", "ar": "/ar/"}
CSS = r'''
:root{--ink:#1B2437;--paper:#F5F6F9;--card:#fff;--line:#E2E6EF;--amber:#FFB547;--blue:#2F5BFF;--onblue:#fff;--mute:#5B667F;--ok:#0F7B5B;--warn:#9A5B00;--dir:1;color-scheme:light}
[dir=rtl]{--dir:-1}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--ink:#E4E9F2;--paper:#0F1623;--card:#161F31;--line:#243049;--mute:#9CA9C2;--blue:#8BA6FF;--onblue:#0F1623;--ok:#5BD6A8;--warn:#FFC470;color-scheme:dark}}
:root[data-theme=dark]{--ink:#E4E9F2;--paper:#0F1623;--card:#161F31;--line:#243049;--mute:#9CA9C2;--blue:#8BA6FF;--onblue:#0F1623;--ok:#5BD6A8;--warn:#FFC470;color-scheme:dark}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 Manrope,Cairo,system-ui,sans-serif;-webkit-text-size-adjust:100%}
[dir=rtl] body{font-family:Cairo,Manrope,system-ui,sans-serif}
a{color:inherit;text-decoration:none}
a:focus-visible,input:focus-visible,button:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.top{display:flex;align-items:center;gap:12px;padding:10px 4vw;background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:10}
.logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:21px;flex:none}
.hsearch{position:relative;flex:1;min-width:0;max-width:580px;margin-inline:auto;display:block;margin-top:0}
.hsearch>svg{position:absolute;inset-inline-start:13px;top:50%;transform:translateY(-50%);color:var(--mute);pointer-events:none}
.hq{width:100%;padding:10px 14px;padding-inline-start:40px;border:1px solid var(--line);border-radius:999px;background:var(--paper);color:var(--ink);font:inherit;font-size:15px}
.hq::placeholder{color:var(--mute)}
.hsearch.on .hq{border-color:var(--blue)}
.hright{display:flex;align-items:center;gap:8px;flex:none}
.btn.desk{display:none}
@media(min-width:900px){.btn.desk{display:inline-block}}
@media(max-width:560px){.logo span{display:none}}
.burger{width:44px;height:44px;border:1px solid var(--line);border-radius:12px;background:var(--paper);display:grid;place-content:center;gap:5px;cursor:pointer}
.burger span{display:block;width:20px;height:2px;border-radius:2px;background:var(--ink)}
.scrim{position:fixed;inset:0;background:rgba(5,10,25,.5);opacity:0;pointer-events:none;transition:opacity .25s;z-index:19}
.drawer{position:fixed;top:0;bottom:0;inset-inline-end:0;width:min(86vw,340px);background:var(--card);padding:16px 14px 28px;overflow:auto;z-index:20;transform:translateX(calc(var(--dir)*100%));visibility:hidden;transition:transform .25s,visibility .25s;display:flex;flex-direction:column;box-shadow:0 0 40px rgba(0,0,0,.3)}
body.open .drawer{transform:none;visibility:visible}body.open .scrim{opacity:1;pointer-events:auto}body.open{overflow:hidden}
.dhead{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;padding-inline:6px;font-weight:800;font-size:20px}
.close{width:40px;height:40px;border:1px solid var(--line);border-radius:10px;background:var(--paper);color:var(--ink);font-size:22px;cursor:pointer}
.drawer details{border-bottom:1px solid var(--line)}
.drawer summary{list-style:none;display:flex;align-items:center;gap:12px;padding:14px 8px;min-height:50px;font-weight:700;font-size:16px;cursor:pointer;border-radius:12px}
.drawer summary::-webkit-details-marker{display:none}
.drawer summary em{margin-inline-start:auto;font-style:normal;font-weight:600;font-size:13px;color:var(--mute)}
.drawer summary::after{content:"";width:8px;height:8px;margin-inline-start:4px;border-inline-end:2px solid var(--mute);border-bottom:2px solid var(--mute);transform:rotate(45deg);transition:transform .2s}
.drawer details[open]>summary::after{transform:rotate(-135deg)}
.drawer .sub{display:flex;flex-direction:column;padding:0 4px 10px}
.drawer .sub a,.drawer .sub button{display:flex;align-items:center;gap:10px;width:100%;padding:11px 12px;border:0;border-radius:10px;background:none;color:var(--ink);font:inherit;font-weight:600;font-size:15px;text-align:start;cursor:pointer}
.drawer .sub a:hover,.drawer .sub button:hover{background:var(--paper)}
.drawer .sub [aria-current=true]{color:var(--blue)}
.drawer .sub [aria-current=true]::after{content:"\2713";margin-inline-start:auto;font-weight:800}
.drawer .sub i{margin-inline-start:auto;font-style:normal;font-weight:500;font-size:13px;color:var(--mute)}
.drawer .seg{display:flex;gap:6px;padding:0 6px 14px}
.drawer .seg button{flex:1;padding:9px 6px;border:1px solid var(--line);border-radius:10px;background:var(--paper);color:var(--ink);font:inherit;font-size:14px;font-weight:700;cursor:pointer}
.drawer .seg button[aria-pressed=true]{background:var(--blue);border-color:var(--blue);color:var(--onblue)}
.btn{background:var(--amber);color:#0B1530;font-weight:800;padding:10px 18px;border-radius:12px;border:0;cursor:pointer;font:inherit;font-weight:800;transition:transform .15s;display:inline-block;text-align:center}.btn:hover{transform:translateY(-2px)}.btn.big{padding:14px 26px;margin-top:14px}
.drawer .btn{margin-top:20px}
main{max-width:1040px;margin:0 auto;padding:0 5vw 70px}section{margin-top:34px}
.hero{display:grid;gap:10px;align-items:center;padding-top:26px}
@media(min-width:820px){.hero{grid-template-columns:1.05fr .95fr;gap:30px}}
.hero h1{font-size:clamp(28px,6vw,46px);line-height:1.25;margin:0 0 12px;font-weight:800;letter-spacing:-.01em}
.hero p{color:var(--mute);font-size:17px;max-width:34em;margin:0}
.hero.small{display:block;padding-top:24px}.hero.small h1{font-size:clamp(24px,4.5vw,38px)}
.stats{display:flex;gap:10px;flex-wrap:wrap;margin-top:20px}
.stats div{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:9px 16px;display:flex;flex-direction:column;min-width:92px}
.stats b{font-size:21px;line-height:1.25}.stats span{font-size:13px;color:var(--mute)}
.art{min-width:0}.art svg{width:100%;height:auto;max-height:300px;display:block;overflow:visible}
.orb{fill:none;stroke:var(--line);stroke-width:1.5;stroke-dasharray:4 6}
.nd{fill:var(--card);stroke:var(--blue);stroke-width:2}
.fcard{fill:var(--card);stroke:var(--line);stroke-width:1.5}.fl1{fill:var(--line)}.fav{fill:var(--amber)}
.fc{animation:fl 6s ease-in-out infinite}.fc.b{animation-delay:-2s;animation-duration:7s}.fc.c{animation-delay:-4s;animation-duration:5.5s}
@keyframes fl{0%,100%{transform:translateY(0)}50%{transform:translateY(-9px)}}
.pulse{fill:none;stroke:var(--blue);stroke-width:2}
.chips{display:flex;gap:8px;overflow-x:auto;padding:4px 0 8px;margin-top:20px;scrollbar-width:none}
.chips::-webkit-scrollbar{display:none}
.chips.wrap{flex-wrap:wrap;overflow:visible;margin:0;padding:0}
.chip{flex:none;display:inline-flex;align-items:center;gap:6px;padding:8px 15px;border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--ink);font:inherit;font-weight:600;font-size:14px;cursor:pointer;white-space:nowrap}
.chip i{font-style:normal;font-weight:500;font-size:12px;color:var(--mute)}
.chip:hover{border-color:var(--blue)}
.chip[aria-pressed=true],.chip.on{background:var(--blue);border-color:var(--blue);color:var(--onblue)}
.chip[aria-pressed=true] i,.chip.on i{color:inherit;opacity:.8}
.sepv{flex:none;width:1px;background:var(--line);margin:4px 2px}
h2{font-size:21px;margin:0 0 8px}
.cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:10px}
.cc{display:flex;align-items:center;gap:10px;padding:12px 14px;background:var(--card);border:1px solid var(--line);border-radius:14px;font-weight:700;font-size:15px;transition:border-color .15s}
.cc:hover{border-color:var(--blue)}.cc .fl{font-size:22px}.cc i{margin-inline-start:auto;font-style:normal;color:var(--mute);font-weight:600;font-size:14px}
.cnt{color:var(--mute);font-size:14px;margin:0 0 8px}.cnt:empty{display:none}
.list{display:flex;flex-direction:column;gap:10px;margin-top:8px;scroll-margin-top:84px}
.job{display:flex;align-items:center;gap:14px;padding:14px 16px;background:var(--card);border:1px solid var(--line);border-radius:16px;transition:border-color .15s,transform .15s}
.job:hover{border-color:var(--blue);transform:translateY(-1px)}
.av{flex:none;width:44px;height:44px;border-radius:12px;display:grid;place-items:center;font-weight:800;font-size:18px;color:#fff;background:hsl(var(--h) 55% 42%)}
.jb{flex:1;min-width:0;display:flex;flex-direction:column}
.jt{font-weight:700;line-height:1.4}
.jm{display:flex;flex-wrap:wrap;gap:0 12px;color:var(--mute);font-size:14px}
.jr{flex:none;display:flex;flex-direction:column;align-items:flex-end;gap:6px;text-align:end}
.tgs{display:flex;gap:5px;flex-wrap:wrap;justify-content:flex-end}
.tg{font-size:11px;font-weight:800;padding:1px 8px;border-radius:999px;background:var(--paper);border:1px solid var(--line);color:var(--mute);letter-spacing:.03em;line-height:1.7}
.tg.r{color:var(--ok);border-color:currentColor;background:none}.tg.g{color:var(--warn);border-color:currentColor;background:none}.tg.i{color:var(--blue);border-color:currentColor;background:none}
time{font-size:13px;color:var(--mute);white-space:nowrap}
@media(max-width:620px){.job{flex-wrap:wrap;row-gap:8px}.jr{flex-direction:row;width:100%;align-items:center;justify-content:space-between;padding-inline-start:58px}.tgs{justify-content:flex-start}}
.none{padding:18px;color:var(--mute);margin:0}
.spanel{position:fixed;top:62px;left:50%;transform:translateX(-50%);width:min(640px,94vw);max-height:calc(100vh - 80px);overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:12px 16px 16px;box-shadow:0 20px 50px rgba(0,0,0,.28);z-index:25}
.spanel[hidden]{display:none}
.sh{margin:12px 0 8px;font-size:12px;font-weight:800;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}
.sg:empty{display:none}
.sgi{display:flex;flex-direction:column;padding:9px 10px;border-radius:10px}.sgi:hover{background:var(--paper)}.sgi b{font-weight:700;font-size:15px}.sgi span{font-size:13px;color:var(--mute)}
.sbar{position:sticky;bottom:-16px;display:flex;align-items:center;gap:14px;margin:16px -16px -16px;padding:12px 16px;background:var(--card);border-top:1px solid var(--line)}.sgo{flex:1}.spanel .clear{margin:0}
.sgall{display:block;padding:9px 10px;font-weight:700;color:var(--blue)}
.sgrid{display:grid;gap:18px;margin-top:8px;grid-template-columns:minmax(0,1fr)}.sgrid>*{min-width:0}
@media(min-width:900px){.sgrid{grid-template-columns:270px minmax(0,1fr);align-items:start}.fpanel{position:sticky;top:80px}}
.fpanel{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:14px 16px}
.fg+.fg{margin-top:14px}.fg h3{margin:0 0 8px;font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.06em}
@media(max-width:899px){.fpanel .chips.wrap{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px;scrollbar-width:none}.fpanel .chips.wrap::-webkit-scrollbar{display:none}.fg+.fg{margin-top:10px}.fpanel{padding:12px 14px}}
.clear{margin-top:14px;border:0;background:none;color:var(--blue);font:inherit;font-weight:700;cursor:pointer;padding:6px 0}
.more{margin:16px auto 0;display:block}.more[hidden]{display:none}
.post{max-width:720px;padding-top:44px}.post h1{font-size:clamp(26px,4vw,38px);line-height:1.25;margin:12px 0 18px}
.back{color:var(--blue);font-weight:600}dl{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;margin:0 0 22px}dt{color:var(--mute)}dd{margin:0;font-weight:600}
.desc{white-space:pre-line}.srcline{color:var(--mute);font-size:14px}
form{display:grid;gap:14px;margin-top:20px}label{display:grid;gap:6px;font-weight:600}
input,textarea,select{padding:12px 14px;border:1px solid var(--line);border-radius:10px;font:inherit;background:var(--card);color:var(--ink)}
.prices{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:18px 0}
.price{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;display:grid;gap:4px}.price span{font-size:30px;font-weight:800}.price small{color:var(--mute)}
footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;padding:26px 5vw;border-top:1px solid var(--line);color:var(--mute);font-size:14px}footer div:last-child{display:flex;gap:18px;flex-wrap:wrap}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
'''
JS = r'''
(function(){
var d=document,b=d.body,R=d.documentElement,PL=R.lang||'en';
function $(s,c){return (c||d).querySelector(s)}function $$(s,c){return [].slice.call((c||d).querySelectorAll(s))}
function el(t,c,x){var e=d.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
var t=$('.burger');
function setMenu(o){b.classList.toggle('open',o);if(t)t.setAttribute('aria-expanded',o)}
if(t)t.addEventListener('click',function(){setMenu(!b.classList.contains('open'))});
$$('[data-close]').forEach(function(e){e.addEventListener('click',function(){setMenu(false)})});
d.addEventListener('keydown',function(e){if(e.key==='Escape')setMenu(false)});
$$('.drawer a[hreflang]').forEach(function(a){a.addEventListener('click',function(){try{localStorage.setItem('jv-lang',a.getAttribute('hreflang'))}catch(e){}})});
var tb=$$('[data-mode]');
function paint(v){tb.forEach(function(x){x.setAttribute('aria-pressed',x.dataset.mode===(v||'auto'))})}
var cur=null;try{cur=localStorage.getItem('jv-theme')}catch(e){}
paint(cur);
tb.forEach(function(x){x.addEventListener('click',function(){
 var v=x.dataset.mode;
 if(v==='auto')R.removeAttribute('data-theme');else R.setAttribute('data-theme',v);
 try{if(v==='auto')localStorage.removeItem('jv-theme');else localStorage.setItem('jv-theme',v)}catch(e){}
 paint(v)})});
var sv=$('.art svg');
if(sv&&sv.pauseAnimations&&window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)sv.pauseAnimations();
var DATA=null,WAIT=null;
function load(cb){
 if(DATA)return cb(DATA);
 if(WAIT){WAIT.push(cb);return}
 WAIT=[cb];
 fetch('/search-'+PL+'.json').then(function(r){return r.json()}).then(function(x){DATA=x;var w=WAIT;WAIT=null;w.forEach(function(g){g(DATA)})}).catch(function(){WAIT=null});
}
function age(p){var n=new Date(),a=new Date(p+'T00:00:00');return Math.round((new Date(n.getFullYear(),n.getMonth(),n.getDate())-a)/864e5)}
function hue(s){var h=0;for(var i=0;i<s.length;i++)h+=s.charCodeAt(i);return h%360}
function ago(p,box){var k=age(p);return k<=0?box.dataset.today:k===1?box.dataset.yest:p}
function href(x){return (x.sl===PL?'':'/'+PL)+x.u}
function row(x,box){
 var a=el('a','job');a.href=href(x);
 var c=(x.c||'?').trim()||'?',av=el('span','av',c.charAt(0).toUpperCase());av.style.setProperty('--h',hue(c));a.appendChild(av);
 var jb=el('span','jb');var jt=el('span','jt',x.t);jt.setAttribute('dir','auto');jb.appendChild(jt);
 var jm=el('span','jm');var m1=el('span','',x.c),m2=el('span','',x.f+' '+x.l);m1.setAttribute('dir','auto');m2.setAttribute('dir','auto');jm.appendChild(m1);jm.appendChild(m2);jb.appendChild(jm);a.appendChild(jb);
 var jr=el('span','jr'),tg=el('span','tgs');
 if(x.r)tg.appendChild(el('span','tg r',box.dataset.tr));
 if(x.k==='gov')tg.appendChild(el('span','tg g',box.dataset.tg));
 if(x.n)tg.appendChild(el('span','tg i',box.dataset.ti));
 tg.appendChild(el('span','tg l',(x.g||'en').toUpperCase()));
 jr.appendChild(tg);var tm=el('time','',ago(x.p,box));tm.setAttribute('datetime',x.p);jr.appendChild(tm);a.appendChild(jr);
 return a;
}
function matchJob(x,S){
 if(S.f==='company'&&x.k!=='company')return false;
 if(S.f==='gov'&&x.k!=='gov')return false;
 if(S.f==='remote'&&!x.r)return false;
 if(S.f==='intern'&&!x.n)return false;
 if(S.c&&x.sc.indexOf(S.c)<0)return false;
 if(S.l&&x.g!==S.l)return false;
 if(S.t&&age(x.p)>=parseInt(S.t,10))return false;
 var q=(S.q||'').trim().toLowerCase();if(!q)return true;
 var s=(x.t+' '+(x.o||'')+' '+x.c+' '+x.l).toLowerCase();
 return q.split(/\s+/).every(function(w){return s.indexOf(w)>=0});
}
var RES=$('#res'),HS=$('.hsearch'),Q=$('.hq'),PN=$('.spanel');
if(HS&&PN&&Q&&!RES){
 var SG=$('.sg',PN),GO=$('.sgo',PN),PS={f:'',t:'',c:'',l:''};
 var count=function(){
  if(!DATA)return;
  var n=0,S2={q:Q.value,f:PS.f,c:PS.c,l:PS.l,t:PS.t};
  DATA.forEach(function(x){if(matchJob(x,S2))n++});
  GO.textContent=GO.dataset.label+' ('+n+')';
 };
 var open=function(o){PN.hidden=!o;HS.classList.toggle('on',o);if(o)load(count)};
 var setP=function(g,v){
  PS[g]=v;
  $$('.chip[data-pg="'+g+'"]',PN).forEach(function(y){y.setAttribute('aria-pressed',v!==''&&v===y.dataset.pv)});
  var h=HS.querySelector('input[type=hidden][name="'+g+'"]');if(h){h.value=v;h.disabled=!v}
 };
 $$('.chip[data-pg]',PN).forEach(function(x){x.addEventListener('click',function(){var g=x.dataset.pg;setP(g,PS[g]===x.dataset.pv?'':x.dataset.pv);count()})});
 var CP=$('.sclr',PN);if(CP)CP.addEventListener('click',function(){['f','t','c','l'].forEach(function(g){setP(g,'')});count()});
 Q.addEventListener('focus',function(){open(true)});
 d.addEventListener('click',function(e){if(!HS.contains(e.target))open(false)});
 Q.addEventListener('keydown',function(e){if(e.key==='Escape'){open(false);Q.blur()}});
 Q.addEventListener('input',function(){
  var q=Q.value.trim().toLowerCase();SG.textContent='';
  count();
  if(q.length<2)return;
  load(function(A){
   if(Q.value.trim().toLowerCase()!==q)return;
   var out=[];
   for(var i=0;i<A.length&&out.length<6;i++){if(matchJob(A[i],{q:q}))out.push(A[i])}
   SG.textContent='';
   if(!out.length)return;
   SG.appendChild(el('p','sh',SG.dataset.sug));
   out.forEach(function(x){var a=el('a','sgi');a.href=href(x);a.appendChild(el('b','',x.t));a.appendChild(el('span','',x.c+' · '+x.f+' '+x.l));SG.appendChild(a)});
   var all=el('a','sgall',SG.dataset.seeall+' →');all.href=HS.getAttribute('action')+'?q='+encodeURIComponent(Q.value.trim());SG.appendChild(all);
  });
 });
}
if(RES){
 var CNT=$('.cnt'),MORE=$('.more'),S={q:'',f:'',c:'',l:'',t:''},shown=0,PAGE=40,M=[],P=new URLSearchParams(location.search);
 S.q=P.get('q')||'';['f','c','l','t'].forEach(function(k){var v=(P.get(k)||'').toLowerCase();S[k]=/^[a-z0-9]*$/.test(v)?v:''});
 if(Q)Q.value=S.q;
 var sync=function(){
  $$('.chip[data-g]').forEach(function(x){x.setAttribute('aria-pressed',(S[x.dataset.g]||'')===x.dataset.v)});
  var u=new URLSearchParams();['q','f','c','l','t'].forEach(function(k){if(S[k]&&String(S[k]).trim())u.set(k,String(S[k]).trim())});
  try{history.replaceState(null,'',location.pathname+(u.toString()?'?'+u.toString():''))}catch(e){}
 };
 var draw=function(){var end=Math.min(M.length,shown+PAGE);for(;shown<end;shown++)RES.appendChild(row(M[shown],RES));MORE.hidden=shown>=M.length};
 var run=function(){
  sync();
  load(function(A){
   M=A.filter(function(x){return matchJob(x,S)});RES.textContent='';shown=0;
   CNT.textContent=M.length+' '+RES.dataset.res;
   if(!M.length){RES.appendChild(el('p','none',RES.dataset.none+' '+RES.dataset.hint));MORE.hidden=true;return}
   draw();
  });
 };
 $$('.chip[data-g]').forEach(function(x){x.addEventListener('click',function(){var g=x.dataset.g;S[g]=(S[g]===x.dataset.v)?'':x.dataset.v;run()})});
 var CL=$('.clear');if(CL)CL.addEventListener('click',function(){S.f='';S.c='';S.l='';S.t='';run()});
 if(MORE)MORE.addEventListener('click',draw);
 if(Q){Q.addEventListener('input',function(){S.q=Q.value;run()});if(Q.form)Q.form.addEventListener('submit',function(e){e.preventDefault();Q.blur()})}
 $$('.drawer a[hreflang]').forEach(function(a){a.href=a.getAttribute('href')+location.search});
 run();
}
})();
'''

# ======================= FETCH =======================
def get(url, headers=None, data=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "JobviaBot/1.0"}, data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def clean(s, n=900):
    s = html.unescape(s or "")
    if "â" in s or "Ã" in s:                      # some feeds double-encode text ("â" instead of a dash)
        try: s = s.encode("cp1252").decode("utf-8")
        except Exception: pass
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:n]

def day(v):
    if isinstance(v, (int, float)): return datetime.date.fromtimestamp(v).isoformat()
    return (v or TODAY.isoformat())[:10]

def detect_ccs(loc):
    l = (loc or "").lower()
    if l.count(",") >= 3: return []                 # long list of places = not tied to one country
    found = [c for c, rx in COUNTRY_RX.items() if re.search(rx, l)]
    return found if len(found) <= 2 else []        # a long list of countries means "anywhere", not a country job

def short_loc(loc):
    parts = [p.strip() for p in clean(loc, 400).split(",") if p.strip()]
    if len(parts) >= 4: return f"{parts[0]}, {parts[1]} +{len(parts) - 2}"
    return ", ".join(parts)[:90]

def job(src, sid, sec, title, company, loc, url, desc, posted, remote=False, kind=None):
    if not (title and url): return None
    jid = hashlib.sha1(f"{src}:{sid}".encode()).hexdigest()[:12]
    return {"id": jid, "section": sec, "title": clean(title, 140), "company": clean(company, 90) or "-",
            "location": short_loc(loc), "url": url, "desc": clean(desc), "posted": day(posted),
            "remote": remote, "source": src, "first_seen": TODAY.isoformat(),
            "kind": kind or ("gov" if sec == "gov" else "company"), "ccs": detect_ccs(loc)}

def kind_of(j): return j.get("kind") or ("gov" if j["section"] == "gov" else "company")
def is_intern(j): return bool(INTERN_RX.search(j["title"]))
def ccs_of(j):
    c = j.get("ccs")
    return c if c is not None else detect_ccs(j["location"])
def sc_of(j):      # every section page this job should appear on
    s = {j["section"]}
    if j["section"] == "remote": s |= set(ccs_of(j))
    if kind_of(j) == "gov": s.add("gov")
    return sorted(s)

def adzuna():
    i, k = os.environ.get("ADZUNA_APP_ID"), os.environ.get("ADZUNA_APP_KEY")
    if not (i and k): return []
    out = []
    for cc in ["us", "gb", "ca", "de", "fr"]:
        try:
            d = get(f"https://api.adzuna.com/v1/api/jobs/{cc}/search/1?app_id={i}&app_key={k}&results_per_page=50&sort_by=date&content-type=application/json")
            out += [job("adzuna", r["id"], cc, r["title"], r["company"]["display_name"], r["location"]["display_name"],
                        r["redirect_url"], r["description"], r["created"]) for r in d["results"]]
        except Exception as e: print("adzuna", cc, e)
    return out

def usajobs():
    k, m = os.environ.get("USAJOBS_API_KEY"), os.environ.get("USAJOBS_EMAIL")
    if not (k and m): return []
    try:
        d = get("https://data.usajobs.gov/api/search?ResultsPerPage=50&DatePosted=3",
                {"Host": "data.usajobs.gov", "User-Agent": m, "Authorization-Key": k})
        res = []
        for it in d["SearchResult"]["SearchResultItems"]:
            o = it["MatchedObjectDescriptor"]
            res.append(job("usajobs", it["MatchedObjectId"], "us", o["PositionTitle"], o["OrganizationName"],
                           o["PositionLocationDisplay"], o["PositionURI"], o.get("QualificationSummary"), o["PublicationStartDate"], kind="gov"))
        return res
    except Exception as e: print("usajobs", e); return []

def francetravail():
    i, s = os.environ.get("FRANCE_TRAVAIL_ID"), os.environ.get("FRANCE_TRAVAIL_SECRET")
    if not (i and s): return []
    try:
        body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": i, "client_secret": s,
                                       "scope": "api_offresdemploiv2 o2dsoffre"}).encode()
        t = get("https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=/partenaire",
                {"Content-Type": "application/x-www-form-urlencoded"}, body)["access_token"]
        d = get("https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search?range=0-49&sort=1",
                {"Authorization": "Bearer " + t})
        return [job("francetravail", r["id"], "fr", r["intitule"], r.get("entreprise", {}).get("nom"),
                    r.get("lieuTravail", {}).get("libelle"),
                    r.get("origineOffre", {}).get("urlOrigine") or f"https://candidat.francetravail.fr/offres/recherche/detail/{r['id']}",
                    r.get("description"), r.get("dateCreation")) for r in d.get("resultats", [])]
    except Exception as e: print("francetravail", e); return []

def arbeitnow():   # no key needed, German jobs
    try:
        return [job("arbeitnow", r["slug"], "de", r["title"], r["company_name"], r.get("location"), r["url"],
                    r.get("description"), r.get("created_at"), r.get("remote", False))
                for r in get("https://www.arbeitnow.com/api/job-board-api")["data"][:60]]
    except Exception as e: print("arbeitnow", e); return []

def remotive():    # no key needed; keep the link back to the source
    try:
        return [job("remotive", r["id"], "remote", r["title"], r["company_name"], r.get("candidate_required_location"),
                    r["url"], r.get("description"), r.get("publication_date"), True)
                for r in get("https://remotive.com/api/remote-jobs?limit=60")["jobs"]]
    except Exception as e: print("remotive", e); return []

UA = {"User-Agent": "JobviaBot/1.0 (job aggregator; contact via site)"}
def raw(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()

def rss(url, sec, src, loc="", remote=False, split=False, cc=None):
    out = []
    try:
        for it in ET.fromstring(raw(url)).iter("item"):
            g = lambda t: (it.findtext(t) or "")
            title, link, comp = g("title"), g("link"), (g("author") or src)
            if split and ": " in title: comp, title = title.split(": ", 1)
            try: d = email.utils.parsedate_to_datetime(g("pubDate")).date().isoformat()
            except Exception: d = None
            j = job(src, link, sec, title, comp, loc, link, g("description"), d, remote)
            if j:
                if cc: j["cc"] = cc
                out.append(j)
    except Exception as e: print("rss", src, e)
    return out

def gov():
    out = []
    for url, name, cc, loc in GOV_FEEDS: out += rss(url, "gov", name, loc, cc=cc)[:40]
    return out

def wwr(): return rss("https://weworkremotely.com/remote-jobs.rss", "remote", "WeWorkRemotely", "Worldwide", True, True)[:60]

def remoteok():
    try:
        return [job("RemoteOK", r["id"], "remote", r["position"], r["company"], r.get("location") or "Worldwide", r["url"],
                    r.get("description"), r.get("date"), True) for r in get("https://remoteok.com/api", UA)[1:]]
    except Exception as e: print("remoteok", e); return []

def jobicy():
    try:
        return [job("Jobicy", r["id"], "remote", r["jobTitle"], r["companyName"], r.get("jobGeo"), r["url"],
                    r.get("jobExcerpt"), r.get("pubDate"), True) for r in get("https://jobicy.com/api/v2/remote-jobs?count=50", UA)["jobs"]]
    except Exception as e: print("jobicy", e); return []

def himalayas():
    try:
        return [job("Himalayas", r.get("guid") or r["title"], "remote", r["title"], r.get("companyName"),
                    ", ".join(r.get("locationRestrictions") or []) or "Worldwide", r.get("applicationLink") or r.get("guid"),
                    r.get("excerpt") or r.get("description"), r.get("pubDate"), True) for r in get("https://himalayas.app/jobs/api?limit=20", UA)["jobs"]]
    except Exception as e: print("himalayas", e); return []

def workingnomads():
    try:
        return [job("WorkingNomads", r["url"], "remote", r["title"], r.get("company_name"), r.get("location") or "Worldwide",
                    r["url"], r.get("description"), r.get("pub_date"), True) for r in get("https://www.workingnomads.com/api/exposed_jobs/", UA)[:50]]
    except Exception as e: print("workingnomads", e); return []


# ---- company career boards, no key needed (Greenhouse / Lever / Ashby public APIs) ----
ISO2SEC = {"US": "us", "GB": "gb", "UK": "gb", "CA": "ca", "FR": "fr", "DE": "de", "ES": "es", "SA": "sa", "AE": "ae"}
def ats_job(src, sid, title, company, loc, url, desc, posted, remote=False, iso=None):
    c = ISO2SEC.get((iso or "").upper())
    cs = [c] if c else detect_ccs(loc)
    rem = bool(remote) or "remote" in (loc or "").lower()
    if cs and not (rem and len(cs) > 1): sec = cs[0]
    elif rem: sec = "remote"
    else: return None                     # a country we do not cover
    j = job(src, sid, sec, title, company, loc, url, desc, posted, rem)
    if j: j["ccs"] = cs
    return j

def _greenhouse(t):
    return [ats_job("greenhouse", f"{t}:{r['id']}", r["title"], r.get("company_name") or t.title(),
                    (r.get("location") or {}).get("name"), r["absolute_url"], r.get("content"),
                    r.get("first_published") or r.get("updated_at"))
            for r in get(f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs?content=true")["jobs"]]

def _lever(t):
    out = []
    for r in get(f"https://api.lever.co/v0/postings/{t}?mode=json"):
        cat = r.get("categories") or {}
        out.append(ats_job("lever", f"{t}:{r['id']}", r["text"], t.title(),
                           cat.get("location") or ", ".join(cat.get("allLocations") or []), r.get("hostedUrl"),
                           r.get("descriptionPlain"), (r.get("createdAt") or 0) / 1000 or None,
                           r.get("workplaceType") == "remote", r.get("country")))
    return out

def _ashby(t):
    out = []
    for r in get(f"https://api.ashbyhq.com/posting-api/job-board/{t}")["jobs"]:
        if r.get("isListed") is False: continue
        iso = ((r.get("address") or {}).get("postalAddress") or {}).get("addressCountry")
        out.append(ats_job("ashby", f"{t}:{r['id']}", r["title"], t.title(), r.get("location"), r.get("jobUrl"),
                           r.get("descriptionPlain"), r.get("publishedAt"), bool(r.get("isRemote")),
                           iso if iso and len(iso) == 2 else None))
    return out

_ATS = None
def ats_all():
    global _ATS
    if _ATS is None:
        from concurrent.futures import ThreadPoolExecutor
        def run(a):
            try: return a[0](a[1])
            except Exception as e: print("ats skip", a[1], str(e)[:70]); return []
        tasks = [(_greenhouse, t) for t in GREENHOUSE] + [(_lever, t) for t in LEVER] + [(_ashby, t) for t in ASHBY]
        with ThreadPoolExecutor(8) as ex: res = list(ex.map(run, tasks))
        _ATS = [j for r in res for j in r if j]
    return _ATS

def _ats_sec(sec):
    return lambda: sorted([j for j in ats_all() if j["section"] == sec], key=lambda j: j["posted"], reverse=True)


# ---- automatic translation of ads (optional: needs GEMINI_API_KEY; without it the ads stay in their own language) ----
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODELS = list(dict.fromkeys([m for m in (os.environ.get("GEMINI_MODEL", "gemini-flash-latest"), "gemini-2.5-flash", "gemini-2.0-flash") if m]))
_GM = [0]                                                           # model currently in use (falls back if one is not found)
TRANSLATE_LIMIT = int(os.environ.get("TRANSLATE_LIMIT", "60"))      # jobs translated per run (old jobs are filled in over time)
TR_LANGS = ("en", "fr", "de", "es", "ar")

def gemini_json(prompt):
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}).encode()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODELS[_GM[0]]}:generateContent?key={GEMINI_KEY}"
    r = get(url, headers={"Content-Type": "application/json", "User-Agent": "JobviaBot/1.0"}, data=body)
    return json.loads(r["candidates"][0]["content"]["parts"][0]["text"])

def tr_need(j):
    src = jlang(j)
    have = j.get("tr") or {}
    return [l for l in TR_LANGS if l != src and l not in have]

def translate_gemini(db):
    todo = sorted([j for j in db if tr_need(j) and j.get("tr_try", 0) < 3], key=lambda j: j["posted"], reverse=True)[:TRANSLATE_LIMIT]
    print(f"translate: key found, {len(todo)} jobs to translate, model {GEMINI_MODELS[_GM[0]]}")
    done, fails, i = 0, 0, 0
    while i < len(todo):
        batch = todo[i:i + 4]
        items = {j["id"]: {"title": j["title"], "text": (j.get("desc") or "")[:500], "translate_to": tr_need(j)} for j in batch}
        prompt = ("Translate these job ads. For every id return the title and the text translated into each language listed in "
                  "translate_to (en=English, fr=French, de=German, es=Spanish, ar=Arabic). Keep company names, product names and "
                  "technologies unchanged and add nothing. Return ONLY JSON shaped like "
                  '{"<id>": {"<code>": {"t": "<title>", "d": "<text>"}}}.\n' + json.dumps(items, ensure_ascii=False))
        try:
            out = gemini_json(prompt)
        except urllib.error.HTTPError as e:
            try: msg = e.read().decode("utf-8", "ignore")[:160].replace("\n", " ")
            except Exception: msg = ""
            print("translate http", e.code, msg)
            if e.code in (400, 401, 403, 429) : break                # bad key / blocked / quota: stop, no point in repeating
            if e.code == 404 and _GM[0] + 1 < len(GEMINI_MODELS):
                _GM[0] += 1; print("translate: model not found, trying", GEMINI_MODELS[_GM[0]]); continue
            fails += 1
            if fails >= 2: break
            i += 4; continue
        except Exception as e:
            print("translate error", str(e)[:80]); fails += 1
            if fails >= 3: break
            i += 4; continue
        fails = 0
        for j in batch:
            res = out.get(j["id"]) if isinstance(out, dict) else None
            tr = j.setdefault("tr", {})
            if isinstance(res, dict):
                for l in tr_need(j):
                    v = res.get(l)
                    if isinstance(v, dict) and isinstance(v.get("t"), str) and v["t"].strip():
                        tr[l] = {"t": clean(v["t"], 160), "d": clean(v["d"], 700) if isinstance(v.get("d"), str) else ""}
            if tr: done += 1
            else: del j["tr"]
            if tr_need(j): j["tr_try"] = j.get("tr_try", 0) + 1     # only a real answer that lacks a language counts as a try
        i += 4
        time.sleep(4)                                                # stay under the free-tier request rate
    print(f"translate: done, {done} jobs translated")
    return done


# ---- free translation, no key and nothing to install: tries Google Translate's public endpoint, then MyMemory ----
FREE_DELAY = float(os.environ.get("TRANSLATE_DELAY", "0.6"))        # seconds between requests (be gentle with free services)
_OFF = set()                                                        # engines that blocked us during this run
class EnginesDown(Exception): pass

def _chunks(text, n=400):
    parts, cur = [], ""
    for sent in re.split(r"(?<=[.!?؟])\s+", text):
        while len(sent) > n:                                        # a very long sentence: cut it
            if cur: parts.append(cur); cur = ""
            parts.append(sent[:n]); sent = sent[n:]
        if len(cur) + len(sent) + 1 > n and cur: parts.append(cur); cur = sent
        else: cur = (cur + " " + sent).strip()
    if cur: parts.append(cur)
    return parts

def _google(text, tgt):
    url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&dt=t&tl=" + tgt + "&q=" + urllib.parse.quote(text)
    r = get(url, headers={"User-Agent": "Mozilla/5.0 (compatible; JobviaBot/1.0)"})
    out = "".join(seg[0] for seg in r[0] if seg and seg[0])
    if not out: raise ValueError("empty answer")
    return out

def _mymemory(text, tgt):
    out = []
    for c in _chunks(text, 400):                                    # MyMemory accepts at most ~500 characters per request
        r = get("https://api.mymemory.translated.net/get?langpair=Autodetect%7C" + tgt + "&q=" + urllib.parse.quote(c))
        t = (r.get("responseData") or {}).get("translatedText") or ""
        if r.get("responseStatus") not in (200, "200") or "MYMEMORY WARNING" in t.upper() or not t:
            raise urllib.error.HTTPError("mymemory", 429, "quota", {}, None)
        out.append(t)
        time.sleep(FREE_DELAY)
    return " ".join(out)

FREE_ENGINES = [("google", _google), ("mymemory", _mymemory)]

def tr_text(text, tgt):
    """translate one piece of text; an engine that blocks us is switched off for the rest of the run"""
    if not text: return ""
    for name, fn in FREE_ENGINES:
        if name in _OFF: continue
        try:
            return fn(text, tgt)
        except urllib.error.HTTPError as e:
            print("translate", name, "http", e.code)
            if e.code in (400, 403, 429): _OFF.add(name)
        except Exception as e:
            print("translate", name, "error", str(e)[:60])
            _OFF.add(name) if "Expecting value" in str(e) else None     # an HTML page instead of JSON = blocked
    raise EnginesDown()

def translate_free(db):
    todo = sorted([j for j in db if tr_need(j) and j.get("tr_try", 0) < 3], key=lambda j: j["posted"], reverse=True)[:TRANSLATE_LIMIT]
    print(f"translate: free engines (google, mymemory), {len(todo)} jobs to translate")
    done = 0
    for j in todo:
        text = (j.get("desc") or "")[:500]
        tr = j.setdefault("tr", {})
        try:
            for l in tr_need(j):
                t = tr_text(j["title"], l)
                time.sleep(FREE_DELAY)
                d = tr_text(text, l)
                time.sleep(FREE_DELAY)
                if t.strip(): tr[l] = {"t": clean(t, 160), "d": clean(d, 700)}
        except EnginesDown:
            print("translate: the free engines are blocked right now, will try again next run")
            if not tr: j.pop("tr", None)
            break
        if tr: done += 1
        else: j.pop("tr", None); j["tr_try"] = j.get("tr_try", 0) + 1
    print(f"translate: done, {done} jobs translated")
    return done

def translate_missing(db):
    """Gemini only if someone sets GEMINI_API_KEY; otherwise the free engines above (no key needed)"""
    _OFF.clear()
    return translate_gemini(db) if GEMINI_KEY else translate_free(db)

def fetch_main():
    os.makedirs('data', exist_ok=True)
    db = json.load(open(DB)) if os.path.exists(DB) else []
    cutoff = (TODAY - datetime.timedelta(days=EXPIRE_DAYS)).isoformat()
    removed = [j["id"] for j in db if j["first_seen"] < cutoff]
    db = [j for j in db if j["first_seen"] >= cutoff]
    known = {j["id"] for j in db}
    srcs = [usajobs, francetravail, adzuna, arbeitnow, remotive, gov, wwr, remoteok, jobicy, himalayas, workingnomads] \
           + [_ats_sec(c) for c in ("us", "gb", "ca", "fr", "de", "es", "sa", "ae")]
    lists = [[j for j in src() if j and j["id"] not in known and j["company"].lower() not in BLOCK] for src in srcs]
    cnt, seen = {}, {(j["company"].lower(), j["title"].lower()) for j in db}
    def keys(j):
        c = j["company"].lower()
        return ("c", c), ("t", c, j["title"].split(" - ")[0].strip().lower())
    for j in db:
        if kind_of(j) == "company":
            for k in keys(j): cnt[k] = cnt.get(k, 0) + 1
    def allowed(j):
        if (j["company"].lower(), j["title"].lower()) in seen: return False
        if kind_of(j) != "company" or j["company"] == "-": return True
        c, t = keys(j)
        return cnt.get(c, 0) < MAX_PER_COMPANY and cnt.get(t, 0) < MAX_PER_TITLE
    added = []
    while len(added) < DAILY_LIMIT and any(lists):          # round-robin so every source gets a share
        for l in lists:
            while l and len(added) < DAILY_LIMIT:
                j = l.pop(0)
                if allowed(j):
                    added.append(j); seen.add((j["company"].lower(), j["title"].lower()))
                    if kind_of(j) == "company":
                        for k in keys(j): cnt[k] = cnt.get(k, 0) + 1
                    break
    db = added + db
    translate_missing(db)
    json.dump(db, open(DB, "w"), ensure_ascii=False, indent=1)
    json.dump({"added": [j["id"] for j in added], "removed": removed}, open("data/changes.json", "w"))
    print(f"added {len(added)}, removed {len(removed)}, total {len(db)}")


# ======================= BUILD =======================
def slug(j):
    s = re.sub(r"[^a-z0-9]+", "-", j["title"].lower()).strip("-")[:60] or "job"
    return f"{s}-{j['id']}"
def jurl(j): return f"/jobs/{j['section']}/{slug(j)}.html"
def write(path, content):
    p = os.path.join(OUT, path.lstrip("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(content)

LANGL = {"es": "Idioma", "en": "Language", "fr": "Langue", "de": "Sprache", "ar": "اللغة"}
MENU = {"es": "Menú", "en": "Menu", "fr": "Menu", "de": "Menü", "ar": "القائمة"}
COUNTS = {}
LANGOF = {}
FTYPES = [("all", "f_all"), ("company", "f_company"), ("gov", "f_gov"), ("remote", "f_remote"), ("intern", "f_intern")]
CORDER = ("us", "gb", "ca", "fr", "de", "es", "sa", "ae")
SEARCH = {"es": "/es/search/", "en": "/search/", "fr": "/fr/search/", "de": "/de/search/", "ar": "/ar/search/"}
MAGNIFIER = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'

def lp(lang): return "" if lang == "en" else "/" + lang        # prefix for home / search / static pages
def spath(name, lang): return f"{lp(lang)}/{name}.html"
def jlink(j, lang):      # job page in the visitor's language (primary page keeps the section's own language)
    return jurl(j) if SECTIONS[j["section"]][1] == lang else "/" + lang + jurl(j)
def slink(s, lang): return f"/jobs/{s}/" if SECTIONS[s][1] == lang else f"/{lang}/jobs/{s}/"

def sq(lang, **kw):
    q = "&".join(f"{k}={v}" for k, v in kw.items() if v)
    return SEARCH[lang] + ("?" + q if q else "")

# ---- language of an ad (the ad text itself is never translated) ----
SWS = {l: set(w.split()) for l, w in {
 "en": "the and of to in for with you our we is are will a an on as be your this that from or by at",
 "de": "und der die das mit für wir sie ein eine von zu im den als bei auf ihre werden ist sich auch nicht",
 "fr": "et le la les de des pour vous nous avec une un du dans sur est en au notre être ou que",
 "es": "el los las para con una por del que y su como más",
 "pt": "para com uma não você da dos das em os mais",
 "it": "per con della nel gli il lo che di un una sono"}.items()}
def jlang(j):
    t = j["title"] + " " + (j.get("desc") or "")[:500]
    if len(re.findall(r"[\u0600-\u06FF]", t)) > 0.25 * max(len(t), 1): return "ar"
    w = re.findall(r"[a-zà-ÿäöüß']+", t.lower())
    sc = {l: sum(1 for x in w if x in st) for l, st in SWS.items()}
    best = max(sc, key=sc.get)
    return best if sc[best] >= 3 else "en"

def tdisp(j, lang):
    """(title, description, translated?) in the visitor's language when a translation exists"""
    tr = (j.get("tr") or {}).get(lang)
    if tr and lang != LANGOF.get(j["id"], "en"):
        return tr["t"], (tr.get("d") or j["desc"]), True
    return j["title"], j["desc"], False

def av(j):
    c = (j["company"] or "?").strip() or "?"
    return c[0].upper(), sum(ord(x) for x in c) % 360

def ago(p, lang):
    try: n = (TODAY - datetime.date.fromisoformat(p)).days
    except Exception: return p
    return T[lang]["today"] if n <= 0 else T[lang]["yesterday"] if n == 1 else p

def tags(j, lang):
    t = T[lang]; out = ""
    if j["remote"] or j["section"] == "remote": out += f'<span class="tg r">{E(t["f_remote"])}</span>'
    if kind_of(j) == "gov": out += f'<span class="tg g">{E(t["f_gov"])}</span>'
    if is_intern(j): out += f'<span class="tg i">{E(t["f_intern"])}</span>'
    return out + f'<span class="tg l">{LANGOF.get(j["id"], "en").upper()}</span>'

def rows(jobs, lang):
    h = ""
    for j in jobs:
        ch, hue = av(j)
        h += (f'<a class="job" href="{jlink(j, lang)}"><span class="av" style="--h:{hue}">{E(ch)}</span>'
              f'<span class="jb"><span class="jt" dir="auto">{E(tdisp(j, lang)[0])}</span><span class="jm"><span dir="auto">{E(j["company"])}</span>'
              f'<span dir="auto">{SECTIONS[j["section"]][0]} {E(j["location"])}</span></span></span>'
              f'<span class="jr"><span class="tgs">{tags(j, lang)}</span><time datetime="{j["posted"]}">{ago(j["posted"], lang)}</time></span></a>')
    return h

def listattrs(lang):
    t = T[lang]
    return (f'data-none="{E(t["none"])}" data-hint="{E(t["hint"])}" data-res="{E(t["results"])}" data-today="{E(t["today"])}" '
            f'data-yest="{E(t["yesterday"])}" data-tr="{E(t["f_remote"])}" data-tg="{E(t["f_gov"])}" data-ti="{E(t["f_intern"])}"')

def drawer_html(lang, swap=None):
    t = T[lang]; th = THEME[lang]
    langs = ""
    for l in LANGS:
        cur = ' aria-current="true"' if l == lang else ""
        langs += f'<a href="{(swap or HOME).get(l, HOME[l])}" hreflang="{l}" lang="{l}"{cur}>{LANGNAME[l]}</a>'
    ftypes = "".join(f'<a href="{sq(lang, f=(k if k != "all" else ""))}">{E(t[n])}</a>' for k, n in FTYPES)
    countries = "".join(f'<a href="{slink(s, lang)}"><span>{SECTIONS[s][0]}</span>{E(NAMES[s][lang])}<i>{COUNTS.get(s) or ""}</i></a>' for s in SECTIONS)
    theme = "".join(f'<button type="button" data-mode="{m}" aria-pressed="false">{E(n)}</button>' for m, n in (("auto", th[1]), ("light", th[2]), ("dark", th[3])))
    return f'''<aside class="drawer" id="drawer" aria-label="{MENU[lang]}"><div class="dhead"><span>Jobvia</span><button class="close" type="button" data-close aria-label="{E(t["close"])}">×</button></div>
<details><summary>🌐 {LANGL[lang]}<em>{lang.upper()}</em></summary><div class="sub">{langs}</div></details>
<details open><summary>🗂️ {E(t["filters"])}<em></em></summary><div class="sub">{ftypes}</div></details>
<details><summary>📍 {E(t["browse"])}<em></em></summary><div class="sub">{countries}</div></details>
<details><summary>🎨 {E(th[0])}<em></em></summary><div class="seg">{theme}</div></details>
<details><summary>ℹ️ {E(MORE[lang])}<em></em></summary><div class="sub"><a href="{spath("about", lang)}">{E(t["about"])}</a><a href="{spath("contact", lang)}">{E(t["contact"])}</a><a href="{spath("privacy", lang)}">{E(t["privacy"])}</a></div></details>
<a class="btn" href="{spath("advertise", lang)}">{E(t["post"])}</a></aside>'''

def spanel(lang):
    t = T[lang]
    def grp(key, title, items):
        b = "".join(f'<button type="button" class="chip" data-pg="{key}" data-pv="{v}" aria-pressed="false">{E(lb)}</button>' for v, lb in items)
        return f'<p class="sh">{E(title)}</p><div class="chips wrap">{b}</div>'
    types = [(k, t[n]) for k, n in FTYPES if k != "all"]
    tm = [(v, t["t" + v]) for v in ("1", "3", "7", "30")]
    ctr = [(c, SECTIONS[c][0] + " " + NAMES[c][lang]) for c in CORDER]
    lg = [(l, l.upper()) for l in ("en", "de", "fr", "es", "ar")]
    hid = "".join(f'<input type="hidden" name="{n}" disabled>' for n in ("f", "t", "c", "l"))
    return (f'<div class="spanel" hidden>{hid}<div class="sg" data-seeall="{E(t["seeall"])}" data-sug="{E(t["sug"])}"></div>'
            + grp("f", t["jtype"], types) + grp("t", t["when"], tm) + grp("c", t["ctry"], ctr) + grp("l", t["adlang"], lg)
            + f'<div class="sbar"><button type="submit" class="btn sgo" data-label="{E(t["showres"])}">{E(t["showres"])}</button>'
              f'<button type="button" class="clear sclr">{E(t["clear"])}</button></div></div>')

LANG_JS = ("<script>(function(){try{var c=document.documentElement.lang,p=localStorage.getItem('jv-lang');"
           "if(!p&&location.pathname==='/'&&!location.search){var n=(navigator.language||'').slice(0,2).toLowerCase();if(n&&n!=='en')p=n}"
           "if(p&&p!==c){var a=document.querySelector('.drawer a[hreflang=\"'+p+'\"]');if(a)location.replace(a.getAttribute('href')+location.search)}}catch(e){}})()</script>")

def layout(lang, title, desc, body, path, ld="", alts=None, noindex=False, canon=None, swap=None):
    t = T[lang]; d = "rtl" if lang == "ar" else "ltr"
    hl = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{u}">' for l, u in (alts or {}).items())
    rb = '<meta name="robots" content="noindex,follow">' if noindex else ""
    return f'''<!doctype html><html lang="{lang}" dir="{d}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">{rb}
<title>{E(title)}</title><meta name="description" content="{E(desc[:158])}">
<link rel="canonical" href="{SITE}{canon or path}">{hl}
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc[:158])}"><meta property="og:type" content="website">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230B1530'/%3E%3Cpath d='M7 22 16 9l9 13' fill='none' stroke='%23FFB547' stroke-width='3'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&family=Cairo:wght@400;700;900&display=swap" rel="stylesheet">
{ADS}{THEME_JS}<link rel="stylesheet" href="/style.css">{ld}</head><body data-home="{HOME[lang]}">
<header class="top"><a class="logo" href="{HOME[lang]}"><svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#FFB547"/><path d="M7 22 16 9l9 13" fill="none" stroke="#0B1530" stroke-width="3"/></svg><span>Jobvia</span></a>
<form class="hsearch" role="search" action="{SEARCH[lang]}" method="get">{MAGNIFIER}<input class="hq" type="search" name="q" placeholder="{E(t["search"])}" aria-label="{E(t["search"])}" autocomplete="off" enterkeyhint="search">{spanel(lang)}</form>
<div class="hright"><a class="btn desk" href="{spath("advertise", lang)}">{E(t["post"])}</a>
<button class="burger" type="button" aria-label="{MENU[lang]}" aria-expanded="false" aria-controls="drawer"><span></span><span></span><span></span></button></div></header>
<div class="scrim" data-close></div>
{drawer_html(lang, swap)}
{LANG_JS}
<main>{body}</main>
<footer><div>© {TODAY_S[:4]} Jobvia</div><div><a href="{spath("about", lang)}">{t["about"]}</a><a href="{spath("contact", lang)}">{t["contact"]}</a><a href="{spath("advertise", lang)}">{t["post"]}</a><a href="{spath("privacy", lang)}">{t["privacy"]}</a></div></footer>
<script src="/app.js" defer></script></body></html>'''

def hero_art():
    cx, cy = 260, 150
    def ell(rx, ry, rev=False):
        sw = 0 if rev else 1
        return f"M{cx-rx} {cy} a{rx} {ry} 0 1 {sw} {2*rx} 0 a{rx} {ry} 0 1 {sw} {-2*rx} 0"
    flags = ["🇺🇸", "🇬🇧", "🇨🇦", "🇫🇷", "🇩🇪", "🇪🇸", "🇸🇦", "🇦🇪", "🌍"]
    def nodes(group, pid, dur):
        out = ""
        for i, f in enumerate(group):
            begin = -(dur * i / len(group))
            out += (f'<g><circle class="nd" r="19"/><text y="7" text-anchor="middle" font-size="19">{f}</text>'
                    f'<animateMotion dur="{dur}s" begin="{begin:.2f}s" repeatCount="indefinite"><mpath href="#{pid}"/></animateMotion></g>')
        return out
    def card(x, y, cls):
        return (f'<g class="fc {cls}"><g transform="translate({x} {y})"><rect class="fcard" width="104" height="48" rx="10"/>'
                f'<circle class="fav" cx="20" cy="24" r="9"/><rect class="fl1" x="38" y="14" width="52" height="7" rx="3.5"/>'
                f'<rect class="fl1" x="38" y="28" width="34" height="7" rx="3.5"/></g></g>')
    return (f'<svg viewBox="0 0 520 300" role="img" aria-hidden="true"><defs><path id="oA" d="{ell(118, 46)}"/><path id="oB" d="{ell(206, 96, True)}"/></defs>'
            f'<path class="orb" d="{ell(118, 46)}"/><path class="orb" d="{ell(206, 96, True)}"/>'
            f'<circle class="pulse" cx="{cx}" cy="{cy}" r="30"><animate attributeName="r" values="30;130" dur="4s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.55;0" dur="4s" repeatCount="indefinite"/></circle>'
            f'<circle class="pulse" cx="{cx}" cy="{cy}" r="30"><animate attributeName="r" values="30;130" dur="4s" begin="2s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0.55;0" dur="4s" begin="2s" repeatCount="indefinite"/></circle>'
            f'<rect x="{cx-28}" y="{cy-28}" width="56" height="56" rx="14" fill="#FFB547"/><path d="M{cx-16} {cy+10} {cx} {cy-14} {cx+16} {cy+10}" fill="none" stroke="#0B1530" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
            f'{nodes(flags[:3], "oA", 16)}{nodes(flags[3:], "oB", 28)}'
            f'{card(8, 14, "a")}{card(404, 24, "b")}{card(396, 236, "c")}{card(18, 232, "b")}</svg>')

def stats(lang):
    t = T[lang]
    return (f'<div class="stats"><div><b>{len(JOBS):,}</b><span>{E(t["st_jobs"])}</span></div>'
            f'<div><b>{len(CORDER)}</b><span>{E(t["st_ctry"])}</span></div><div><b>✓</b><span>{E(t["st_upd"])}</span></div></div>')

def chips(lang, cur=None):
    t = T[lang]
    a = "".join(f'<a class="chip" href="{sq(lang, f=k, c=cur)}">{E(t[n])}</a>' for k, n in FTYPES if k != "all")
    c = ""
    if cur:
        c = '<span class="sepv"></span>' + "".join(f'<a class="chip{" on" if s == cur else ""}" href="{slink(s, lang)}">{SECTIONS[s][0]} {E(NAMES[s][lang])}<i>{COUNTS.get(s) or ""}</i></a>' for s in CORDER)
    return f'<div class="chips">{a}{c}</div>'

def country_cards(lang):
    t = T[lang]
    h = "".join(f'<a class="cc" href="{slink(s, lang)}"><span class="fl">{SECTIONS[s][0]}</span><b>{E(NAMES[s][lang])}</b><i>{COUNTS.get(s) or 0}</i></a>' for s in list(CORDER) + ["remote", "gov"])
    return f'<section><h2>{E(t["browse"])}</h2><div class="cgrid">{h}</div></section>'

def listbox(lang, jobs):
    return f'<div class="list" {listattrs(lang)}>{rows(jobs, lang) or "<p class=none>" + T[lang]["none"] + "</p>"}</div>'

def home(lang):
    t = T[lang]; by = sorted(JOBS, key=lambda j: j["posted"], reverse=True)
    body = f'''<section class="hero"><div class="ht"><h1>{t["h1"]}</h1><p>{t["sub"]}</p>{stats(lang)}</div><div class="art">{hero_art()}</div></section>
{chips(lang)}
{country_cards(lang)}
<section><h2>{t["latest"]}</h2>{listbox(lang, by[:60])}</section>'''
    write(HOME[lang] + "index.html", layout(lang, f"Jobvia - {t['tag']}", t["sub"] + " " + t["tag"], body, HOME[lang],
          alts={l: HOME[l] for l in LANGS}))

def search_page(lang):
    t = T[lang]
    def grp(key, title, items):
        b = "".join(f'<button type="button" class="chip" data-g="{key}" data-v="{v}" aria-pressed="false">{E(lb)}</button>' for v, lb in items)
        return f'<div class="fg"><h3>{E(title)}</h3><div class="chips wrap">{b}</div></div>'
    types = [("", t["f_all"])] + [(k, t[n]) for k, n in FTYPES if k != "all"]
    ctr = [("", t["any"])] + [(s, SECTIONS[s][0] + " " + NAMES[s][lang]) for s in CORDER]
    tm = [("", t["any"])] + [(v, t["t" + v]) for v in ("1", "3", "7", "30")]
    lg = [("", t["any"]), ("en", "EN"), ("de", "DE"), ("fr", "FR"), ("es", "ES"), ("ar", "AR")]
    body = f'''<section class="hero small"><h1>{E(t["sh1"])}</h1></section>
<div class="sgrid"><aside class="fpanel">{grp("f", t["jtype"], types)}{grp("t", t["when"], tm)}{grp("c", t["ctry"], ctr)}{grp("l", t["adlang"], lg)}<button type="button" class="clear">{E(t["clear"])}</button></aside>
<div class="sres"><p class="cnt" aria-live="polite"></p><div class="list" id="res" {listattrs(lang)}></div><button type="button" class="btn more" hidden>{E(t["showmore"])}</button></div></div>'''
    write(SEARCH[lang] + "index.html", layout(lang, f"{t['sh1']} - Jobvia", t["tag"], body, SEARCH[lang], noindex=True, swap=SEARCH))

def jobld(j):
    cc = j.get("cc") or CC.get(j["section"], "US")
    ld = {"@context": "https://schema.org", "@type": "JobPosting", "title": j["title"],
          "description": j["desc"] or j["title"], "datePosted": j["posted"],
          "validThrough": (datetime.date.fromisoformat(j["first_seen"]) + datetime.timedelta(days=EXPIRE_DAYS)).isoformat() + "T23:59:59",
          "hiringOrganization": {"@type": "Organization", "name": j["company"]},
          "directApply": False, "url": SITE + jurl(j)}
    if j["remote"] or j["section"] == "remote":
        ld["jobLocationType"] = "TELECOMMUTE"; ld["applicantLocationRequirements"] = {"@type": "Country", "name": j["location"] or "Worldwide"}
    else:
        ld["jobLocation"] = {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": j["location"], "addressCountry": cc}}
    return '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>"

SPECIAL = {
 "remote": {"en": "Remote jobs", "fr": "Offres en télétravail", "de": "Remote-Jobs", "es": "Empleos remotos", "ar": "وظائف عن بعد"},
 "gov": {"en": "Government & public sector jobs", "fr": "Offres du secteur public", "de": "Jobs im öffentlichen Dienst", "es": "Empleos del sector público", "ar": "وظائف حكومية وقطاع عام"},
}
def stitle(s, lang): return SPECIAL[s][lang] if s in SPECIAL else f"{T[lang]['all']} {NAMES[s][lang]}"

def sections():
    for s, (flag, seclang) in SECTIONS.items():
        js = sorted([j for j in JOBS if s in sc_of(j)], key=lambda j: j["posted"], reverse=True)
        primary = f"/jobs/{s}/"
        swap_s = {l: slink(s, l) for l in LANGS}
        for lang in LANGS:                                   # the list page exists in every language
            t = T[lang]; name = NAMES[s][lang]; path = slink(s, lang)
            body = f'''<section class="hero small"><h1>{flag} {E(stitle(s, lang))}</h1><p>{t["sub"]}</p></section>
{chips(lang, s)}
<section>{listbox(lang, js[:400])}</section>'''
            write(path + "index.html", layout(lang, f"{stitle(s, lang)} - Jobvia", f"{stitle(s, lang)}. {t['tag']}", body, path, canon=primary, swap=swap_s))
        for j in js:
            if j["section"] != s: continue                      # remote jobs shown on a country page keep their own page
            rel = "noopener" if j["source"] in ATTR else "nofollow noopener"
            swap_j = {l: jlink(j, l) for l in LANGS}
            for lang in LANGS:                                   # ...and so does every job page, so the language never changes
                t = T[lang]; name = NAMES[s][lang]; path = jlink(j, lang)
                ti, de, tr_on = tdisp(j, lang)
                trn = f'<p class="srcline">{E(t["tr_note"])} {E(t["tr_orig"])}: {E(j["title"])}</p>' if tr_on else ""
                src = f'<p class="srcline">{E(t["source"])}: <a href="{E(j["url"])}" target="_blank" rel="noopener">{E(j["source"])}</a></p>' if j["source"] in ATTR else ""
                b = f'''<article class="post"><a class="back" href="{slink(s, lang)}">← {E(name)}</a><h1 dir="auto">{E(ti)}</h1>
<dl><dt>{t["company"]}</dt><dd>{E(j["company"])}</dd><dt>{t["where"]}</dt><dd>{E(j["location"])}</dd><dt>{t["posted"]}</dt><dd>{j["posted"]}</dd></dl>
<p class="desc" dir="auto">{E(de)}</p>{trn}{src}<a class="btn big" rel="{rel}" target="_blank" href="{E(j["url"])}">{t["apply"]}</a></article>'''
                write(path, layout(lang, f'{ti} - {j["company"]} | Jobvia', de or ti, b, path,
                                   ld=(jobld(j) if lang == seclang else ""), canon=jurl(j), swap=swap_j))

PAGES = {
 "en": dict(about_t="About Jobvia", about_d="How Jobvia collects and checks job listings.",
   about_p="Jobvia lists jobs from employers' public career pages, government job boards and established job APIs. We link every listing to the original application page and remove listings after {days} days. We never ask candidates for money.",
   contact_t="Contact", contact_d="Contact Jobvia.", name="Name", email="Email", msg="Message", send="Send message",
   adv_t="Post a job or advertise", adv_d="Prices and request form for employers.", company="Company Name", wemail="Work Email", country="Country", service="Service Required", sendreq="Send request",
   priv_t="Privacy Policy", priv_d="How Jobvia handles data, cookies and ads.",
   priv1="Jobvia does not require an account. We do not collect personal data except what you send through our forms, which we use only to reply to you.",
   priv2="Job listings link to third-party sites with their own privacy policies. Third-party vendors, including Google, may use cookies to serve ads based on your visits to this and other sites. You can opt out of personalised ads in Google Ads Settings.",
   priv3="Contact: ", nf_t="This job is gone", nf_p="Listings expire.", nf_l="Browse current jobs"),
 "fr": dict(about_t="À propos de Jobvia", about_d="Comment Jobvia collecte et vérifie les offres.",
   about_p="Jobvia répertorie des offres issues des pages carrières publiques des employeurs, de sites d'emploi publics et d'API d'emploi reconnues. Chaque offre renvoie vers la page de candidature d'origine et est retirée après {days} jours. Nous ne demandons jamais d'argent aux candidats.",
   contact_t="Contact", contact_d="Contacter Jobvia.", name="Nom", email="E-mail", msg="Message", send="Envoyer le message",
   adv_t="Publier une offre ou faire de la publicité", adv_d="Tarifs et formulaire pour les employeurs.", company="Nom de l'entreprise", wemail="E-mail professionnel", country="Pays", service="Service souhaité", sendreq="Envoyer la demande",
   priv_t="Politique de confidentialité", priv_d="Comment Jobvia gère les données, les cookies et la publicité.",
   priv1="Jobvia ne nécessite aucun compte. Nous ne collectons aucune donnée personnelle, hormis celles que vous envoyez via nos formulaires, utilisées uniquement pour vous répondre.",
   priv2="Les offres renvoient vers des sites tiers qui ont leurs propres politiques de confidentialité. Des prestataires tiers, dont Google, peuvent utiliser des cookies pour diffuser des annonces selon vos visites sur ce site et d'autres. Vous pouvez désactiver les annonces personnalisées dans les paramètres des annonces Google.",
   priv3="Contact : ", nf_t="Cette offre n'existe plus", nf_p="Les offres expirent.", nf_l="Voir les offres actuelles"),
 "de": dict(about_t="Über Jobvia", about_d="Wie Jobvia Stellenanzeigen sammelt und prüft.",
   about_p="Jobvia listet Stellen von öffentlichen Karriereseiten der Arbeitgeber, Behörden-Jobbörsen und etablierten Job-APIs. Jede Anzeige verlinkt auf die ursprüngliche Bewerbungsseite und wird nach {days} Tagen entfernt. Wir verlangen von Bewerbern niemals Geld.",
   contact_t="Kontakt", contact_d="Jobvia kontaktieren.", name="Name", email="E-Mail", msg="Nachricht", send="Nachricht senden",
   adv_t="Stelle ausschreiben oder werben", adv_d="Preise und Anfrageformular für Arbeitgeber.", company="Firmenname", wemail="Geschäftliche E-Mail", country="Land", service="Gewünschte Leistung", sendreq="Anfrage senden",
   priv_t="Datenschutzerklärung", priv_d="Wie Jobvia mit Daten, Cookies und Werbung umgeht.",
   priv1="Jobvia erfordert kein Konto. Wir erheben keine personenbezogenen Daten außer denen, die Sie über unsere Formulare senden und die wir nur zur Beantwortung verwenden.",
   priv2="Stellenanzeigen verlinken auf Seiten Dritter mit eigenen Datenschutzrichtlinien. Drittanbieter, darunter Google, können Cookies verwenden, um Anzeigen auf Basis Ihrer Besuche auf dieser und anderen Seiten auszuspielen. Personalisierte Werbung können Sie in den Google-Anzeigeneinstellungen deaktivieren.",
   priv3="Kontakt: ", nf_t="Diese Stelle gibt es nicht mehr", nf_p="Anzeigen laufen ab.", nf_l="Aktuelle Jobs ansehen"),
 "es": dict(about_t="Acerca de Jobvia", about_d="Cómo Jobvia recopila y verifica las ofertas.",
   about_p="Jobvia muestra ofertas de las páginas de empleo públicas de las empresas, bolsas de trabajo del sector público y API de empleo reconocidas. Cada oferta enlaza con la página de solicitud original y se elimina a los {days} días. Nunca pedimos dinero a los candidatos.",
   contact_t="Contacto", contact_d="Contactar con Jobvia.", name="Nombre", email="Correo electrónico", msg="Mensaje", send="Enviar mensaje",
   adv_t="Publica una oferta o anúnciate", adv_d="Precios y formulario para empleadores.", company="Nombre de la empresa", wemail="Correo de trabajo", country="País", service="Servicio deseado", sendreq="Enviar solicitud",
   priv_t="Política de privacidad", priv_d="Cómo Jobvia gestiona los datos, las cookies y los anuncios.",
   priv1="Jobvia no requiere cuenta. No recopilamos datos personales salvo los que envíes mediante nuestros formularios, que usamos únicamente para responderte.",
   priv2="Las ofertas enlazan con sitios de terceros que tienen sus propias políticas de privacidad. Proveedores externos, incluido Google, pueden usar cookies para mostrar anuncios según tus visitas a este y otros sitios. Puedes desactivar los anuncios personalizados en la configuración de anuncios de Google.",
   priv3="Contacto: ", nf_t="Esta oferta ya no existe", nf_p="Las ofertas caducan.", nf_l="Ver ofertas actuales"),
 "ar": dict(about_t="عن Jobvia", about_d="كيف يجمع Jobvia الوظائف ويتحقق منها.",
   about_p="يعرض Jobvia وظائف من صفحات التوظيف العامة لدى الشركات ومواقع الوظائف الحكومية وواجهات الوظائف الموثوقة. كل إعلان يرتبط بصفحة التقديم الأصلية ويُحذف بعد {days} يوما. لا نطلب من المتقدمين أي مبالغ مالية أبدا.",
   contact_t="تواصل معنا", contact_d="تواصل مع Jobvia.", name="الاسم", email="البريد الإلكتروني", msg="الرسالة", send="إرسال الرسالة",
   adv_t="انشر وظيفة أو أعلن معنا", adv_d="الأسعار ونموذج الطلب لأصحاب العمل.", company="اسم الشركة", wemail="بريد العمل", country="الدولة", service="الخدمة المطلوبة", sendreq="إرسال الطلب",
   priv_t="سياسة الخصوصية", priv_d="كيف يتعامل Jobvia مع البيانات وملفات الارتباط والإعلانات.",
   priv1="لا يتطلب Jobvia إنشاء حساب. لا نجمع بيانات شخصية سوى ما ترسله عبر نماذجنا، ونستخدمه فقط للرد عليك.",
   priv2="إعلانات الوظائف تربط بمواقع أطراف ثالثة لها سياسات خصوصية خاصة بها. قد تستخدم جهات خارجية، منها Google، ملفات تعريف الارتباط لعرض إعلانات بحسب زياراتك لهذا الموقع ومواقع أخرى. يمكنك إيقاف الإعلانات المخصصة من إعدادات إعلانات Google.",
   priv3="للتواصل: ", nf_t="هذه الوظيفة لم تعد متاحة", nf_p="الإعلانات تنتهي مدتها.", nf_l="تصفح الوظائف الحالية"),
}

def pages():
    pr = "".join(f'<div class="price"><b>{n}</b><span>{p}</span><small>{d}</small></div>' for n, p, d in PRICES)
    opts = "".join(f"<option>{n}</option>" for n, _, _ in PRICES)
    for lang in LANGS:
        g = PAGES[lang]
        def put(name, title, desc, body):
            p = spath(name, lang)
            write(p, layout(lang, title, desc, body, p, swap={l: spath(name, l) for l in LANGS}))
        put("about", g["about_t"] + " - Jobvia", g["about_d"], f'<article class="post"><h1>{g["about_t"]}</h1>\n<p>{E(g["about_p"].format(days=EXPIRE_DAYS))}</p></article>')
        put("contact", g["contact_t"] + " - Jobvia", g["contact_d"], f'''<article class="post"><h1>{g["contact_t"]}</h1>
<p>{g["email"]}: <a href="mailto:{E(CONTACT_EMAIL)}">{E(CONTACT_EMAIL)}</a></p>
<form action="https://api.web3forms.com/submit" method="POST"><input type="hidden" name="access_key" value="{E(W3F_KEY)}"><input type="hidden" name="subject" value="Jobvia contact"><input type="checkbox" name="botcheck" style="display:none">
<label>{g["name"]}<input name="name" required></label><label>{g["email"]}<input type="email" name="email" required></label><label>{g["msg"]}<textarea name="message" rows="5" required></textarea></label><button class="btn big">{g["send"]}</button></form></article>''')
        put("advertise", g["adv_t"] + " - Jobvia", g["adv_d"], f'''<article class="post"><h1>{g["adv_t"]}</h1><div class="prices">{pr}</div>
<form action="https://api.web3forms.com/submit" method="POST"><input type="hidden" name="access_key" value="{E(W3F_KEY)}"><input type="hidden" name="subject" value="Jobvia posting request"><input type="checkbox" name="botcheck" style="display:none">
<label>{g["company"]}<input name="company" required></label><label>{g["wemail"]}<input type="email" name="email" required></label>
<label>{g["country"]}<input name="country" required></label><label>{g["service"]}<select name="service">{opts}</select></label>
<label>{g["msg"]}<textarea name="message" rows="5"></textarea></label><button class="btn big">{g["sendreq"]}</button></form></article>''')
        put("privacy", g["priv_t"] + " - Jobvia", g["priv_d"], f'<article class="post"><h1>{g["priv_t"]}</h1>\n<p>{g["priv1"]}</p>\n<p>{g["priv2"]}</p>\n<p>{g["priv3"]}{E(CONTACT_EMAIL)}</p></article>')
    en = PAGES["en"]
    write("/404.html", layout("en", "Page not found - Jobvia", "Page not found.", f'<article class="post"><h1>{en["nf_t"]}</h1><p>{en["nf_p"]} <a href="/">{en["nf_l"]}</a>.</p></article>', "/404.html"))

def seo():
    urls = [h for h in HOME.values()] + [f"/jobs/{s}/" for s in SECTIONS] + [spath(n, l) for l in LANGS for n in ("about", "contact", "advertise", "privacy")] + [jurl(j) for j in JOBS]
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
          "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{TODAY_S}</lastmod></url>" for u in urls) + "</urlset>")
    write("/robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    write("/ads.txt", "google.com, pub-7536212124980971, DIRECT, f08c47fec0942fa0\n")
    write(f"/{INDEXNOW_KEY}.txt", INDEXNOW_KEY)


def build_main():
    global JOBS
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(DB): json.dump([], open(DB, "w"))
    JOBS = json.load(open(os.environ.get("JOBS_FILE", DB)))
    for j in JOBS: j["location"] = short_loc(j["location"])   # tidy old rows that were cut mid-word
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    LANGOF.clear(); LANGOF.update({j["id"]: jlang(j) for j in JOBS})
    COUNTS.clear(); COUNTS.update({sec: sum(1 for j in JOBS if sec in sc_of(j)) for sec in SECTIONS})
    write("/style.css", CSS); write("/app.js", JS)
    def entry(j, l):
        ti, _, tr_on = tdisp(j, l)
        e = {"t": ti, "c": j["company"], "l": j["location"], "f": SECTIONS[j["section"]][0], "p": j["posted"], "u": jurl(j),
             "sc": sc_of(j), "k": kind_of(j), "r": 1 if (j["remote"] or j["section"] == "remote") else 0,
             "n": 1 if is_intern(j) else 0, "g": LANGOF.get(j["id"], "en"), "sl": SECTIONS[j["section"]][1]}
        if tr_on: e["o"] = j["title"]
        return e
    for l in LANGS:
        write(f"/search-{l}.json", json.dumps([entry(j, l) for j in sorted(JOBS, key=lambda j: j["posted"], reverse=True)],
              ensure_ascii=False, separators=(",", ":")))
    for l in LANGS: home(l); search_page(l)
    sections(); pages(); seo()
    print("built", len(JOBS), "jobs")

# ======================= INDEXING =======================
def index_main():
    global JOBS
    ch = json.load(open("data/changes.json")); JOBS = json.load(open(DB))
    jobs = {j["id"]: j for j in JOBS}
    add = [SITE + jurl(jobs[i]) for i in ch["added"] if i in jobs]
    print("new urls:", len(add), "removed ids:", len(ch["removed"]))
    sa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if sa:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        cr = service_account.Credentials.from_service_account_info(json.loads(sa), scopes=["https://www.googleapis.com/auth/indexing"])
        s = AuthorizedSession(cr)
        for u in add[:190]:
            if s.post("https://indexing.googleapis.com/v3/urlNotifications:publish", json={"url": u, "type": "URL_UPDATED"}).status_code == 429: break
        print("google done")
    if add:
        body = json.dumps({"host": SITE.split("//")[1], "key": INDEXNOW_KEY, "keyLocation": f"{SITE}/{INDEXNOW_KEY}.txt", "urlList": add[:9000]}).encode()
        try:
            urllib.request.urlopen(urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json"}), timeout=30)
            print("indexnow done")
        except Exception as e: print("indexnow", e)

if __name__ == "__main__":
    {"fetch": fetch_main, "build": build_main, "index": index_main}[sys.argv[1]]()
