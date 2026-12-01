#!/usr/bin/env python3
"""
The Broker Index — page generator (Sept 2026 UX round).
Generates: broker-<slug>.html (one per broker), business-brokers-in-<state>.html,
business-brokers-by-state.html, and sitemap.xml. All files land flat in the repo root.

Run locally:            python3 generate_pages.py --local brokers.json
Run in GitHub Actions:  python3 generate_pages.py --from-supabase

Every generated page uses the shared shell (_shell.js renders the nav/footer,
_app.js renders the live score block) so nav changes never require regenerating.
"""
import json, html, collections, sys, os, re, datetime, urllib.request

SUPABASE_URL = 'https://qnxmvzrotgnsgyafewbo.supabase.co'
SUPABASE_KEY = 'sb_publishable_jx_rlrzcPGOWtuimIAw2eA_l46TedX8'  # publishable: safe in public code
SITE = 'https://ratemybusinessbroker.com'
REVIEWS_BY, TIERS = {}, {}
PARAM_NAMES = [('professionalism','Professionalism'),('transparency','Transparency'),('consistency','Consistency'),('collaboration','Collaboration'),('command','Command of the deal'),('documentation','Quality of documentation')]
OUT = os.path.dirname(os.path.abspath(__file__))
TODAY = datetime.date.today().isoformat()

STATES = {
'AL':'Alabama','AK':'Alaska','AZ':'Arizona','AR':'Arkansas','CA':'California','CO':'Colorado',
'CT':'Connecticut','DE':'Delaware','DC':'Washington, D.C.','FL':'Florida','GA':'Georgia','HI':'Hawaii',
'ID':'Idaho','IL':'Illinois','IN':'Indiana','IA':'Iowa','KS':'Kansas','KY':'Kentucky','LA':'Louisiana',
'ME':'Maine','MD':'Maryland','MA':'Massachusetts','MI':'Michigan','MN':'Minnesota','MS':'Mississippi',
'MO':'Missouri','MT':'Montana','NE':'Nebraska','NV':'Nevada','NH':'New Hampshire','NJ':'New Jersey',
'NM':'New Mexico','NY':'New York','NC':'North Carolina','ND':'North Dakota','OH':'Ohio','OK':'Oklahoma',
'OR':'Oregon','PA':'Pennsylvania','RI':'Rhode Island','SC':'South Carolina','SD':'South Dakota',
'TN':'Tennessee','TX':'Texas','UT':'Utah','VT':'Vermont','VA':'Virginia','WA':'Washington',
'WV':'West Virginia','WI':'Wisconsin','WY':'Wyoming'
}

def esc(s): return html.escape(s or '', quote=True)
def state_slug(name): return name.lower().replace(', d.c.','-dc').replace(' ','-').replace('.','').replace(',','')
def city_slug(name): return re.sub(r'(^-|-$)', '', re.sub(r'[^a-z0-9]+', '-', name.lower()))

# States whose regulators require a real estate license to broker business sales
# (businessbrokeragepress.com/industry-resources/state-licensing/, checked Nov 2026).
RE_LICENSE_STATES = {'AK','AZ','CA','CO','FL','GA','ID','MN','NE','NV','OR','SD','UT','WA','WI','WY'}
CITY_PAGE_MIN = 3      # a city gets its own page at this many listed brokers (GSC 11/29: city queries rank 7–30, states 60–90)
PEER_LINKS_MAX = 8     # max "other brokers at this firm / in this city" links on a broker page
FIRM_PAGE_MIN = 2      # a firm (national brand or local brokerage) gets a reviews page at this many listed brokers
FIRM_PAGE = {}         # firm key -> (fname, display name); filled in main() before broker pages render

# National brokerage brands that get a "<brand>-reviews.html" page. Matching is by
# keyword against the free-text firm field, so office-level variants roll up
# ("Transworld Business Advisors of St. Louis" → Transworld). Keep keywords lowercase.
FIRM_BRANDS = [
    ('transworld-business-advisors', 'Transworld Business Advisors', ('transworld',)),
    ('sunbelt-business-brokers',     'Sunbelt Business Brokers',     ('sunbelt',)),
    ('murphy-business',              'Murphy Business',              ('murphy business',)),
    ('first-choice-business-brokers','First Choice Business Brokers',('first choice',)),
    ('vr-business-brokers',          'VR Business Brokers',          ('vr business',)),
    ('hedgestone-business-advisors', 'HedgeStone Business Advisors', ('hedgestone',)),
    ('vested-business-brokers',      'Vested Business Brokers',      ('vested business',)),
    ('calhoun-companies',            'Calhoun Companies',            ('calhoun',)),
    ('truforte-business-group',      'Truforte Business Group',      ('truforte',)),
    ('corporate-investment-business-brokers', 'Corporate Investment Business Brokers', ('corporate investment business', 'cibb')),
]

def brand_of(firm):
    f = (firm or '').lower()
    for slug, name, keys in FIRM_BRANDS:
        if any(k in f for k in keys): return (slug, name)
    return None

_LEGAL = re.compile(r'[,.]?\s*\b(llc|l\.l\.c|inc|incorporated|corp|corporation|co|ltd|pllc|pc|lp)\b\.?', re.I)
def firm_display(firm):
    """'Boss Group International, LLC' -> 'Boss Group International'."""
    d = _LEGAL.sub('', firm or '').strip(' ,.-')
    return d or (firm or '').strip()
def firm_key(firm):
    """Group key for a firm: national brands roll up; everyone else by normalized name."""
    f = (firm or '').strip()
    if not f or f in ('Independent', '—'): return None
    br = brand_of(f)
    if br: return ('brand', br[0])
    k = re.sub(r'[^a-z0-9]+', ' ', firm_display(f).lower()).strip()
    k = re.sub(r'^the ', '', k)
    return ('firm', k) if k else None
def firm_link(firm):
    hit = FIRM_PAGE.get(firm_key(firm))
    return (f'<a href="/{hit[0]}" title="All {esc(hit[1])} brokers &amp; reviews">{esc(firm)}</a>' if hit else esc(firm))

def license_blurb(st):
    """(short_html, faq_answer_text) describing broker licensing in this state."""
    name = STATES[st]
    src = '<a href="https://businessbrokeragepress.com/industry-resources/state-licensing/" target="_blank" rel="noopener">Business Brokerage Press state-licensing summary</a>'
    caveat = ' Licensing rules change — confirm with the state regulator before relying on this.'
    if st == 'NV':
        txt = (f'Yes — Nevada is the strictest state in the country on this. Brokering business sales in Nevada requires a real estate license <em>plus</em> a separate business-broker permit from the Nevada Real Estate Division. '
               f'A candidate who can\'t name both credentials is worth a second look. Source: {src}.{caveat}')
        ans = 'Yes. Nevada requires a real estate license plus a separate business-broker permit from the Nevada Real Estate Division — the strictest regime in the country.'
    elif st in RE_LICENSE_STATES:
        txt = (f'Yes — {name} is one of roughly 17 states that require a <strong>real estate license</strong> to broker business sales, per the {src}. '
               f'For good {name} brokers the license is routine paperwork, but it\'s a fair first screening question: a full-time broker operating here without one is a red flag.{caveat}')
        ans = f'Yes. {name} is one of roughly 17 states that require a real estate license to broker business sales. Ask any {name} broker for their license number before engaging them.'
    elif st == 'IL':
        txt = (f'Illinois takes its own approach: instead of a real estate license, business brokers must <strong>register with the Illinois Secretary of State</strong> under the state\'s Business Brokers Act. '
               f'Ask any Illinois broker about their registration. Source: {src}.{caveat}')
        ans = 'Illinois requires business brokers to register with the Illinois Secretary of State under the Business Brokers Act, rather than hold a real estate license.'
    elif st == 'MI':
        txt = (f'No — Michigan once required a real estate license for business brokerage, but that requirement was nullified in court, per the {src}. '
               f'With no license gate, vetting falls entirely on you: credentials like the CBI, verifiable closed deals, and independent client reviews do the work a license would.{caveat}')
        ans = 'No. Michigan\'s former real-estate-license requirement for business brokers was nullified in court, so vetting falls on credentials, track record and independent reviews.'
    else:
        txt = (f'No — {name} has no business-broker license. Anyone can print the title on a business card, per the {src}. '
               f'That makes vetting entirely your job: look for credentials like the CBI, references from closed deals, and independent client reviews — the things a license would otherwise partially screen for.{caveat}')
        ans = f'No. {name} has no specific license requirement for business brokers, so vet candidates on credentials (like the CBI), verifiable closed deals, and independent client reviews.'
    return txt, ans

