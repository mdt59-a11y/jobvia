"""Jobvia - free automated job board. One file.
Usage:  python jobvia.py fetch   (collect jobs)
        python jobvia.py build   (generate site into dist/)
        python jobvia.py index   (notify Google + IndexNow after deploy)
"""
import os, sys, json, re, html, hashlib, datetime, shutil, urllib.request, urllib.parse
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
            "fr": ("🇫🇷", "fr"), "de": ("🇩🇪", "de"), "remote": ("🌍", "en"), "gov": ("🏛️", "en")}
NAMES = {
 "us": {"en": "United States", "fr": "États-Unis", "de": "USA", "ar": "أمريكا"},
 "gb": {"en": "United Kingdom", "fr": "Royaume-Uni", "de": "Vereinigtes Königreich", "ar": "بريطانيا"},
 "ca": {"en": "Canada", "fr": "Canada", "de": "Kanada", "ar": "كندا"},
 "fr": {"en": "France", "fr": "France", "de": "Frankreich", "ar": "فرنسا"},
 "de": {"en": "Germany", "fr": "Allemagne", "de": "Deutschland", "ar": "ألمانيا"},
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
 "ar": {"tag": "وظائف حقيقية من مصادر رسمية، تتحدث يوميا", "search": "ابحث بالمسمى أو الشركة أو المدينة",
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
LANGNAME = {"en": "English", "fr": "Français", "de": "Deutsch", "ar": "العربية"}
THEME = {"en": ("Theme", "Auto", "Light", "Dark"), "fr": ("Thème", "Auto", "Clair", "Sombre"),
         "de": ("Design", "Auto", "Hell", "Dunkel"), "ar": ("المظهر", "تلقائي", "نهاري", "ليلي")}
MORE = {"en": "More", "fr": "Plus", "de": "Mehr", "ar": "المزيد"}
THEME_JS = "<script>try{var t=localStorage.getItem('jv-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"
PRICES = [("Standard listing", "$49", "30 days on your country page"),
          ("Featured listing", "$99", "Pinned on top for 14 days + homepage slot"),
          ("Banner", "$149", "Site-wide banner for 30 days")]

# Keyless public feeds. (url, source name, country code, location). Edit freely: add any employer's public RSS here.
GOV_FEEDS = [
 ("https://careers.who.int/careersection/feed/joblist.rss?lang=en&portal=14105024709&searchtype=3&f=null&s=3|D&a=null&multiline=true", "WHO", "CH", "International"),
 ("https://www.crd.bc.ca/feeds/crd-career-opportunities", "CRD British Columbia", "CA", "British Columbia"),
 ("https://www.jobs.act.gov.au/rss/subscribe?search_page_449671_submit_button=all", "ACT Government", "AU", "Canberra"),
 ("https://www.jobs.ac.uk/feeds/subject-areas/law", "jobs.ac.uk", "GB", "United Kingdom"),
 ("https://www.jobs.ac.uk/feeds/subject-areas/computer-sciences", "jobs.ac.uk", "GB", "United Kingdom"),
]
# sources whose terms ask for a visible, followed link back
ATTR = {"RemoteOK", "WeWorkRemotely", "Himalayas", "Remotive", "Jobicy", "WorkingNomads"}
CC = {"us": "US", "gb": "GB", "ca": "CA", "fr": "FR", "de": "DE"}

# Keyless public job boards of companies (Greenhouse / Lever / Ashby). Token = first path part of the careers URL:
#   boards.greenhouse.io/stripe -> "stripe" | jobs.lever.co/spotify -> "spotify" | jobs.ashbyhq.com/notion -> "notion"
# A wrong or empty token is skipped silently, so add as many as you like.
GREENHOUSE = ["stripe", "airbnb", "discord", "databricks", "figma", "coinbase", "robinhood", "instacart", "lyft",
  "dropbox", "asana", "duolingo", "okta", "datadog", "mongodb", "cloudflare", "squarespace", "gitlab", "twilio",
  "pinterest", "reddit", "elastic", "affirm", "brex", "gusto", "webflow", "vercel", "anthropic", "airtable",
  "carta", "chime", "samsara", "monzo", "deliveroo", "gocardless", "algolia", "contentsquare", "backmarket",
  "faire", "wealthsimple", "peloton", "doordash", "toast", "hubspotjobs", "unity3d", "benchling"]
LEVER = ["spotify", "palantir", "mistral", "payfit", "qonto", "shieldai", "outreach", "kraken"]
ASHBY = ["notion", "ramp", "linear", "openai", "cohere", "deel", "supabase", "retool", "mercury", "elevenlabs",
         "alan", "sentry", "posthog"]
MAX_PER_COMPANY = int(os.environ.get("MAX_PER_COMPANY", "10"))   # variety: no company floods the site
MAX_PER_TITLE = int(os.environ.get("MAX_PER_TITLE", "2"))        # "Role - Korean", "Role - Greek" ... counts once
BLOCK = set()                                                    # lowercase company names to never list
COUNTRY_RX = {
 "us": r"united states|\busa\b|\bu\.s\.|\bus\b|new york|san francisco|seattle|austin|boston|chicago|los angeles|denver|atlanta|\bnyc\b|texas|california",
 "gb": r"united kingdom|\buk\b|\bgb\b|london|england|scotland|wales|manchester|edinburgh|bristol|cambridge|belfast",
 "ca": r"canada|toronto|vancouver|montreal|montréal|ottawa|calgary|ontario|quebec|québec",
 "fr": r"\bfrance\b|\bparis\b|lyon|marseille|toulouse|bordeaux|nantes|lille",
 "de": r"germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|köln|cologne|stuttgart",
}
INTERN_RX = re.compile(r"\b(intern|internship|working student|werkstudent|praktikum|praktikant|stage|stagiaire|alternance|apprenti|apprentice|trainee|co-op|student)\b", re.I)

DB = "data/jobs.json"
TODAY = datetime.date.today()
TODAY_S = TODAY.isoformat()
E = html.escape
OUT = "dist"
JOBS = []
LANGS = ["en", "fr", "de", "ar"]
HOME = {"en": "/", "fr": "/fr/", "de": "/de/", "ar": "/ar/"}
CSS = r'''
:root{--ink:#1B2437;--paper:#F5F6F9;--card:#fff;--line:#E2E6EF;--amber:#FFB547;--blue:#2F5BFF;--onblue:#fff;--mute:#5B667F;--dir:1;color-scheme:light}
[dir=rtl]{--dir:-1}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--ink:#E4E9F2;--paper:#0F1623;--card:#161F31;--line:#243049;--mute:#9CA9C2;--blue:#8BA6FF;--onblue:#0F1623;color-scheme:dark}}
:root[data-theme=dark]{--ink:#E4E9F2;--paper:#0F1623;--card:#161F31;--line:#243049;--mute:#9CA9C2;--blue:#8BA6FF;--onblue:#0F1623;color-scheme:dark}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 Manrope,Cairo,system-ui,sans-serif;-webkit-text-size-adjust:100%}
[dir=rtl] body{font-family:Cairo,Manrope,system-ui,sans-serif}
a{color:inherit;text-decoration:none}
a:focus-visible,input:focus-visible,button:focus-visible,select:focus-visible,textarea:focus-visible,summary:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.top{display:flex;align-items:center;gap:12px;padding:10px 4vw;background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:10}
.logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:21px;flex:none}
.hsearch{position:relative;flex:1;min-width:0;max-width:580px;margin-inline:auto}
.hsearch svg{position:absolute;inset-inline-start:13px;top:50%;transform:translateY(-50%);color:var(--mute);pointer-events:none}
.hq{width:100%;padding:10px 14px;padding-inline-start:40px;border:1px solid var(--line);border-radius:999px;background:var(--paper);color:var(--ink);font:inherit;font-size:15px}
.hq::placeholder{color:var(--mute)}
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
.drawer .sub [aria-current=true],.drawer .sub [aria-pressed=true]{color:var(--blue)}
.drawer .sub [aria-current=true]::after,.drawer .sub [aria-pressed=true]::after{content:"\2713";margin-inline-start:auto;font-weight:800}
.drawer .sub i{margin-inline-start:auto;font-style:normal;font-weight:500;font-size:13px;color:var(--mute)}
.drawer .seg{display:flex;gap:6px;padding:0 6px 14px}
.drawer .seg button{flex:1;padding:9px 6px;border:1px solid var(--line);border-radius:10px;background:var(--paper);color:var(--ink);font:inherit;font-size:14px;font-weight:700;cursor:pointer}
.drawer .seg button[aria-pressed=true]{background:var(--blue);border-color:var(--blue);color:var(--onblue)}
.btn{background:var(--amber);color:#0B1530;font-weight:800;padding:10px 18px;border-radius:12px;border:0;cursor:pointer;font:inherit;font-weight:800;transition:transform .15s;display:inline-block;text-align:center}.btn:hover{transform:translateY(-2px)}.btn.big{padding:14px 26px;margin-top:14px}
.drawer .btn{margin-top:20px}
main{max-width:1040px;margin:0 auto;padding:0 5vw 70px}section{margin-top:34px}
.hero{padding-top:30px}.hero h1{font-size:clamp(28px,6vw,48px);line-height:1.25;margin:0 0 12px;font-weight:800;letter-spacing:-.01em;max-width:16em}
.hero p{color:var(--mute);font-size:17px;max-width:34em;margin:0}.hero.small{padding-top:24px}.hero.small h1{font-size:clamp(24px,4.5vw,38px)}
.route{width:100%;height:auto;margin-top:34px;overflow:visible}
.chips{display:flex;gap:8px;overflow-x:auto;padding:4px 0 8px;margin-top:22px;scrollbar-width:none}
.chips::-webkit-scrollbar{display:none}
.chip{flex:none;display:inline-flex;align-items:center;gap:6px;padding:8px 15px;border:1px solid var(--line);border-radius:999px;background:var(--card);color:var(--ink);font:inherit;font-weight:600;font-size:14px;cursor:pointer;white-space:nowrap}
.chip i{font-style:normal;font-weight:500;font-size:12px;color:var(--mute)}
.chip:hover{border-color:var(--blue)}
.chip[aria-pressed=true],.chip.on{background:var(--blue);border-color:var(--blue);color:var(--onblue)}
.chip[aria-pressed=true] i,.chip.on i{color:inherit;opacity:.8}
.sepv{flex:none;width:1px;background:var(--line);margin:4px 2px}
h2{font-size:20px;margin:0 0 6px}
.cnt{color:var(--mute);font-size:14px;margin:0 0 8px;min-height:0}.cnt:empty{display:none}
.list{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:16px;overflow:hidden;background:var(--card);scroll-margin-top:84px}
.list>p{padding:18px;margin:0;color:var(--mute)}
.job{display:flex;flex-wrap:wrap;align-items:center;gap:2px 14px;padding:15px 18px;border-bottom:1px solid var(--line)}
.job:last-child{border-bottom:0}.job:hover{background:var(--paper)}
.jt{font-weight:700;width:100%}.jc,.jl,time{color:var(--mute);font-size:14px}.js{margin-inline-start:auto}
@media(min-width:760px){.job{flex-wrap:nowrap;display:grid;grid-template-columns:2.2fr 1.3fr 1.3fr auto auto;gap:12px}.jt{width:auto}.js{margin:0}}
.post{max-width:720px;padding-top:44px}.post h1{font-size:clamp(26px,4vw,38px);line-height:1.25;margin:12px 0 18px}
.back{color:var(--blue);font-weight:600}dl{display:grid;grid-template-columns:auto 1fr;gap:6px 18px;margin:0 0 22px}dt{color:var(--mute)}dd{margin:0;font-weight:600}
.desc{white-space:pre-line}.srcline{color:var(--mute);font-size:14px}
form{display:grid;gap:14px;margin-top:20px}.hsearch{margin-top:0;display:block}label{display:grid;gap:6px;font-weight:600}
input,textarea,select{padding:12px 14px;border:1px solid var(--line);border-radius:10px;font:inherit;background:var(--card);color:var(--ink)}
.prices{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:18px 0}
.price{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;display:grid;gap:4px}.price span{font-size:30px;font-weight:800}.price small{color:var(--mute)}
footer{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;padding:26px 5vw;border-top:1px solid var(--line);color:var(--mute);font-size:14px}footer div:last-child{display:flex;gap:18px;flex-wrap:wrap}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
'''
JS = r'''
(function(){
var d=document,b=d.body,R=d.documentElement;
function $(s){return d.querySelector(s)}function $$(s){return [].slice.call(d.querySelectorAll(s))}
var t=$('.burger');
function setMenu(o){b.classList.toggle('open',o);if(t)t.setAttribute('aria-expanded',o)}
if(t)t.addEventListener('click',function(){setMenu(!b.classList.contains('open'))});
$$('[data-close]').forEach(function(e){e.addEventListener('click',function(){setMenu(false)})});
d.addEventListener('keydown',function(e){if(e.key==='Escape')setMenu(false)});
var tb=$$('[data-mode]');
function paint(v){tb.forEach(function(x){x.setAttribute('aria-pressed',x.dataset.mode===(v||'auto'))})}
var cur=null;try{cur=localStorage.getItem('jv-theme')}catch(e){}
paint(cur);
tb.forEach(function(x){x.addEventListener('click',function(){
 var v=x.dataset.mode;
 if(v==='auto')R.removeAttribute('data-theme');else R.setAttribute('data-theme',v);
 try{if(v==='auto')localStorage.removeItem('jv-theme');else localStorage.setItem('jv-theme',v)}catch(e){}
 paint(v)})});
var L=$('.list'),C=$('.cnt'),H=$('.hq'),home=b.dataset.home||'/';
var scope=L?(L.dataset.scope||''):'',orig=L?L.innerHTML:'',DATA=null,WAIT=null,q='',f='all',moved=false;
function load(cb){
 if(DATA)return cb(DATA);
 if(WAIT){WAIT.push(cb);return}
 WAIT=[cb];
 fetch('/search.json').then(function(r){return r.json()}).then(function(x){DATA=x;var w=WAIT;WAIT=null;w.forEach(function(g){g(DATA)})}).catch(function(){WAIT=null});
}
function row(x){
 var a=d.createElement('a');a.className='job';a.href=x.u;
 [['jt',x.t],['jc',x.c],['jl',x.l]].forEach(function(p){var s=d.createElement('span');s.className=p[0];s.textContent=p[1];a.appendChild(s)});
 var s=d.createElement('span');s.className='js';s.textContent=x.f;a.appendChild(s);
 var m=d.createElement('time');m.textContent=x.p;a.appendChild(m);return a;
}
function apply(){
 if(!L)return;
 if(!q&&f==='all'){L.innerHTML=orig;if(C)C.textContent='';return}
 load(function(A){
  var r=A.filter(function(x){
   if(scope&&x.sc.indexOf(scope)<0)return false;
   if(f==='company'&&x.k!=='company')return false;
   if(f==='gov'&&x.k!=='gov')return false;
   if(f==='remote'&&!x.r)return false;
   if(f==='intern'&&!x.n)return false;
   return !q||(x.t+' '+x.c+' '+x.l).toLowerCase().indexOf(q)>=0;
  });
  L.textContent='';
  if(!r.length){var p=d.createElement('p');p.textContent=L.dataset.none||'';L.appendChild(p)}
  r.slice(0,150).forEach(function(x){L.appendChild(row(x))});
  if(C)C.textContent=r.length+' '+(L.dataset.res||'');
 });
}
function focusList(){if(L&&L.scrollIntoView)L.scrollIntoView({behavior:'smooth',block:'start'})}
function setF(v){f=v;$$('[data-f]').forEach(function(x){x.setAttribute('aria-pressed',x.dataset.f===v)});apply()}
$$('[data-f]').forEach(function(x){x.addEventListener('click',function(){
 if(!L){location.href=home+(x.dataset.f==='all'?'':'?f='+x.dataset.f);return}
 setF(x.dataset.f);setMenu(false);focusList();
})});
if(H){
 H.addEventListener('input',function(){
  q=H.value.trim().toLowerCase();
  if(!L)return;
  apply();
  if(q&&!moved){moved=true;focusList()}
 });
 if(H.form)H.form.addEventListener('submit',function(e){if(L){e.preventDefault();H.blur()}});
}
if(L){
 var P=new URLSearchParams(location.search);
 if(H&&P.get('q')){H.value=P.get('q');q=H.value.trim().toLowerCase()}
 var pf=P.get('f');if(pf&&!/[^a-z]/.test(pf)&&$('[data-f="'+pf+'"]'))f=pf;
 setF(f);
}
})();
'''

# ======================= FETCH =======================
def get(url, headers=None, data=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "JobviaBot/1.0"}, data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def clean(s, n=900):
    s = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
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
ISO2SEC = {"US": "us", "GB": "gb", "UK": "gb", "CA": "ca", "FR": "fr", "DE": "de"}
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

def fetch_main():
    os.makedirs('data', exist_ok=True)
    db = json.load(open(DB)) if os.path.exists(DB) else []
    cutoff = (TODAY - datetime.timedelta(days=EXPIRE_DAYS)).isoformat()
    removed = [j["id"] for j in db if j["first_seen"] < cutoff]
    db = [j for j in db if j["first_seen"] >= cutoff]
    known = {j["id"] for j in db}
    srcs = [usajobs, francetravail, adzuna, arbeitnow, remotive, gov, wwr, remoteok, jobicy, himalayas, workingnomads] \
           + [_ats_sec(c) for c in ("us", "gb", "ca", "fr", "de")]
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

LANGL = {"en": "Language", "fr": "Langue", "de": "Sprache", "ar": "اللغة"}
MENU = {"en": "Menu", "fr": "Menu", "de": "Menü", "ar": "القائمة"}
COUNTS = {}
FTYPES = [("all", "f_all"), ("company", "f_company"), ("gov", "f_gov"), ("remote", "f_remote"), ("intern", "f_intern")]
MAGNIFIER = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'

def drawer_html(lang):
    t = T[lang]; th = THEME[lang]
    langs = ""
    for l in LANGS:
        cur = ' aria-current="true"' if l == lang else ""
        langs += f'<a href="{HOME[l]}" hreflang="{l}" lang="{l}"{cur}>{LANGNAME[l]}</a>'
    ftypes = "".join(f'<button type="button" data-f="{k}" aria-pressed="{"true" if k == "all" else "false"}">{E(t[n])}</button>' for k, n in FTYPES)
    countries = "".join(f'<a href="/jobs/{s}/"><span>{SECTIONS[s][0]}</span>{E(NAMES[s][lang])}<i>{COUNTS.get(s) or ""}</i></a>' for s in SECTIONS)
    theme = "".join(f'<button type="button" data-mode="{m}" aria-pressed="false">{E(n)}</button>' for m, n in (("auto", th[1]), ("light", th[2]), ("dark", th[3])))
    return f'''<aside class="drawer" id="drawer" aria-label="{MENU[lang]}"><div class="dhead"><span>Jobvia</span><button class="close" type="button" data-close aria-label="Close">×</button></div>
<details><summary>🌐 {LANGL[lang]}<em>{lang.upper()}</em></summary><div class="sub">{langs}</div></details>
<details open><summary>🗂️ {E(t["filters"])}<em></em></summary><div class="sub">{ftypes}</div></details>
<details><summary>📍 {E(t["browse"])}<em></em></summary><div class="sub">{countries}</div></details>
<details><summary>🎨 {E(th[0])}<em></em></summary><div class="seg">{theme}</div></details>
<details><summary>ℹ️ {E(MORE[lang])}<em></em></summary><div class="sub"><a href="/about.html">{E(t["about"])}</a><a href="/contact.html">{E(t["contact"])}</a><a href="/privacy.html">{E(t["privacy"])}</a></div></details>
<a class="btn" href="/advertise.html">{E(t["post"])}</a></aside>'''

def layout(lang, title, desc, body, path, ld="", alts=None):
    t = T[lang]; d = "rtl" if lang == "ar" else "ltr"
    hl = "".join(f'<link rel="alternate" hreflang="{l}" href="{SITE}{u}">' for l, u in (alts or {}).items())
    return f'''<!doctype html><html lang="{lang}" dir="{d}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">
<title>{E(title)}</title><meta name="description" content="{E(desc[:158])}">
<link rel="canonical" href="{SITE}{path}">{hl}
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc[:158])}"><meta property="og:type" content="website">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230B1530'/%3E%3Cpath d='M7 22 16 9l9 13' fill='none' stroke='%23FFB547' stroke-width='3'/%3E%3C/svg%3E">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&family=Cairo:wght@400;700;900&display=swap" rel="stylesheet">
{THEME_JS}<link rel="stylesheet" href="/style.css">{ld}</head><body data-home="{HOME[lang]}">
<header class="top"><a class="logo" href="{HOME[lang]}"><svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#FFB547"/><path d="M7 22 16 9l9 13" fill="none" stroke="#0B1530" stroke-width="3"/></svg><span>Jobvia</span></a>
<form class="hsearch" role="search" action="{HOME[lang]}" method="get">{MAGNIFIER}<input class="hq" type="search" name="q" placeholder="{E(t["search"])}" aria-label="{E(t["search"])}" autocomplete="off" enterkeyhint="search"></form>
<div class="hright"><a class="btn desk" href="/advertise.html">{E(t["post"])}</a>
<button class="burger" type="button" aria-label="{MENU[lang]}" aria-expanded="false" aria-controls="drawer"><span></span><span></span><span></span></button></div></header>
<div class="scrim" data-close></div>
{drawer_html(lang)}
<main>{body}</main>
<footer><div>© {TODAY_S[:4]} Jobvia</div><div><a href="/about.html">{t["about"]}</a><a href="/contact.html">{t["contact"]}</a><a href="/advertise.html">{t["post"]}</a><a href="/privacy.html">{t["privacy"]}</a></div></footer>
<script src="/app.js" defer></script></body></html>'''

def rows(jobs, lang):
    return "".join(f'''<a class="job" href="{jurl(j)}"><span class="jt">{E(j["title"])}</span><span class="jc">{E(j["company"])}</span><span class="jl">{E(j["location"])}</span>
<span class="js">{SECTIONS[j["section"]][0]}</span><time>{j["posted"]}</time></a>''' for j in jobs)

def route_svg():
    pts = [("🇺🇸", 40, 110), ("🇬🇧", 190, 50), ("🇫🇷", 330, 120), ("🇩🇪", 470, 60), ("🌍", 610, 130), ("🇨🇦", 740, 70)]
    d = "M40 110 C110 10 130 60 190 50 S290 160 330 120 S430 -10 470 60 S560 190 610 130 S700 10 740 70"
    n = "".join(f'<g class="node" style="--i:{i}"><circle cx="{x}" cy="{y}" r="17"/><text x="{x}" y="{y+6}" text-anchor="middle">{f}</text></g>' for i, (f, x, y) in enumerate(pts))
    return f'<svg class="route" viewBox="0 0 780 200" aria-hidden="true"><path class="line" d="{d}" pathLength="1"/>{n}</svg>'

def chips(lang, cur=None):
    t = T[lang]
    a = "".join(f'<button type="button" class="chip" data-f="{k}" aria-pressed="{"true" if k == "all" else "false"}">{E(t[n])}</button>' for k, n in FTYPES)
    c = "".join(f'<a class="chip{" on" if s == cur else ""}" href="/jobs/{s}/">{SECTIONS[s][0]} {E(NAMES[s][lang])}<i>{COUNTS.get(s) or ""}</i></a>' for s in ("us", "gb", "ca", "fr", "de"))
    return f'<div class="chips">{a}<span class="sepv"></span>{c}</div>'

def listbox(lang, jobs, scope=""):
    t = T[lang]
    inner = rows(jobs, lang) or f'<p>{t["none"]}</p>'
    return f'<p class="cnt" aria-live="polite"></p><div class="list" data-scope="{scope}" data-none="{E(t["none"])}" data-res="{E(t["results"])}">{inner}</div>'

def home(lang):
    t = T[lang]; by = sorted(JOBS, key=lambda j: j["posted"], reverse=True)
    body = f'''<section class="hero"><h1>{t["h1"]}</h1><p>{t["sub"]}</p></section>
{chips(lang)}
<section><h2>{t["latest"]}</h2>{listbox(lang, by[:60])}</section>'''
    write(HOME[lang] + "index.html", layout(lang, f"Jobvia - {t['tag']}", t["sub"] + " " + t["tag"], body, HOME[lang],
          alts={l: HOME[l] for l in LANGS}))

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

def sections():
    for s, (flag, lang) in SECTIONS.items():
        t = T[lang]; js = sorted([j for j in JOBS if s in sc_of(j)], key=lambda j: j["posted"], reverse=True)
        name = NAMES[s][lang]
        body = f'''<section class="hero small"><h1>{flag} {t["all"]} {E(name)}</h1><p>{t["sub"]}</p></section>
{chips(lang, s)}
<section>{listbox(lang, js[:400], s)}</section>'''
        write(f"/jobs/{s}/index.html", layout(lang, f"{t['all']} {name} - Jobvia", f"{t['all']} {name}. {t['tag']}", body, f"/jobs/{s}/"))
        for j in js:
            if j["section"] != s: continue                      # remote jobs shown here keep their own page
            rel = "noopener" if j["source"] in ATTR else "nofollow noopener"
            src = f'<p class="srcline">Source: <a href="{E(j["url"])}" target="_blank" rel="noopener">{E(j["source"])}</a></p>' if j["source"] in ATTR else ""
            b = f'''<article class="post"><a class="back" href="/jobs/{s}/">← {E(name)}</a><h1>{E(j["title"])}</h1>
<dl><dt>{t["company"]}</dt><dd>{E(j["company"])}</dd><dt>{t["where"]}</dt><dd>{E(j["location"])}</dd><dt>{t["posted"]}</dt><dd>{j["posted"]}</dd></dl>
<p class="desc">{E(j["desc"])}</p>{src}<a class="btn big" rel="{rel}" target="_blank" href="{E(j["url"])}">{t["apply"]}</a></article>'''
            write(jurl(j), layout(lang, f'{j["title"]} - {j["company"]} | Jobvia', j["desc"] or j["title"], b, jurl(j), ld=jobld(j)))

def pages():
    en = "en"
    write("/about.html", layout(en, "About Jobvia", "How Jobvia collects and checks job listings.", f'''<article class="post"><h1>About Jobvia</h1>
<p>Jobvia lists jobs from employers' public career pages, government job boards and established job APIs. We link every listing to the original application page and remove listings after {EXPIRE_DAYS} days. We never ask candidates for money.</p></article>''', "/about.html"))
    write("/contact.html", layout(en, "Contact Jobvia", "Contact Jobvia.", f'''<article class="post"><h1>Contact</h1>
<p>Email: <a href="mailto:{E(CONTACT_EMAIL)}">{E(CONTACT_EMAIL)}</a></p>
<form action="https://api.web3forms.com/submit" method="POST"><input type="hidden" name="access_key" value="{E(W3F_KEY)}"><input type="hidden" name="subject" value="Jobvia contact"><input type="checkbox" name="botcheck" style="display:none">
<label>Name<input name="name" required></label><label>Email<input type="email" name="email" required></label><label>Message<textarea name="message" rows="5" required></textarea></label><button class="btn big">Send message</button></form></article>''', "/contact.html"))
    pr = "".join(f'<div class="price"><b>{n}</b><span>{p}</span><small>{d}</small></div>' for n, p, d in PRICES)
    opts = "".join(f"<option>{n}</option>" for n, _, _ in PRICES)
    write("/advertise.html", layout(en, "Post a job or advertise on Jobvia", "Prices and request form for employers.", f'''<article class="post"><h1>Post a job or advertise</h1><div class="prices">{pr}</div>
<form action="https://api.web3forms.com/submit" method="POST"><input type="hidden" name="access_key" value="{E(W3F_KEY)}"><input type="hidden" name="subject" value="Jobvia posting request"><input type="checkbox" name="botcheck" style="display:none">
<label>Company Name<input name="company" required></label><label>Work Email<input type="email" name="email" required></label>
<label>Country<input name="country" required></label><label>Service Required<select name="service">{opts}</select></label>
<label>Message<textarea name="message" rows="5"></textarea></label><button class="btn big">Send request</button></form></article>''', "/advertise.html"))
    write("/privacy.html", layout(en, "Privacy Policy - Jobvia", "How Jobvia handles data, cookies and ads.", f'''<article class="post"><h1>Privacy Policy</h1>
<p>Jobvia does not require an account. We do not collect personal data except what you send through our forms, which we use only to reply to you.</p>
<p>Job listings link to third-party sites with their own privacy policies. Third-party vendors, including Google, may use cookies to serve ads based on your visits to this and other sites. You can opt out of personalised ads in Google Ads Settings.</p>
<p>Contact: {E(CONTACT_EMAIL)}</p></article>''', "/privacy.html"))
    write("/404.html", layout(en, "Page not found - Jobvia", "Page not found.", '<article class="post"><h1>This job is gone</h1><p>Listings expire. <a href="/">Browse current jobs</a>.</p></article>', "/404.html"))

def seo():
    urls = [h for h in HOME.values()] + [f"/jobs/{s}/" for s in SECTIONS] + ["/about.html", "/contact.html", "/advertise.html", "/privacy.html"] + [jurl(j) for j in JOBS]
    write("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
          "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{TODAY_S}</lastmod></url>" for u in urls) + "</urlset>")
    write("/robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    write(f"/{INDEXNOW_KEY}.txt", INDEXNOW_KEY)


def build_main():
    global JOBS
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(DB): json.dump([], open(DB, "w"))
    JOBS = json.load(open(os.environ.get("JOBS_FILE", DB)))
    for j in JOBS: j["location"] = short_loc(j["location"])   # tidy old rows that were cut mid-word
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    COUNTS.clear(); COUNTS.update({sec: sum(1 for j in JOBS if sec in sc_of(j)) for sec in SECTIONS})
    write("/style.css", CSS); write("/app.js", JS)
    write("/search.json", json.dumps([{"t": j["title"], "c": j["company"], "l": j["location"], "f": SECTIONS[j["section"]][0],
          "p": j["posted"], "u": jurl(j), "sc": sc_of(j), "k": kind_of(j), "r": 1 if (j["remote"] or j["section"] == "remote") else 0,
          "n": 1 if is_intern(j) else 0} for j in sorted(JOBS, key=lambda j: j["posted"], reverse=True)],
          ensure_ascii=False, separators=(",", ":")))
    for l in LANGS: home(l)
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