def guides_panel(where):
    return f'''
  <div class="panel" style="margin-top:34px">
    <b>Guides worth reading before you hire{(' in ' + where) if where else ''}</b>
    <p class="sub" style="margin-top:8px;line-height:1.9">
      <a href="/questions-to-ask-a-business-broker.html">8 questions to ask a business broker</a> &nbsp;·&nbsp;
      <a href="/business-broker-listing-agreement-red-flags.html">Listing-agreement red flags</a> &nbsp;·&nbsp;
      <a href="/how-do-business-brokers-value-a-business.html">How brokers value a business</a> &nbsp;·&nbsp;
      <a href="/what-is-sde.html">What is SDE?</a> &nbsp;·&nbsp;
      <a href="/how-long-does-it-take-to-sell-a-business.html">How long a sale takes</a> &nbsp;·&nbsp;
      <a href="/how-to-prepare-your-business-for-sale.html">Preparing your business for sale</a> &nbsp;·&nbsp;
      <a href="/due-diligence-when-buying-a-business.html">Due diligence for buyers</a> &nbsp;·&nbsp;
      <a href="/articles.html">All guides →</a>
    </p>
  </div>'''

def load_brokers():
    if '--from-supabase' in sys.argv:
        # Columns that only exist after later migrations are optional: fall back so a
        # rebuild never fails just because a migration hasn't been run yet.
        hdr = {'apikey': SUPABASE_KEY, 'Authorization': 'Bearer ' + SUPABASE_KEY}
        rows = None
        for cols in ('id,slug,name,firm,city,state,specialty,photo,website,linkedin,logo,phone,claimed_by,bio',
                     'id,slug,name,firm,city,state,specialty,photo,website,linkedin,logo,phone,claimed_by',
                     'id,slug,name,firm,city,state,specialty,photo,website',
                     '*'):
            try:
                req = urllib.request.Request(SUPABASE_URL + '/rest/v1/brokers?select=' + cols + '&order=name&limit=5000', headers=hdr)
                rows = json.load(urllib.request.urlopen(req, timeout=60)); break
            except Exception as e:
                print('note: brokers select "' + cols[:40] + '…" failed (' + str(e) + '), trying a smaller column set')
        if rows is None: raise SystemExit('could not read brokers from Supabase')
    else:
        src = sys.argv[sys.argv.index('--local')+1] if '--local' in sys.argv else 'brokers.json'
        rows = json.load(open(src))
    global REVIEWS_BY, TIERS
    REVIEWS_BY, TIERS = {}, {}
    if '--from-supabase' in sys.argv:
        try:
            rv = None
            for cols in ('broker_id,author_id,ratings,side,stage,industry,deal_size,text,created_at', 'broker_id,author_id,ratings,side,stage,text,created_at', 'broker_id,author_id,ratings,stage,text,created_at'):
                try:
                    rq = urllib.request.Request(SUPABASE_URL + '/rest/v1/reviews?select=' + cols + '&status=eq.published&limit=10000',
                                                headers={'apikey': SUPABASE_KEY, 'Authorization': 'Bearer ' + SUPABASE_KEY})
                    rv = json.load(urllib.request.urlopen(rq, timeout=60)); break
                except Exception: pass
            for r in (rv or []):
                if r.get('broker_id'): REVIEWS_BY.setdefault(r['broker_id'], []).append(r)
            pq = urllib.request.Request(SUPABASE_URL + '/rest/v1/profiles?select=id,username,tier&limit=10000',
                                        headers={'apikey': SUPABASE_KEY, 'Authorization': 'Bearer ' + SUPABASE_KEY})
            for pr in json.load(urllib.request.urlopen(pq, timeout=60)): TIERS[pr['id']] = pr
        except Exception as e:
            print('warning: reviews not fetched, pages will carry scores via JS only:', e)
    clean = []
    for raw in rows:
        b = {k: (str(raw.get(k) or '')).strip() for k in ('slug','name','firm','city','state','specialty','photo','website','linkedin','logo','phone','claimed_by','bio')}
        b['id'] = str(raw.get('id') or '')
        if b['slug'] and b['name'] and re.fullmatch(r'[a-z0-9\-]+', b['slug']):
            clean.append(b)
    return clean

# ---------------------------------------------------------------- shared shell
def head(title, desc, fname, jsonld='', ogimg=None, extra_css='', nav=''):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/{fname}">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="The Broker Index">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}/{fname}">
<meta property="og:image" content="{esc(ogimg) if ogimg else SITE + '/og-image.png'}">
<meta name="twitter:card" content="summary_large_image">
<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-KTQ1BWRBJC"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','G-KTQ1BWRBJC');</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,650&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/_shared.css">
{('<style>' + extra_css + '</style>') if extra_css else ''}
{jsonld}
</head>
<body{(' data-nav="' + nav + '"') if nav else ''}>
<div id="site-header"></div>
'''

FOOT = '''
<div id="site-footer"></div>
<div id="modals"></div><div class="toast" id="toast"></div>
<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/dist/umd/supabase.min.js"></script>
<script src="/_shell.js"></script>
<script src="/_app.js"></script>
</body>
</html>
'''

def broker_fname(b): return f"broker-{b['slug']}.html"

def specialty_text(spec):
    parts = [s.strip() for s in spec.split('|') if s.strip() and s.strip() != '—']
    if not parts: return ''
    if len(parts) == 1: return parts[0]
    return ', '.join(parts[:-1]) + ' and ' + parts[-1]

# ---------------------------------------------------------------- broker pages
def gen_broker_page(b, n_state, ctx=None):
    ctx = ctx or {}
    name, firm, city, st = b['name'], b['firm'], b['city'], b['state']
    st_name = STATES.get(st, '')
    fname = broker_fname(b)
    loc_bits = [x for x in (city if city != '—' else '', st_name) if x]
    loc = ', '.join(loc_bits[:1] + ([st] if city and city != '—' and st_name else ([st_name] if st_name and not (city and city != '—') else [])))
    loc_long = ', '.join(loc_bits)
    spec = specialty_text(b['specialty'])
    initials = ''.join(w[0] for w in re.findall(r'[A-Za-z]+', name)[:2]).upper() or 'B'
    first = name.split(' ')[0].strip('‘’“”\'"')
    firm_txt = f' of {firm}' if firm and firm != 'Independent' else ''

    firm_ok = firm and firm not in ('Independent', '—')
    contact = 'Phone, Website & Reviews' if (b['phone'] and b['website']) else ('Phone & Reviews' if b['phone'] else ('Website & Reviews' if b['website'] else 'Contact & Reviews'))
    title = f"{name}{', ' + firm if firm_ok else ''} — {contact}{' | ' + loc if loc else ''}"
    # keep under ~70 chars: drop location, then firm, then location again from the short form
    for cand in (f"{name}{', ' + firm if firm_ok else ''} — {contact}",
                 f"{name} — Business Broker {contact}{' | ' + loc if loc else ''}",
                 f"{name} — {contact}{' | ' + loc if loc else ''}",
                 f"{name} — {contact}"):
        if len(title) <= 78: break
        title = cand
    desc = (f"{name}{', ' + firm if firm_ok else ''}" + (f" — business broker in {loc_long}" if loc_long else ' — business broker') + '.'
            + (f" Phone: {b['phone']}." if b['phone'] else '') + (' Website and' if b['website'] else '')
            + f" independent client reviews from sellers and buyers" + (f"; focus on {spec}" if spec else '') + f". Worked with {first}? Rate them.")
    desc = desc.replace('. independent', '. Independent')

    person = {"@context":"https://schema.org","@type":"Person","name":name,"jobTitle":"Business Broker",
              "url":f"{SITE}/{fname}","description":desc}
    if firm: person["worksFor"] = {"@type":"Organization","name":firm}
    if b['photo']: person["image"] = b['photo']
    same = [u for u in (b['linkedin'], b['website']) if u]
    if same: person["sameAs"] = same
    if b['phone']: person["telephone"] = b['phone']
    if st_name:
        addr = {"@type":"PostalAddress","addressRegion":st}
        if city and city != '—': addr["addressLocality"] = city
        person["address"] = addr
    crumbs = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Home","item":SITE+"/"},
        {"@type":"ListItem","position":2,"name":"Brokers by state","item":SITE+"/business-brokers-by-state.html"}]}
    if st_name:
        crumbs["itemListElement"].append({"@type":"ListItem","position":3,"name":f"Business Brokers in {st_name}","item":f"{SITE}/business-brokers-in-{state_slug(st_name)}.html"})
    if ctx.get('city_page'):
        crumbs["itemListElement"].append({"@type":"ListItem","position":len(crumbs["itemListElement"])+1,"name":f"{city}, {st}","item":f"{SITE}/{ctx['city_page']}"})
    crumbs["itemListElement"].append({"@type":"ListItem","position":len(crumbs["itemListElement"])+1,"name":name,"item":f"{SITE}/{fname}"})
    jsonld = ('<script type="application/ld+json">\n' + json.dumps(person, ensure_ascii=False) + '\n</script>\n'
              '<script type="application/ld+json">\n' + json.dumps(crumbs, ensure_ascii=False) + '\n</script>')
    # (AggregateRating is appended below once reviews are known)

    face = (f'<img class="face" src="{esc(b["photo"])}" alt="{esc(name)}, business broker" onerror="this.outerHTML=\'<div class=&quot;ph&quot;>{initials}</div>\'">'
            if b['photo'] else f'<div class="ph">{initials}</div>')
    logo = f'<img src="{esc(b["logo"])}" alt="{esc(firm)} logo" loading="lazy" onerror="this.remove()">' if b['logo'] else ''
    chips = ''
    if loc_long: chips += f'<span class="chip loc">{esc(loc_long)}</span>'
    for s in [x.strip() for x in b['specialty'].split('|') if x.strip() and x.strip() != '—'][:4]:
        chips += f'<span class="chip">{esc(s)}</span>'
    plinks = []
    if b['website']: plinks.append(f'<a href="{esc(b["website"])}" target="_blank" rel="noopener nofollow">Website</a>')
    if b['linkedin']: plinks.append(f'<a href="{esc(b["linkedin"])}" target="_blank" rel="noopener nofollow">LinkedIn</a>')
    if b['phone']: plinks.append(f'<a href="tel:{esc(re.sub(r"[^0-9+]","",b["phone"]))}">{esc(b["phone"])}</a>')
    verified = ' <span class="vpill" title="This broker has claimed and verified their profile">✓ Verified</span>' if b['claimed_by'] else ''
    state_link = (f' They are one of <a href="/business-brokers-in-{state_slug(st_name)}.html">{n_state} business brokers listed in {st_name}</a> on The Broker Index.' if st_name else '')
    spec_sent = f' Their listed focus areas include {esc(spec)}.' if spec else ''
    firm_sent = f' with {esc(firm)}' if firm and firm != 'Independent' else (' operating independently' if firm == 'Independent' else '')
    review_url = f'/write-a-review.html?broker={b["slug"]}'
    revs = sorted(REVIEWS_BY.get(b['id'], []), key=lambda r: r.get('created_at',''), reverse=True)
    static_live, agg_ld = static_reviews_block(b, revs, first, review_url)
    claim_html = '' if b['claimed_by'] else (
        '<div class="claimbox"><h3>Are you ' + esc(name) + '?</h3>'
        '<p><a href="/claim.html?broker=' + b['slug'] + '"><b>Claim this profile</b></a> — free — to confirm your details, upload your own headshot and logo, show a Verified mark, '
        'and get a monthly report of how clients rate you. Claiming never changes reviews or scores. Then share this page with past clients '
        '— all of them, not just the happy ones.</p></div>')

    body = f'''
<main class="wide app">
  <div class="crumb"><a href="/">Home</a> › <a href="/business-brokers-by-state.html">Brokers by state</a>{' › <a href="/business-brokers-in-' + state_slug(st_name) + '.html">' + esc(st_name) + '</a>' if st_name else ''}{' › <a href="/' + ctx['city_page'] + '">' + esc(city) + '</a>' if ctx.get('city_page') else ''} › {esc(name)}</div>

  <div class="phero">
    {face}
    <div style="min-width:0">
      <h1>{esc(name)}{verified}</h1>
      <div class="firm">{logo}<span>{firm_link(firm)}</span></div>
      <div class="chips">{chips}</div>
      <div class="plinks">{''.join(plinks) if plinks else '<span style="color:var(--mut);font-weight:400">No contact details on file</span>'}</div>
    </div>
    <div class="pacts">
      <a class="btn gold" href="{review_url}">Write a review</a>
      <a class="btn line" id="save-list" href="/account.html">☆ Save to My List</a>
    </div>
  </div>

  <div id="live">{static_live}</div>

  <div class="panel section">
    <h2 style="font-size:20px">About this listing</h2>
    <p style="margin-top:8px;font-size:15px;line-height:1.6;color:var(--ink2)">{esc(name)} is a business broker{firm_sent}{' based in ' + esc(loc_long) if loc_long else ''}.{spec_sent}{state_link} Clients who have worked with {esc(first)} rate the experience on six parameters — professionalism, transparency, consistency, collaboration, command of the deal, and quality of documentation — separately as buyers and as sellers, under our <a href="/methodology.html">published methodology</a>. Listings are free, rankings cannot be bought, and every review is screened before publication.</p>
    <p style="margin-top:10px;font-size:14px;color:var(--ink2)">Choosing a broker? <a href="/find-my-perfect-broker.html">Get matched</a> on location, industry and what matters to you; price your business first with the <a href="/business-valuation-calculator.html">valuation calculator</a>; and run any candidate past <a href="/can-i-trust-my-ma-broker.html">the 12 red flags</a> before signing an exclusive listing. Before the first meeting, read <a href="/questions-to-ask-a-business-broker.html">the eight questions worth asking any broker</a>, <a href="/how-business-brokers-get-paid.html">how broker fees actually work</a>, and <a href="/business-broker-listing-agreement-red-flags.html">the listing-agreement clauses to catch before you sign</a> — three short reads that can save a five-figure mistake.</p>
  </div>

  {peer_links_html(b, ctx)}

  {claim_html}

  {badge_html(b, first)}

  <div class="cta">
    <h4>Worked with {esc(first)}? Rate the experience</h4>
    <p>Three minutes, six parameters, screened for authenticity. Good or bad, your review is what makes broker quality visible to the next owner.</p>
    <a href="{review_url}">Write a review →</a>
  </div>
</main>
<script>document.addEventListener('DOMContentLoaded',function(){{ var t=setInterval(function(){{ if(window.TBI){{ clearInterval(t); TBI.ready.then(function(){{ TBI.renderBrokerLive({json.dumps(b['slug'])}, document.getElementById('live')); }}); }} }},30); }});</script>'''
    if agg_ld: jsonld += '\n<script type="application/ld+json">\n' + json.dumps(agg_ld, ensure_ascii=False) + '\n</script>'
    return head(title, desc, fname, jsonld, ogimg=b['photo'] or None) + body + FOOT

def badge_html(b, first):
    """Backlink + review engine: an embeddable badge for the broker's own site, and a
    ready-to-send review link for their past clients."""
    page = f"{SITE}/{broker_fname(b)}"
    rlink = f"{SITE}/write-a-review.html?broker={b['slug']}"
    snippet = (f'<a href="{page}" title="{esc(b["name"])} on The Broker Index">'
               f'<img src="{SITE}/badge-rated.svg" alt="{esc(b["name"])}: client reviews on The Broker Index" width="220" height="64"></a>')
    return f'''<details class="panel section" {'open' if b['claimed_by'] else ''}>
    <summary style="cursor:pointer;font-weight:700">Are you {esc(first)}? Get your review badge &amp; review link</summary>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:22px;margin-top:14px">
      <div><b>1 · Ask past clients for a review</b>
        <p class="sub" style="margin-top:6px">Send this link to every seller and buyer you've worked with. It opens the review form with you already selected.</p>
        <input readonly value="{esc(rlink)}" onclick="this.select()" style="width:100%;margin-top:8px;padding:9px 11px;border:1px solid var(--line);border-radius:9px;font:inherit;font-size:13px">
        <button type="button" class="btn sm line" style="margin-top:8px" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent='Copied ✓'">Copy link</button></div>
      <div><b>2 · Add the badge to your website</b>
        <p class="sub" style="margin-top:6px">Shows clients you're independently rated and sends them straight to your reviews. Paste this into your site's HTML:</p>
        <a href="{page}"><img src="/badge-rated.svg" alt="Rated on The Broker Index" width="220" height="64" style="margin-top:8px"></a>
        <textarea readonly onclick="this.select()" rows="3" style="width:100%;margin-top:8px;padding:9px 11px;border:1px solid var(--line);border-radius:9px;font:12px/1.4 ui-monospace,monospace">{esc(snippet)}</textarea>
        <button type="button" class="btn sm line" style="margin-top:8px" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent='Copied ✓'">Copy code</button></div>
    </div>
  </details>'''

def peer_links_html(b, ctx):
    """Internal links: other brokers at the same firm, and in the same city."""
    out = ''
    def lst(peers):
        return ''.join(f'<li><a href="/{broker_fname(p)}">{esc(p["name"])}</a>'
                       + (f' <span style="color:var(--mut)">· {esc(p["firm"])}</span>' if p.get('firm') and p['firm'] != b['firm'] else '')
                       + '</li>' for p in peers[:PEER_LINKS_MAX])
    firm_peers, city_peers = ctx.get('firm_peers') or [], ctx.get('city_peers') or []
    firm_ids = {p['slug'] for p in firm_peers[:PEER_LINKS_MAX]}
    city_peers = [p for p in city_peers if p['slug'] not in firm_ids]   # don't list anyone twice
    cols = ''
    if firm_peers:
        more = f'<p style="margin-top:8px;font-size:13.5px"><a href="/{ctx["brand_page"]}">All {esc(ctx["brand_name"])} brokers →</a></p>' if ctx.get('brand_page') else ''
        cols += (f'<div><h2 style="font-size:18px">Other brokers at {esc(b["firm"])}</h2>'
                 f'<ul style="margin-top:8px;padding-left:18px;line-height:1.8;font-size:14.5px">{lst(firm_peers)}</ul>{more}</div>')
    if city_peers or ctx.get('city_page'):
        city = b['city']
        more = (f'<p style="margin-top:8px;font-size:13.5px"><a href="/{ctx["city_page"]}">All business brokers in {esc(city)} →</a></p>' if ctx.get('city_page')
                else (f'<p style="margin-top:8px;font-size:13.5px"><a href="/{ctx["state_page"]}">All business brokers in {esc(ctx["state_name"])} →</a></p>' if ctx.get('state_page') else ''))
        cols += (f'<div><h2 style="font-size:18px">Other business brokers in {esc(city)}</h2>'
                 + (f'<ul style="margin-top:8px;padding-left:18px;line-height:1.8;font-size:14.5px">{lst(city_peers)}</ul>' if city_peers else '') + f'{more}</div>')
    if cols:
        out = f'<div class="panel section" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:22px">{cols}</div>'
    return out

def static_reviews_block(b, revs, first, review_url):
    """Static HTML for the score + reviews so crawlers see the unique content without JS.
    Plain (unweighted) averages here; _app.js swaps in the weighted score on load."""
    def overall(r):
        v = [float(x) for x in (r.get('ratings') or {}).values() if 1 <= float(x) <= 5]
        return (sum(v) / len(v)) * 2 if v else None
    ov = [x for x in (overall(r) for r in revs) if x is not None]
    if not ov:
        return (f'<div class="panel"><div class="scorebox"><div class="lab">Overall</div><div class="big" style="font-size:22px;color:var(--mut)">Not yet rated</div><div class="n">Be the first to rate {esc(first)}</div></div></div>'
                f'<div class="section"><div class="sechead"><h2>Reviews <span class="chip">0</span></h2><a class="btn gold" href="{review_url}">Write a review</a></div><p class="hint">No reviews yet. Worked with {esc(first)}? Your review starts their record.</p></div>', None)
    avg = sum(ov) / len(ov)
    def side_avg(side):
        xs = [overall(r) for r in revs if r.get('side') == side]; xs = [x for x in xs if x is not None]
        return (sum(xs) / len(xs), len(xs)) if xs else None
    sa, ba = side_avg('seller'), side_avg('buyer')
    box = lambda lab, v, n, cls='': (f'<div class="panel {cls}"><div class="scorebox"><div class="lab">{lab}</div>' + (f'<div class="big">{v:.2f}<small>/ 10</small></div><div class="n">{n} review{"" if n==1 else "s"}</div>' if v is not None else '<div class="big" style="font-size:18px;color:var(--mut)">Not yet rated</div>') + '</div></div>')
    html_out = '<div class="cols3">' + box('Overall', avg, len(ov), 'navy') + box('Rated by sellers', sa[0] if sa else None, sa[1] if sa else 0) + box('Rated by buyers', ba[0] if ba else None, ba[1] if ba else 0) + '</div>'
    # parameter averages
    prow = ''
    for k, lab in PARAM_NAMES:
        vs = [float((r.get('ratings') or {}).get(k, 0)) for r in revs if (r.get('ratings') or {}).get(k)]
        if vs:
            m = sum(vs) / len(vs) * 2
            prow += f'<div class="prow"><span>{lab}</span><span class="bar"><i style="width:{m*10:.0f}%"></i></span><b>{m:.2f}</b></div>'
    if prow: html_out += f'<div class="panel section"><h2 style="font-size:20px">Rated parameters</h2><div class="params">{prow}</div></div>'
    items = ''
    for r in revs[:20]:
        o = overall(r); p = TIERS.get(r.get('author_id'), {})
        when = (r.get('created_at') or '')[:10]
        try: when = datetime.date.fromisoformat(when).strftime('%b %Y')
        except Exception: pass
        side = r.get('side') or ''
        items += (f'<div class="rev"><div class="rtop"><span class="who">{esc(p.get("username") or "Member")}</span>'
                  + ('<span class="vbadge">Verified</span>' if p.get('tier') == 'verified' else '')
                  + (f'<span class="sidetag {"sell" if side=="seller" else "buy"}">{side.title()}</span>' if side in ('seller','buyer') else '')
                  + (f'<span class="rscore">{o:.2f}<small style="color:var(--mut);font-weight:400"> /10</small></span>' if o is not None else '')
                  + f'<time>{esc(when)}</time></div>'
                  + (f'<div class="rtxt">{esc(r.get("text") or "")}</div>' if r.get('text') else '')
                  + f'<div class="rctx">{esc(" · ".join(x for x in (r.get("stage"), r.get("industry"), r.get("deal_size")) if x))}</div></div>')
    html_out += f'<div class="section"><div class="sechead"><h2>Reviews <span class="chip">{len(revs)}</span></h2><a class="btn gold" href="{review_url}">Write a review</a></div>{items}</div>'
    agg = {"@context":"https://schema.org","@type":"Person","name":b['name'],"url":f"{SITE}/{broker_fname(b)}",
           "aggregateRating":{"@type":"AggregateRating","ratingValue":round(avg,2),"bestRating":10,"worstRating":0,"ratingCount":len(ov)},
           "review":[{"@type":"Review","author":{"@type":"Person","name":TIERS.get(r.get('author_id'),{}).get('username') or 'Member'},
                      "datePublished":(r.get('created_at') or '')[:10],"reviewBody":(r.get('text') or '')[:500],
                      "reviewRating":{"@type":"Rating","ratingValue":round(overall(r),2),"bestRating":10,"worstRating":0}}
                     for r in revs[:10] if overall(r) is not None]}
    return html_out, agg

# ---------------------------------------------------------------- state pages
def broker_card(b):
    fname = broker_fname(b)
    face = f'<img class="face" src="{esc(b["photo"])}" alt="{esc(b["name"])}" loading="lazy" onerror="this.style.display=\'none\'">' if b['photo'] else ''
    city = b['city'] if b['city'] and b['city'] != '—' else ''
    spec = b['specialty'] if b['specialty'] and b['specialty'] != '—' else ''
    if len(spec) > 70: spec = spec[:67] + '…'
    meta = ' · '.join(esc(x) for x in (city, spec) if x)
    lnks = [f'<a href="/{fname}"><b>Profile &amp; reviews →</b></a>']
    if b['website']: lnks.append(f'<a href="{esc(b["website"])}" target="_blank" rel="noopener nofollow">Website</a>')
    if b['linkedin']: lnks.append(f'<a href="{esc(b["linkedin"])}" target="_blank" rel="noopener nofollow">LinkedIn</a>')
    return f'''<div class="bcard">
  <div class="top">{face}<div><div class="nm"><a href="/{fname}">{esc(b['name'])}</a>{' <span class="vpill">✓</span>' if b['claimed_by'] else ''}</div><div class="fm">{esc(b['firm'])}</div></div></div>
  <div class="meta">{meta}</div>
  <div class="lnks">{' '.join(lnks)}</div>
</div>'''

def state_glance_html(st, brokers, city_links=None):
    """Data-driven, state-specific summary so every state page carries unique content."""
    name = STATES[st]; n = len(brokers)
    city_page = {c.lower(): f for c, _, f in (city_links or [])}
    cities = collections.Counter(b['city'].strip() for b in brokers if b['city'] and b['city'] != '—')
    firms = collections.Counter(b['firm'].strip() for b in brokers if b['firm'] and b['firm'] not in ('Independent', '—'))
    specs = collections.Counter(s.strip() for b in brokers for s in b['specialty'].split('|') if s.strip() and s.strip() != '—')
    indep = sum(1 for b in brokers if (b['firm'] or '') in ('', 'Independent', '—') or firms.get(b['firm'].strip(), 0) == 1)
    claimed = sum(1 for b in brokers if b['claimed_by'])
    def city_li(c, k):
        f = city_page.get(c.lower())
        return f'<li>{f'<a href="/{f}">{esc(c)}</a>' if f else esc(c)} — {k}</li>'
    def firm_li(f, k):
        br = brand_of(f)
        return f'<li>{esc(f)} — {k}</li>'
    top_c = ''.join(city_li(c, k) for c, k in cities.most_common(6))
    top_f = ''.join(firm_li(f, k) for f, k in firms.most_common(5) if k > 1)
    top_s = ', '.join(f'{esc(s)} ({k})' for s, k in specs.most_common(5))
    lic_html, _ = license_blurb(st)
    lic_short = ('Real estate license <strong>required</strong>' if st in RE_LICENSE_STATES else
                 ('Registration with the Secretary of State required' if st == 'IL' else 'No business-broker license required'))
    if st == 'NV': lic_short = 'Real estate license <strong>plus</strong> business-broker permit required'
    stats = [(str(n), 'brokers listed'), (str(len(cities)), 'cities covered'), (str(len(firms)), 'firms'), (str(claimed), 'verified profiles')]
    tiles = ''.join(f'<div class="panel" style="text-align:center;padding:14px"><div style="font:650 26px/1 Fraunces,Georgia,serif">{v}</div><div class="sub" style="margin-top:4px">{l}</div></div>' for v, l in stats)
    lists = ''
    if top_c: lists += f'<div><b>Where {name} brokers are based</b><ul style="margin-top:6px;padding-left:18px;line-height:1.8;font-size:14.5px">{top_c}</ul></div>'
    if top_f: lists += f'<div><b>Firms with the most brokers listed</b><ul style="margin-top:6px;padding-left:18px;line-height:1.8;font-size:14.5px">{top_f}</ul></div>'
    spec_p = (f'<p style="max-width:720px;font-size:14.5px;margin-top:14px"><b>Most common listed specialties in {name}:</b> {top_s}. '
              f'If your business is in a niche, <a href="/industry-specific-business-broker.html">a broker who knows your industry</a> can be worth a higher multiple.</p>') if top_s else ''
    indep_p = (f'<p style="max-width:720px;font-size:14.5px"><b>{indep} of {n}</b> {name} brokers listed here work independently or at a single-broker firm; '
               f'the rest belong to multi-broker firms or national networks. Neither is better by default — <a href="/business-broker-vs-ma-advisor.html">fit and deal size matter more</a>.</p>') if n >= 3 else ''
    return f'''
  <h2 style="margin-top:30px">{name} business brokers at a glance</h2>
  <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin-top:12px">{tiles}</div>
  <div class="panel section" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:22px">{lists}</div>
  {spec_p}
  {indep_p}
  <h2 style="margin-top:24px">Licensing: {lic_short.replace('<strong>','').replace('</strong>','')}</h2>
  <p style="max-width:720px">{lic_html}</p>'''

def gen_state_page(st, brokers, city_links=None):
    name = STATES[st]; n = len(brokers)
    fname = f'business-brokers-in-{state_slug(name)}.html'
    lic_html, lic_ans = license_blurb(st)
    city_nav = ''
    if city_links:
        city_nav = ('<p style="max-width:720px;font-size:14px"><strong>Browse by city:</strong> '
                    + ' · '.join(f'<a href="/{cf}">{esc(c)} ({cn})</a>' for c, cn, cf in city_links) + '</p>')
    brokers = sorted(brokers, key=lambda b: b['name'].lower())
    cities = collections.Counter(b['city'] for b in brokers if b['city'] and b['city'] != '—')
    topcities = [c for c, _ in cities.most_common(4)]
    firms = collections.Counter(b['firm'] for b in brokers if b['firm'])
    topfirms = [f for f, c in firms.most_common(3) if c > 1]
    plural = 'broker' if n == 1 else 'brokers'
    city_txt = (f", with listings concentrated in {', '.join(topcities[:-1])} and {topcities[-1]}" if len(topcities) > 1
                else (f", based in {topcities[0]}" if topcities else ''))
    firm_txt = f" National networks like {' and '.join(topfirms[:2])} are represented alongside independent firms." if topfirms else ''
    title = f'Business Brokers in {name} ({n} Listed) — Reviews & Ratings | The Broker Index'
    desc = f'Compare {n} business {plural} in {name} by independent client reviews: how sellers and buyers rated each one, firms, specialties and contact links. Get matched to the right {name} broker for your sale.'
    itemlist = {"@context":"https://schema.org","@type":"ItemList","name":f"Business Brokers in {name}","numberOfItems":n,
        "itemListElement":[{"@type":"ListItem","position":i+1,"name":b['name'],"url":f"{SITE}/{broker_fname(b)}"} for i, b in enumerate(brokers)]}
    faq = {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":f"How many business brokers are there in {name}?",
         "acceptedAnswer":{"@type":"Answer","text":f"The Broker Index currently lists {n} M&A business {plural} operating in {name}, compiled from public professional directory data. Each listing carries independent client ratings once reviews are submitted."}},
        {"@type":"Question","name":f"How do I check a business broker's reputation in {name}?",
         "acceptedAnswer":{"@type":"Answer","text":"Search the broker on The Broker Index to see client ratings across six parameters, split by whether the reviewer was a buyer or a seller, then verify their license if your state requires one, ask for references from closed deals, and check how long they've been brokering in your industry."}},
        {"@type":"Question","name":f"How much do business brokers charge in {name}?",
         "acceptedAnswer":{"@type":"Answer","text":"Fees in every state follow the same national patterns: roughly 8-12% success fees for main-street businesses under $2M (10% is most common), and tiered Double Lehman formulas on larger deals. Minimum fees of $10,000-$25,000 are common."}},
        {"@type":"Question","name":f"Do business brokers need a license in {name}?",
         "acceptedAnswer":{"@type":"Answer","text":lic_ans}}]}
    jsonld = ('<script type="application/ld+json">\n' + json.dumps(itemlist, ensure_ascii=False) + '\n</script>\n'
              '<script type="application/ld+json">\n' + json.dumps(faq, ensure_ascii=False) + '\n</script>')
    cards = '\n'.join(broker_card(b) for b in brokers)
    body = f'''
<div class="wide">
  <div class="crumb"><a href="/">Home</a> › <a href="/business-brokers-by-state.html">Brokers by state</a> › {name}</div>
  <h1>Business Brokers in {name}</h1>
  <p style="max-width:720px">The Broker Index lists <strong>{n} M&amp;A business {plural} in {name}</strong>{city_txt}.{firm_txt} Every broker below has a profile page and is rated by clients on six parameters — separately by buyers and by sellers — using the <a href="/methodology.html">same published methodology</a>. Listings are free and cannot be bought; ratings come only from members.</p>
  <p style="max-width:720px;font-size:14px">Selling in {name}? <a href="/find-my-perfect-broker.html">Get matched to a broker</a> in two minutes, price realistically with the <a href="/business-valuation-calculator.html">free valuation calculator</a>, and read <a href="/how-business-brokers-get-paid.html">how broker fees work</a> before you sign. See also <a href="/business-brokerage-firms.html">every brokerage firm we track</a>, each with its own reviews page.</p>
  {city_nav}
{state_glance_html(st, brokers, city_links)}

  <h2 style="margin-top:34px">All {n} business {plural} in {name}</h2>
  <div class="bgrid">
{cards}
  </div>
  <p style="font-size:12.5px;color:var(--mut)">Worked with one of these brokers? <a href="/write-a-review.html">Write a review</a> — it takes three minutes and helps the next seller. Broker details compiled from publicly available directory information; brokers can <a href="/claim.html">claim their profile</a> to correct a listing.</p>

  <h2 style="margin-top:40px">FAQ</h2>
  <h3>How many business brokers are there in {name}?</h3>
  <p>The Broker Index currently lists {n} business {plural} operating in {name}. Coverage grows as brokers and members request listings.</p>
  <h3>How do I check a broker's reputation in {name}?</h3>
  <p>Look them up here for client ratings, ask for references from recently closed deals in your size range, and confirm relevant credentials (CBI, M&amp;AMI) and any state license requirements. Our guide to <a href="/can-i-trust-my-ma-broker.html">vetting an M&amp;A broker</a> walks through the full checklist.</p>
  <h3>How much do business brokers charge in {name}?</h3>
  <p>The same national patterns apply in {name}: 8–12% success fees under $2M (10% typical), Double Lehman tiers above that, and $10k–$25k minimum fees. Full breakdown in <a href="/how-business-brokers-get-paid.html">our fee guide</a>.</p>
  <h3>Do business brokers need a license in {name}?</h3>
  <p>{lic_html}</p>
{guides_panel(name)}

  <div class="cta">
    <h4>Rate a {name} broker you've worked with</h4>
    <p>Reviews from real sellers and buyers are what make broker quality visible. Good or bad, your experience helps the next owner.</p>
    <a href="/write-a-review.html">Write a review →</a>
  </div>
</div>
'''
    return fname, head(title, desc, fname, jsonld) + body + FOOT

def gen_city_page(st, city, brokers, state_fname):
    stname = STATES[st]; n = len(brokers)
    fname = f'business-brokers-in-{city_slug(city)}-{st.lower()}.html'
    brokers = sorted(brokers, key=lambda b: b['name'].lower())
    plural = 'broker' if n == 1 else 'brokers'
    firms = collections.Counter(b['firm'] for b in brokers if b['firm'] and b['firm'] != 'Independent')
    topfirms = [f for f, c in firms.most_common(2) if c > 1]
    firm_txt = f" Firms represented include {' and '.join(topfirms)}." if topfirms else ''
    _, lic_ans = license_blurb(st)
    title = f'Business Brokers in {city}, {st} ({n} Listed) — Reviews & Ratings | The Broker Index'
    desc = f'Compare {n} business {plural} in {city}, {stname} by independent client reviews: ratings from sellers and buyers, firms, specialties and contact links. Free to browse.'
    itemlist = {"@context":"https://schema.org","@type":"ItemList","name":f"Business Brokers in {city}, {st}","numberOfItems":n,
        "itemListElement":[{"@type":"ListItem","position":i+1,"name":b['name'],"url":f"{SITE}/{broker_fname(b)}"} for i, b in enumerate(brokers)]}
    faq = {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":f"How many business brokers are there in {city}, {stname}?",
         "acceptedAnswer":{"@type":"Answer","text":f"The Broker Index currently lists {n} M&A business {plural} based in {city}, {stname}, each with a profile page carrying independent client ratings once reviews are submitted."}},
        {"@type":"Question","name":f"Do business brokers in {city} need a license?",
         "acceptedAnswer":{"@type":"Answer","text":lic_ans}},
        {"@type":"Question","name":f"How do I choose a business broker in {city}?",
         "acceptedAnswer":{"@type":"Answer","text":f"Compare {city} brokers on independent client reviews, ask each for references from deals closed in your size range and industry, and interview at least two before signing an exclusive listing agreement. Local knowledge matters for leases and licensing, but deal competence matters more."}}]}
    crumbs = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Home","item":SITE+"/"},
        {"@type":"ListItem","position":2,"name":"Brokers by state","item":SITE+"/business-brokers-by-state.html"},
        {"@type":"ListItem","position":3,"name":f"Business Brokers in {stname}","item":f"{SITE}/{state_fname}"},
        {"@type":"ListItem","position":4,"name":f"{city}, {st}","item":f"{SITE}/{fname}"}]}
    jsonld = ''.join('<script type="application/ld+json">\n' + json.dumps(x, ensure_ascii=False) + '\n</script>\n' for x in (itemlist, faq, crumbs)).rstrip()
    cards = '\n'.join(broker_card(b) for b in brokers)
    body = f'''
<div class="wide">
  <div class="crumb"><a href="/">Home</a> › <a href="/business-brokers-by-state.html">Brokers by state</a> › <a href="/{state_fname}">{stname}</a> › {esc(city)}</div>
  <h1>Business Brokers in {esc(city)}, {stname}</h1>
  <p style="max-width:720px">The Broker Index lists <strong>{n} M&amp;A business {plural} based in {esc(city)}, {stname}</strong>.{firm_txt} Every broker below has a profile page and is rated by clients on six parameters — separately by buyers and by sellers — under the <a href="/methodology.html">same published methodology</a>. Listings are free and cannot be bought; ratings come only from members.</p>
  <p style="max-width:720px;font-size:14px">Selling in {esc(city)}? <a href="/find-my-perfect-broker.html">Get matched to a broker</a> in two minutes, price realistically with the <a href="/business-valuation-calculator.html">free valuation calculator</a>, and see <a href="/{state_fname}">all {stname} brokers</a> if you'd cast a wider net.</p>

  <div class="bgrid">
{cards}
  </div>
  <p style="font-size:12.5px;color:var(--mut)">Worked with one of these brokers? <a href="/write-a-review.html">Write a review</a> — it takes three minutes and helps the next seller. Broker details compiled from publicly available directory information; brokers can <a href="/claim.html">claim their profile</a> to correct a listing.</p>

  <h2 style="margin-top:40px">FAQ</h2>
  <h3>How many business brokers are there in {esc(city)}?</h3>
  <p>The Broker Index currently lists {n} business {plural} based in {esc(city)}, {stname}. Nearby brokers may also serve the area — see the full <a href="/{state_fname}">{stname} directory</a>.</p>
  <h3>Do business brokers in {esc(city)} need a license?</h3>
  <p>{lic_ans} More in the licensing section of our <a href="/{state_fname}">{stname} page</a>.</p>
  <h3>How do I choose a business broker in {esc(city)}?</h3>
  <p>Compare client reviews here, ask for references from closed deals in your size range, and interview at least two candidates. Our guide to <a href="/questions-to-ask-a-business-broker.html">the eight questions worth asking</a> is the place to start.</p>
{guides_panel(esc(city))}

  <div class="cta">
    <h4>Rate a {esc(city)} broker you've worked with</h4>
    <p>Reviews from real sellers and buyers are what make broker quality visible. Good or bad, your experience helps the next owner.</p>
    <a href="/write-a-review.html">Write a review →</a>
  </div>
</div>
'''
    return fname, head(title, desc, fname, jsonld) + body + FOOT

# ---------------------------------------------------------------- firm pages
def gen_firm_page(slug, brand, brokers, national=True):
    fname = f'{slug}-reviews.html'
    n = len(brokers)
    by_st = collections.defaultdict(list)
    for b in brokers: by_st[b['state'] if b['state'] in STATES else 'Other'].append(b)
    nstates = len([s for s in by_st if s != 'Other'])
    # plain average across all published reviews of this brand's listed brokers
    revs = [r for b in brokers for r in REVIEWS_BY.get(b['id'], [])]
    def overall(r):
        v = [float(x) for x in (r.get('ratings') or {}).values() if 1 <= float(x) <= 5]
        return (sum(v) / len(v)) * 2 if v else None
    ov = [x for x in (overall(r) for r in revs) if x is not None]
    # Static fallback for crawlers; _app.js (renderFirmLive) replaces it with the live
    # firm rating: direct firm reviews + the rating calculated from its brokers.
    if len(ov) >= 5:
        avg = sum(ov) / len(ov)
        from_brokers = (f'<div class="big">{avg:.2f}<small>/ 10</small></div><div class="n">{len(ov)} review{"" if len(ov)==1 else "s"} of its brokers</div>')
        agg_txt = f"Across the {brand} brokers listed on The Broker Index, clients currently rate their experience {avg:.1f}/10 over {len(ov)} published reviews. Members can also rate {brand} directly as a firm on this page. Office quality varies, so check the individual broker's page."
    else:
        from_brokers = '<div class="big" style="font-size:20px;color:var(--mut)">Not yet rated</div><div class="n">Fills in as its brokers are reviewed</div>'
        agg_txt = f"Not enough published reviews yet for a firm-wide number. Members can rate {brand} directly as a firm on this page, and each {brand} broker's own page shows their rating as soon as clients submit reviews."
    rate_url = f'/write-a-review.html?firm={slug}'
    scorebox = (f'<div class="cols3"><div class="panel navy"><div class="scorebox"><div class="lab">Firm rating</div><div class="big" style="font-size:20px">Collecting reviews</div><div class="n">Direct firm reviews + its brokers’ ratings</div></div></div>'
                f'<div class="panel"><div class="scorebox"><div class="lab">Rated directly</div><div class="big" style="font-size:20px;color:var(--mut)">Not yet rated</div><div class="n"><a href="{rate_url}">Rate {esc(brand)}</a></div></div></div>'
                f'<div class="panel"><div class="scorebox"><div class="lab">From its brokers’ ratings</div>{from_brokers}</div></div></div>')
    title = f'{brand} Reviews — Independent Broker Ratings | The Broker Index'
    desc = (f'Independent client reviews of {brand} business brokers: {n} brokers listed across {nstates} states, each rated separately by the sellers and buyers who worked with them. Not affiliated with {brand}.')
    itemlist = {"@context":"https://schema.org","@type":"ItemList","name":f"{brand} brokers on The Broker Index","numberOfItems":n,
        "itemListElement":[{"@type":"ListItem","position":i+1,"name":b['name'],"url":f"{SITE}/{broker_fname(b)}"} for i, b in enumerate(sorted(brokers, key=lambda x: x['name'].lower()))]}
    faq = {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":f"Is {brand} legitimate?",
         "acceptedAnswer":{"@type":"Answer","text":(f"{brand} is an established brokerage network; The Broker Index lists {n} of its brokers across {nstates} states. Like most national brokerage brands it operates through local offices, so the experience depends heavily on the individual broker — which is why reviews here are collected per broker, not per brand." if national else f"{brand} is a business brokerage with {n} brokers listed on The Broker Index. Check each broker's license where the state requires one, ask for references from recently closed deals, and read client reviews on each broker's page.")}},
        {"@type":"Question","name":f"What do {brand} reviews say?",
         "acceptedAnswer":{"@type":"Answer","text":agg_txt}},
        {"@type":"Question","name":f"How much does {brand} charge to sell a business?",
         "acceptedAnswer":{"@type":"Answer","text":"Fees are set office by office and follow the industry's standard patterns: roughly 8-12% success fees on main-street businesses (10% is most common), minimum fees of $10,000-$25,000, and tiered formulas on larger deals. Get the fee schedule in writing and compare it against our fee guide before signing."}}]}
    jsonld = ''.join('<script type="application/ld+json">\n' + json.dumps(x, ensure_ascii=False) + '\n</script>\n' for x in (itemlist, faq)).rstrip()
    sections = ''
    for st in sorted(by_st, key=lambda s: (s == 'Other', STATES.get(s, 'zzz'))):
        lst = sorted(by_st[st], key=lambda b: b['name'].lower())
        stname = STATES.get(st, 'Other locations')
        link = f' · <a href="/business-brokers-in-{state_slug(stname)}.html" style="font-size:14px;font-weight:400">all {stname} brokers</a>' if st in STATES else ''
        sections += f'\n  <h2 style="margin-top:34px">{stname} <span class="chip">{len(lst)}</span>{link}</h2>\n  <div class="bgrid">\n' + '\n'.join(broker_card(b) for b in lst) + '\n  </div>'
    body = f'''
<div class="wide">
  <div class="crumb"><a href="/">Home</a> › <a href="/business-brokerage-firms.html">Brokerages</a> › {esc(brand)}</div>
  <h1>{esc(brand)} Reviews</h1>
  <p style="max-width:720px">Looking for independent reviews of <strong>{esc(brand)}</strong>? The Broker Index lists <strong>{n} {esc(brand)} brokers across {nstates} states</strong>, each rated separately — on professionalism, transparency, consistency, collaboration, command of the deal and documentation — by the sellers and buyers who actually worked with them. National brands operate through local offices, so the broker matters more than the logo: two offices of the same network can deliver very different experiences. The Broker Index is independent and not affiliated with {esc(brand)}; listings are free and <a href="/methodology.html">rankings cannot be bought</a>.</p>
  <div class="section" id="firm-live" data-firm="{esc(slug)}">{scorebox}
    <div class="section"><div class="sechead"><h2>Reviews of {esc(brand)}</h2><a class="btn gold" href="{rate_url}">Rate this brokerage</a></div></div>
  </div>
  <div class="cols2 section" style="grid-template-columns:1fr 1fr">
    <div class="panel"><b>Before you sign with any office</b><p class="sub">Read <a href="/questions-to-ask-a-business-broker.html">the 8 questions to ask first</a> and <a href="/business-broker-listing-agreement-red-flags.html">the listing-agreement red flags</a>.</p></div>
    <div class="panel"><b>Worked with {esc(brand)}?</b><p class="sub"><a href="{rate_url}">Rate the firm</a> — fees, marketing, support — and <a href="/write-a-review.html">review your broker</a> separately. Three minutes each, screened for authenticity, good or bad.</p></div>
  </div>
{sections}

  <h2 style="margin-top:40px">FAQ</h2>
  <h3>Is {esc(brand)} legitimate?</h3>
  <p>{(f"{esc(brand)} is an established brokerage network — we list {n} of its brokers across {nstates} states. The experience depends heavily on the individual broker and office, which is why reviews here are per broker, not per brand." if national else f"{esc(brand)} is a business brokerage with {n} brokers listed here. Check each broker's license where your state requires one, ask for references from recently closed deals, and read the client reviews on each broker's page.")}</p>
  <h3>What do {esc(brand)} reviews say?</h3>
  <p>{agg_txt}</p>
  <h3>How much does {esc(brand)} charge?</h3>
  <p>Fees are set office by office, following the industry's standard patterns: 8–12% success fees on main-street deals, $10k–$25k minimums, tiered formulas above $2M. Details in <a href="/how-business-brokers-get-paid.html">our fee guide</a> — and get any quote in writing.</p>
{guides_panel('')}

  <div class="cta">
    <h4>Worked with {esc(brand)}? Rate the firm</h4>
    <p>Fees and contract terms, marketing, office support, accountability. Your review is what makes firm quality visible to the next owner. Screened before publication.</p>
    <a href="{rate_url}">Rate this brokerage →</a>
  </div>
</div>
<script>document.addEventListener('DOMContentLoaded',function(){{ var t=setInterval(function(){{ if(window.TBI){{ clearInterval(t); TBI.ready.then(function(){{ TBI.renderFirmLive(document.getElementById('firm-live')); }}); }} }},30); }});</script>'''
    return fname, head(title, desc, fname, jsonld) + body + FOOT

def gen_firm_index(firm_rows):
    fname = 'business-brokerage-firms.html'
    def overall(r):
        v = [float(x) for x in (r.get('ratings') or {}).values() if 1 <= float(x) <= 5]
        return (sum(v) / len(v)) * 2 if v else None
    rows = []
    for name, f, lst, national in firm_rows:
        ov = [x for x in (overall(r) for b in lst for r in REVIEWS_BY.get(b['id'], [])) if x is not None]
        avg = sum(ov) / len(ov) if len(ov) >= 5 else None
        nst = len({b['state'] for b in lst if b['state'] in STATES})
        rows.append((name, f, len(lst), nst, avg, len(ov), national))
    # Not a ranking: firms are listed by size, never ordered by score (owner decision, Dec 1 2026).
    rows.sort(key=lambda r: (-r[2], r[0].lower()))
    trs = ''.join(
        f'<tr>'
        f'<td style="padding:10px 8px"><a href="/{f}"><b>{esc(n)}</b></a>{" <span class=\"chip\">National</span>" if nat else ""}</td>'
        f'<td style="padding:10px 8px;text-align:right">{c}</td><td style="padding:10px 8px;text-align:right">{s}</td>'
        f'<td style="padding:10px 8px;text-align:right">{(f"{a:.1f}/10" if a is not None else "<span style=\"color:var(--mut)\">Not yet rated</span>")}</td>'
        f'<td style="padding:10px 8px;text-align:right">{rv}</td>'
        f'<td style="padding:10px 8px;text-align:right"><a href="/write-a-review.html?firm={f[:-len("-reviews.html")]}">Rate</a></td></tr>'
        for i, (n, f, c, s, a, rv, nat) in enumerate(rows))
    title = f'Business Brokerage Firms — {len(rows)} Firms Reviewed | The Broker Index'
    desc = f'{len(rows)} business brokerage firms, from national networks like Transworld and Sunbelt to local brokerages: brokers listed, states covered, and independent client reviews of each firm and its brokers.'
    itemlist = {"@context":"https://schema.org","@type":"ItemList","name":"Business brokerage firms","numberOfItems":len(rows),
        "itemListElement":[{"@type":"ListItem","position":i+1,"name":r[0],"url":f"{SITE}/{r[1]}"} for i, r in enumerate(rows)]}
    jsonld = '<script type="application/ld+json">\n' + json.dumps(itemlist, ensure_ascii=False) + '\n</script>'
    body = f'''
<div class="wide">
  <div class="crumb"><a href="/">Home</a> › Brokerage firms</div>
  <h1>Business brokerage firms</h1>
  <p style="max-width:720px">{len(rows)} brokerage firms with two or more brokers on The Broker Index, from national networks to single-office shops, listed by size. Each firm has its own page where members rate the firm directly, alongside a rating calculated from its brokers' reviews. <b>Firms are not ranked against each other yet</b> — that waits until there are enough reviews to make it fair. The score below is the plain average of published reviews of a firm's brokers, shown once it has 5 or more. See the <a href="/methodology.html">methodology</a>.</p>
  <div style="overflow-x:auto;margin-top:18px">
  <table style="width:100%;border-collapse:collapse;font-size:15px;min-width:640px">
    <thead><tr style="text-align:left;font-size:12.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.4px;border-bottom:2px solid var(--ink)">
      <th style="padding:10px 8px">Firm</th><th style="padding:10px 8px;text-align:right">Brokers</th><th style="padding:10px 8px;text-align:right">States</th><th style="padding:10px 8px;text-align:right">Brokers' score</th><th style="padding:10px 8px;text-align:right">Reviews</th><th style="padding:10px 8px"></th></tr></thead>
    <tbody>{trs}</tbody>
  </table>
  </div>
  <p style="font-size:13px;color:var(--mut);margin-top:12px">Individual brokers matter more than the logo: two offices of the same firm can deliver very different experiences. Compare the brokers themselves on each firm's page, or <a href="/business-brokers-by-state.html">browse brokers by state</a>.</p>
  <div class="cta">
    <h4>Worked with one of these firms?</h4>
    <p>Rate the firm itself, and the broker you worked with. Both show on the firm's page.</p>
    <a href="/write-a-review.html?mode=firm">Rate a brokerage →</a>
  </div>
</div>
'''
    return fname, head(title, desc, fname, jsonld, nav='tools') + body + FOOT

def gen_state_index(by_state, state_files):
    fname = 'business-brokers-by-state.html'
    total = sum(len(v) for v in by_state.values())
    title = 'Business Brokers by State — Directory, Reviews & Ratings | The Broker Index'
    desc = f'Find and compare {total} M&A business brokers across {len(by_state)} states. Independent client reviews, split by buyer and seller, on transparency, professionalism and deal execution. Free to browse.'
    links = '\n'.join(f'<a href="/{state_files[st]}">{STATES[st]}<span>{len(by_state[st])}</span></a>'
                      for st in sorted(by_state, key=lambda s: STATES[s]))
    jsonld = '<script type="application/ld+json">\n' + json.dumps({
        "@context":"https://schema.org","@type":"CollectionPage","name":"Business Brokers by State",
        "url":f"{SITE}/{fname}","isPartOf":{"@type":"WebSite","name":"The Broker Index","url":SITE}}, ensure_ascii=False) + '\n</script>'
    body = f'''
<div class="wide">
  <div class="crumb"><a href="/">Home</a> › Brokers by state</div>
  <h1>Business brokers by state</h1>
  <p style="max-width:720px">The Broker Index lists <strong>{total} M&amp;A business brokers across {len(by_state)} states</strong>. Pick your state to see who operates there, their firms and specialties, and their independent client ratings. Listings are free and cannot be bought; scores follow our <a href="/methodology.html">published methodology</a>.</p>
  <div class="stgrid">
{links}
  </div>
  <p style="font-size:14px;color:var(--ink2);max-width:720px">Don't see your broker? <a href="/write-a-review.html">Add them with a review</a> — brokers are added from public directory information and member requests, and being listed is always free.</p>
  <div class="cta">
    <h4>Selling a business? Get matched before you pick</h4>
    <p>Four questions — location, industry, revenue, what matters to you — and five ranked brokers with the reasons.</p>
    <a href="/find-my-perfect-broker.html">Find my perfect broker →</a>
  </div>
</div>
'''
    return fname, head(title, desc, fname, jsonld, nav='tools') + body + FOOT

# ---------------------------------------------------------------- sitemap
def gen_sitemap(broker_files, state_files, city_files=(), firm_files=()):
    core = [('', '1.0', 'daily'),
            ('find-my-perfect-broker.html', '0.9', 'weekly'),
            ('write-a-review.html', '0.8', 'monthly'),
            ('brokerage-rankings.html', '0.8', 'weekly'),
            ('tools.html', '0.8', 'monthly'),
            ('prospective-sellers.html', '0.8', 'monthly'),
            ('prospective-buyers.html', '0.8', 'monthly'),
            ('articles.html', '0.8', 'daily'),
            ('business-valuation-calculator.html', '0.8', None),
            ('sde-calculator.html', '0.8', None),
            ('business-brokers-by-state.html', '0.8', 'weekly'),
            ('claim.html', '0.6', None),
            ('about.html', '0.6', None), ('methodology.html', '0.6', None),
            ('privacy.html', '0.2', None), ('terms.html', '0.2', None)]
    skip = {'index.html', 'account.html', 'admin.html'} | {p for p, _, _ in core} | set(firm_files)
    articles = sorted(f for f in os.listdir(OUT) if f.endswith('.html') and f not in skip
                      and not f.startswith('broker-') and not f.startswith('business-brokers-in-')
                      and not f.startswith('google') and not f.startswith('index')   # "index (3).html" etc. are junk — delete them from the repo
                      and ' ' not in f)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    def add(path, pri, freq=None):
        cf = f'<changefreq>{freq}</changefreq>' if freq else ''
        lines.append(f' <url><loc>{SITE}/{path}</loc><lastmod>{TODAY}</lastmod>{cf}<priority>{pri}</priority></url>')
    for p, pri, freq in core: add(p, pri, freq)
    for a in articles: add(a, '0.7')
    for f in sorted(firm_files): add(f, '0.7', 'weekly')
    for f in sorted(state_files.values()): add(f, '0.7', 'weekly')
    for f in sorted(city_files): add(f, '0.6', 'weekly')
    for f in sorted(broker_files): add(f, '0.5', 'monthly')
    lines.append('</urlset>')
    return '\n'.join(lines) + '\n'

# ---------------------------------------------------------------- main
def main():
    brokers = load_brokers()
    by_state = collections.defaultdict(list)
    for b in brokers:
        if b['state'] in STATES: by_state[b['state']].append(b)

    # cities with enough brokers get their own page
    # group by normalized city ("Salt Lake City" / "salt lake city" → one page); display the most common spelling
    by_city_n = collections.defaultdict(list)
    for b in brokers:
        city = b['city'].strip()
        if b['state'] in STATES and city and city != '—':
            by_city_n[(b['state'], city_slug(city))].append(b)
    by_city = {}
    for (st, _), lst in by_city_n.items():
        disp = collections.Counter(x['city'].strip() for x in lst).most_common(1)[0][0]
        by_city[(st, disp)] = lst
    city_files, city_links_by_state, city_page_of = [], collections.defaultdict(list), {}
    state_fname_of = {st: f'business-brokers-in-{state_slug(STATES[st])}.html' for st in by_state}
    for (st, city), lst in sorted(by_city.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if len(lst) < CITY_PAGE_MIN: continue
        fname, page = gen_city_page(st, city, lst, state_fname_of[st])
        open(os.path.join(OUT, fname), 'w').write(page)
        city_files.append(fname)
        city_page_of[(st, city_slug(city))] = fname
        city_links_by_state[st].append((city, len(lst), fname))

    state_files = {}
    for st, lst in sorted(by_state.items()):
        links = sorted(city_links_by_state.get(st, []), key=lambda x: -x[1])
        fname, page = gen_state_page(st, lst, links)
        open(os.path.join(OUT, fname), 'w').write(page)
        state_files[st] = fname
    fname, page = gen_state_index(by_state, state_files)
    open(os.path.join(OUT, fname), 'w').write(page)

    # firm pages: national brands roll up across offices; local brokerages grouped by normalized name
    groups = collections.defaultdict(list)
    for b in brokers:
        k = firm_key(b['firm'])
        if k: groups[k].append(b)
    firm_files, firm_rows = [], []
    taken = {f for f in os.listdir(OUT) if f.endswith('.html')}
    for k, lst in sorted(groups.items()):
        if len(lst) < FIRM_PAGE_MIN: continue
        if k[0] == 'brand':
            slug, name = next((s_, n_) for s_, n_, _ in FIRM_BRANDS if s_ == k[1]); national = True
        else:
            name = collections.Counter(firm_display(b['firm']) for b in lst).most_common(1)[0][0]
            slug = city_slug(name); national = False
        fname = f'{slug}-reviews.html'
        if fname in taken and fname not in firm_files and not open(os.path.join(OUT, fname)).read().count('Independent client reviews of'):
            continue   # never overwrite an article or other hand-made page
        FIRM_PAGE[k] = (fname, name)
        fname, page = gen_firm_page(slug, name, lst, national)
        open(os.path.join(OUT, fname), 'w').write(page)
        firm_files.append(fname)
        firm_rows.append((name, fname, lst, national))
    # firms.json: firm slug → name, page and listed broker slugs. _app.js uses it to group
    # brokers into firms (brand roll-up) and the review form uses it to pick a brokerage.
    firms_json = [{'slug': f[:-len('-reviews.html')], 'name': n, 'file': f, 'national': nat,
                   'brokers': sorted(b['slug'] for b in lst)} for n, f, lst, nat in firm_rows]
    open(os.path.join(OUT, 'firms.json'), 'w').write(json.dumps(firms_json, ensure_ascii=False, separators=(',', ':')))
    fname, page = gen_firm_index(firm_rows)
    open(os.path.join(OUT, fname), 'w').write(page)
    firm_files.append(fname)

    by_firm = collections.defaultdict(list)
    for b in brokers:
        if b['firm']: by_firm[b['firm'].strip().lower()].append(b)
    broker_files = []
    for b in brokers:
        n_state = len(by_state.get(b['state'], []))
        cname = b['city'].strip()
        ckey = (b['state'], city_slug(cname)) if cname and cname != '—' else None
        firm_ok = b['firm'] and b['firm'] not in ('Independent', '—')
        br = brand_of(b['firm'])
        ctx = {
            'firm_peers': sorted([p for p in by_firm.get(b['firm'].strip().lower(), []) if p['slug'] != b['slug']],
                                 key=lambda p: (p['state'] != b['state'], p['city'] != b['city'], p['name'].lower())) if firm_ok else [],
            'city_peers': sorted([p for p in by_city_n.get(ckey, []) if p['slug'] != b['slug']], key=lambda p: p['name'].lower()) if ckey else [],
            'city_page': city_page_of.get(ckey),
            'state_page': state_files.get(b['state']), 'state_name': STATES.get(b['state'], ''),
            'brand_page': (FIRM_PAGE.get(firm_key(b['firm'])) or (None,))[0],
            'brand_name': (FIRM_PAGE.get(firm_key(b['firm'])) or (None, ''))[1],
        }
        open(os.path.join(OUT, broker_fname(b)), 'w').write(gen_broker_page(b, n_state, ctx))
        broker_files.append(broker_fname(b))
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write(gen_sitemap(broker_files, state_files, city_files, firm_files))
    print(f'generated: {len(broker_files)} broker pages, {len(state_files)} state pages + index, '
          f'{len(city_files)} city pages, {len(firm_files)} firm pages, sitemap '
          f'({len(broker_files)+len(state_files)+len(city_files)+len(firm_files)+2} files)')

if __name__ == '__main__':
    main()
