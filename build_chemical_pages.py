#!/usr/bin/env python3
"""Build the chemical pages and the chemical x material pair pages.

    python3 build_chemical_pages.py            # write pages
    python3 build_chemical_pages.py --check    # report what would change, write nothing

Input
    resistance_data.py          ratings, read from the Bürkle spreadsheet
    data/chemical_pages.json    which chemicals have pages, their names, redirects
    page_i18n.py                strings for en, de, es, fr, pt, zh
    analytics_head.py           the shared head block

Output, for every language
    chemicals/[<lang>/]<slug>/index.html              the chemical page (hub)
    chemicals/[<lang>/]<slug>/<material>/index.html   one page per material

The chemical page carries the whole data set for that chemical: every
concentration the source lists, all 24 materials, both temperatures. No pair
page is offered to Google (see HIDE_FROM_GOOGLE). Pair pages with substantial
content (multiple concentrations, full temperature data, or corrections) stay
in the sitemap for Bing.  Thin pair pages (single estimated rating,
no corrections) get a googlebot-only noindex so they stay visible to Bing,
DuckDuckGo and Yahoo while being excluded from Google's index.

This replaces generate_chemical_pages.py, generate_chemical_material_pages.py,
enrich_chemical_pages.py, the add_*.py scripts and the fix_ratings/fix_mappings
scripts, which patched published HTML in place and let pages drift away from
the data.
"""

import html
import json
import os
import sys
from collections import OrderedDict

import affiliate_products
import analytics_head
import diagrams
import editorial_content
import resistance_data as rd
from meta_text import MAX_LEN, fit
from page_i18n import (INDEXED_LANGS, LANGS, ahrefs_title, conc_label, hazard_text,
                       material_full, material_name, material_note, t)

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = 'https://chemicalresistance.org'
CONTENT_UPDATED = '2026-10-08'

# Googlebot-only noindex: tells Google not to index a page while keeping
# it visible to Bing, DuckDuckGo, Yahoo and other engines (which deliver
# most of this site's search traffic).
NOINDEX_GOOGLEBOT = '<meta name="googlebot" content="noindex">'

# The same block for pages that are good enough to list, but that Google is not
# offered (every pair and comparison page, since 29 December 2026). The marker
# tells build_sitemap.py to keep them in sitemap.xml, which Bing and IndexNow
# read. Set HIDE_FROM_GOOGLE to False and rebuild to offer them to Google again.
HIDE_FROM_GOOGLE = True
HIDDEN_LISTED = '<meta name="googlebot" content="noindex" data-sitemap="keep">'

# Full noindex for ALL engines (redirect stubs, truly empty pages).
NOINDEX = '<meta name="robots" content="noindex,follow">'

# Order in which materials are named in summaries: the ones people look for first.
PRIORITY = ['PTFE', 'HDPE', 'PP', 'PVDF', 'PVC_HART', 'EPDM', 'FPM', 'NBR', 'V4A', 'V2A', 'AL',
            'LDPE', 'FEP', 'ECTFE_ETFE', 'PA', 'POM', 'PC', 'SI', 'PVC_WEICH', 'PS', 'PSU',
            'PETG', 'PMP', 'SAN']

DATASET_DESC = {
    'en': 'Chemical resistance ratings of {n} plastics, elastomers and metals against {chem} at 20 °C and 50 °C, for {k} concentration(s). Ratings A to D, from the chemical resistance list of Bürkle GmbH.',
    'de': 'Beständigkeitsbewertungen von {n} Kunststoffen, Elastomeren und Metallen gegenüber {chem} bei 20 °C und 50 °C, für {k} Konzentration(en). Bewertungen A bis D aus der Beständigkeitsliste der Bürkle GmbH.',
    'es': 'Clasificaciones de resistencia química de {n} plásticos, elastómeros y metales frente a {chem} a 20 °C y 50 °C, para {k} concentración(es). Clasificaciones de A a D, de la lista de resistencia química de Bürkle GmbH.',
}

# Google requires Dataset descriptions of 50-5000 characters; the meta
# description of a pair page is often shorter, so the Dataset block gets
# its own text in every indexed language.
DATASET_PAIR_DESC = {
    'en': 'Chemical resistance rating of {mat} against {chem} at 20 °C and 50 °C, for {k} concentration(s). Ratings A to D, from the chemical resistance list of Bürkle GmbH.',
    'de': 'Beständigkeitsbewertung von {mat} gegenüber {chem} bei 20 °C und 50 °C, für {k} Konzentration(en). Bewertungen A bis D aus der Beständigkeitsliste der Bürkle GmbH.',
    'es': 'Clasificación de resistencia química de {mat} frente a {chem} a 20 °C y 50 °C, para {k} concentración(es). Clasificaciones de A a D, de la lista de resistencia química de Bürkle GmbH.',
}

STYLE = '''<style>
*{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}body{background:#f8fafc}
.cr-card{background:#fff;border:1px solid #e5e7eb;border-radius:1rem;padding:1.25rem;margin-bottom:1.5rem}
.cr-card h2{font-size:1.25rem;font-weight:700;color:#111827;margin:0 0 .75rem}
.cr-card p{color:#4b5563;font-size:.95rem;line-height:1.6;margin:0 0 .75rem}
.cr-card p:last-child{margin-bottom:0}
.cr-sub{color:#6b7280;font-size:.85rem}
.cr-scroll{overflow-x:auto}
.cr-tbl{width:100%;border-collapse:collapse;font-size:.9rem}
.cr-tbl th,.cr-tbl td{padding:.45rem .6rem;border-bottom:1px solid #f1f5f9;text-align:left;vertical-align:middle}
.cr-tbl .c{text-align:center;white-space:nowrap;width:5.5rem}
.cr-tbl .nd{color:#9ca3af}
.cr-tbl .fl{min-width:6rem}
.cr-sub a{color:#047857;text-decoration:underline}
.cr-tbl thead th{background:#f8fafc;font-weight:600;color:#111827;border-bottom:1px solid #e5e7eb}
.cr-tbl tr.fam th{background:#ecfdf5;color:#065f46;font-size:.78rem;text-transform:uppercase;letter-spacing:.04em}
.cr-tbl td a,.cr-tbl th a{color:#047857;text-decoration:underline}
.cr-tbl tbody th{font-weight:500;color:#111827}
.cr-tbl tr.me th,.cr-tbl tr.me td{background:#f0fdf4}
.g{display:inline-block;min-width:2rem;padding:.15rem .45rem;border-radius:.375rem;font-weight:700;text-align:center;color:#fff}
.gA{background:#15803d}.gB{background:#1d4ed8}.gC{background:#d97706;color:#111827}.gD{background:#b91c1c}
.gN{background:#e5e7eb;color:#4b5563;font-weight:500}
.fl{font-size:.75rem;color:#4b5563}
.cr-facts{display:grid;grid-template-columns:minmax(8rem,max-content) 1fr;gap:.4rem 1rem;font-size:.9rem;margin:0}
.cr-facts dt{color:#6b7280}.cr-facts dd{color:#111827;margin:0}
.cr-list{margin:0;font-size:.93rem}
.cr-list dt{font-weight:600;color:#111827;margin-top:.7rem}
.cr-list dt:first-child{margin-top:0}
.cr-list dd{color:#374151;margin:.1rem 0 0}
.cr-list a,.cr-links a,.cr-card p a{color:#047857;text-decoration:underline}
.cr-legend{display:flex;flex-wrap:wrap;gap:.5rem 1.25rem;font-size:.85rem;color:#374151;margin:0 0 .75rem;padding:0;list-style:none}
.cr-links{display:flex;flex-wrap:wrap;gap:.5rem 1.5rem;font-size:.95rem}
.cr-crumb a{text-decoration:underline}
.cr-figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1.5rem 2rem;align-items:start}
.cr-fig{margin:0}
.cr-fig h3{font-size:1rem;font-weight:600;color:#111827;margin:0 0 .6rem}
.cr-fig figcaption{font-size:.8rem;color:#4b5563;line-height:1.5;margin-top:.5rem;max-width:520px}
.cr-key{display:flex;flex-wrap:wrap;gap:.25rem .9rem;font-size:.78rem;color:#374151;margin-top:.5rem}
.cr-key i{display:inline-block;width:.7rem;height:.7rem;border-radius:2px;margin-right:.3rem;vertical-align:-1px;box-sizing:border-box}
.cr-tbl td.d{white-space:nowrap}
.cr-details{margin-top:1rem}
.cr-details summary{cursor:pointer;color:#047857;font-size:.9rem;font-weight:600;margin-bottom:.5rem}
.cr-noads .google-auto-placed,.cr-noads ins.adsbygoogle,#compat-table-zone .google-auto-placed,#compat-table-zone ins.adsbygoogle{display:none!important}
</style>'''


def esc(s):
    return html.escape(str(s), quote=True)


def write(path, text, changed, check):
    full = os.path.join(ROOT, path)
    old = None
    if os.path.exists(full):
        with open(full, encoding='utf-8', errors='replace') as f:
            old = f.read()
    if old == text:
        return
    changed.append(path)
    if check:
        return
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, 'w', encoding='utf-8') as f:
        f.write(text)


# --- urls -------------------------------------------------------------------

def chem_base(lang):
    return '/chemicals/' if lang == 'en' else '/chemicals/%s/' % lang


def chem_url(lang, slug):
    return '%s%s/' % (chem_base(lang), slug)


def pair_url(lang, slug, mat):
    return '%s%s/%s/' % (chem_base(lang), slug, rd.MATERIALS[mat][0])


def material_url(lang, mat):
    slug = rd.MATERIALS[mat][0]
    return '/materials/%s/' % slug if lang == 'en' else '/materials/%s/%s/' % (lang, slug)


def home_url(lang):
    return '/' if lang == 'en' else '/%s/' % lang


# --- chrome harvested from the existing site, so the pages match the rest ----

def load_chrome():
    """Header and footer per language, taken from a page the generator does not
    own, with the two stale links in it repaired."""
    import re
    chrome = {}
    for lang in LANGS:
        src = os.path.join(ROOT, 'chemicals', 'index.html' if lang == 'en' else lang + '/index.html')
        with open(src, encoding='utf-8') as f:
            page = f.read()
        m = re.search(r'<header[\s\S]*?</header>\s*<script>[\s\S]*?</script>', page)
        header = m.group(0) if m else ''
        m = re.search(r'<footer[\s\S]*?</footer>', page)
        footer = m.group(0) if m else ''
        if lang != 'en':
            # /de/about/ is a redirect stub; the page lives at /de-about/
            header = header.replace('href="/%s/about/"' % lang, 'href="/%s-about/"' % lang)
            footer = footer.replace('href="/%s/about/"' % lang, 'href="/%s-about/"' % lang)
        chrome[lang] = (header, footer)
    return chrome


# --- data helpers -----------------------------------------------------------

def primary_variant(chem):
    """The row the summary is based on: the most concentrated row that still
    has near-complete data, so the summary errs on the cautious side."""
    import re
    variants = chem['variants']
    most = max(len(v['ratings']) for v in variants)
    good = [v for v in variants if len(v['ratings']) >= 0.8 * most]
    numeric = []
    for v in good:
        m = re.match(r'\s*(\d+(?:[.,]\d+)?)', v['conc'])
        if m and '%' in v['conc']:
            numeric.append((float(m.group(1).replace(',', '.')), v))
    if numeric:
        return max(numeric, key=lambda x: x[0])[1]
    return max(good, key=lambda v: len(v['ratings']))


def variant_label(v, lang):
    return conc_label(v['conc'], lang) or t('conc_unspecified', lang)


def by_priority(codes):
    return sorted(codes, key=PRIORITY.index)


def grade_span(g, worst, est=False):
    """A rating badge. An estimate carries an asterisk inside the badge, which
    the footnote under the table explains."""
    if g is None:
        return '<span class="nd">–</span>'
    return '<span class="g g%s">%s%s</span>' % (worst, esc(g), '*' if est else '')


def est_footnote(lang, ratings):
    if any(r and r.get('est') for r in ratings):
        return '<p class="cr-sub" style="margin-top:.6rem">* %s</p>' % esc(t('est_note', lang))
    return ''


def flags(r, lang, short=True):
    out = []
    if r.get('k'):
        out.append(t('k_value', lang))
    if r.get('single') and not r.get('est'):
        out.append(t('no_temp', lang))
    if r.get('pit20') or r.get('pit50'):
        out.append(t('pitting', lang))
    if r.get('corrected'):
        out.append(t('corrected', lang))
    if r.get('disputed'):
        out.append(t('disputed', lang))
    return out


def no_value(lang):
    """An empty cell: a quiet dash, not a badge, so that a table with gaps does
    not look like a table of grey ratings."""
    return '<span class="nd" title="%s" aria-label="%s">–</span>' % (
        esc(t('g_none', lang)), esc(t('g_none', lang)))


def rating_cells(r, lang, link=None):
    """The 20 °C and 50 °C cells of one rating, plus the remark cell.

    With `link`, the first badge links to the pair page.

    Every row has the same two rating cells, so badges line up in two columns
    whatever the row holds. A value the source gives without a temperature
    (an estimate) stands in the first column and leaves the second empty."""
    if r is None:
        return '<td class="c">%s</td><td class="c">%s</td><td></td>' % (no_value(lang), no_value(lang))
    remark = '<td class="fl">%s</td>' % esc('; '.join(flags(r, lang)))
    if r.get('k'):
        first = '<span class="g gN">K</span>'
        second = no_value(lang)
    else:
        first = grade_span(r['c20'], r['w20'], r.get('est')) if r['c20'] else no_value(lang)
        second = grade_span(r['c50'], r['w50'], r.get('est')) if r['c50'] else no_value(lang)
    if link:
        first = '<a href="%s">%s</a>' % (link, first)
    return '<td class="c">%s</td><td class="c">%s</td>%s' % (first, second, remark)


def legend(lang):
    items = ''.join('<li><span class="g g%s">%s</span> %s</li>' % (g, g, esc(t('g_' + g, lang)))
                    for g in 'ABCD')
    items += '<li><span class="nd" style="color:#9ca3af">–</span> %s</li>' % esc(t('g_none', lang))
    items += '<li><span class="g gN">K</span> %s</li>' % esc(t('k_value', lang))
    return '<ul class="cr-legend">%s</ul><p class="cr-sub">%s</p>' % (items, esc(t('legend_est', lang)))


def is_thin_pair(chem, mat):
    """True when a pair page carries minimal content: a single concentration
    variant whose rating is an estimate or a K (no general statement), and no
    corrections for this specific material.  These pages are essentially a
    single data point repeated from the chemical hub page."""
    rated = [v for v in chem['variants'] if mat in v['ratings']]
    if not rated:
        return True          # no data at all — already noindexed, but flag it
    if len(rated) > 1:
        return False          # multiple concentrations → substantial
    r = rated[0]['ratings'][mat]
    if not r.get('single') and not r.get('k'):
        return False          # has both 20 °C and 50 °C data → substantial
    # single estimated rating or K-only — check for corrections
    has_corrections = any(c['material'] == mat
                          for v in chem['variants'] for c in v['corrections'])
    return not has_corrections


def similar_chemicals(pages, chems):
    """For each live slug, the other live chemicals whose 20 °C ratings agree
    on the largest share of the materials both have data for."""
    vec = {}
    for slug, p in pages.items():
        v = primary_variant(chems[p['source']])
        vec[slug] = {m: r['w20'] for m, r in v['ratings'].items() if r.get('w20')}
    out = {}
    for a in vec:
        scored = []
        for b in vec:
            if a == b or pages[a]['source'] == pages[b]['source']:
                continue
            shared = [m for m in vec[a] if m in vec[b]]
            if len(shared) < 12:
                continue
            same = sum(1 for m in shared if vec[a][m] == vec[b][m])
            scored.append((same / len(shared), len(shared), b))
        scored.sort(key=lambda x: (-x[0], -x[1], x[2]))
        out[a] = [(b, share) for share, _, b in scored[:6]]
    return out


# --- page head --------------------------------------------------------------

def head(lang, title, desc, canonical, robots, alternates, jsonld):
    alt = ''
    for code, href in alternates:
        alt += '    <link rel="alternate" hreflang="%s" href="%s">\n' % (code, href)
    ld = ''.join('    <script type="application/ld+json">%s</script>\n'
                 % json.dumps(j, ensure_ascii=False, separators=(',', ':')) for j in jsonld)
    return '''<!DOCTYPE html>
<html lang="%(lang)s">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
%(analytics)s
    <title>%(title)s</title>
    <meta name="description" content="%(desc)s">
%(robots)s    <link rel="icon" href="/favicon.ico">
    <link rel="apple-touch-icon" href="/apple-touch-icon.png">
    <link rel="canonical" href="%(canonical)s">
%(alt)s    <link rel="stylesheet" href="/css/tailwind.min.css">
    %(style)s
%(ld)s    <meta property="og:title" content="%(title)s">
    <meta property="og:description" content="%(desc)s">
    <meta property="og:type" content="article">
    <meta property="og:url" content="%(canonical)s">
    <meta property="og:image" content="%(site)s/og-image.png">
    <meta property="og:site_name" content="ChemicalResistance.org">
    <meta name="twitter:card" content="summary">
</head>
<body class="text-gray-700 min-h-screen">
''' % {
        'lang': 'zh-Hans' if lang == 'zh' else lang, 'title': esc(title), 'desc': esc(desc),
        'analytics': analytics_head.block(indent='    '),
        'robots': ('    %s\n' % robots) if robots else '', 'canonical': canonical, 'alt': alt,
        'style': (STYLE.replace('</style>', affiliate_products.CSS + '\n</style>') if lang == 'en'
                  else STYLE).replace('\n', '\n    '), 'ld': ld, 'site': SITE,
    }


def breadcrumb_ld(items):
    return {
        '@context': 'https://schema.org', '@type': 'BreadcrumbList',
        'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u}
                            for i, (n, u) in enumerate(items)],
    }


def desc_punct(lang):
    """Colon, full stop and sentence separator of a meta description."""
    return ('：', '。', '') if lang == 'zh' else (': ', '.', ' ')


def rated_list(lang, label, codes, n):
    """'<label>: PTFE, HDPE +3.' with the first n of codes."""
    colon, stop, _ = desc_punct(lang)
    more = ' +%d' % (len(codes) - n) if len(codes) > n else ''
    names = t('list_sep', lang).join(material_name(m, lang) for m in codes[:n])
    return '%s%s%s%s%s' % (label, colon, names, more, stop)


def description(lang, name, variant, n_mats):
    """Answer first: which materials are rated A and which D."""
    ratings = variant['ratings']
    _, stop, sep = desc_punct(lang)
    a, b, d = (by_priority([m for m, r in ratings.items() if r.get('w20') == g]) for g in 'ABD')
    conc = conc_label(variant['conc'], lang)
    lead = ('%s%s%s' % (name, '，' if lang == 'zh' else ', ', conc) if conc else name).rstrip('.') + stop
    tail = '%d %s, 20 °C / 50 °C%s' % (n_mats, t('materials_word', lang), stop)

    def body(na, nd):
        parts = []
        if a:
            parts.append(rated_list(lang, t('rated', lang, g='A'), a, min(na, len(a))))
        if d:
            parts.append(rated_list(lang, t('rated', lang, g='D'), d, min(nd, len(d))))
        return sep.join(parts)

    middles = [body(na, nd) for na, nd in ((8, 6), (7, 6), (6, 5), (5, 4), (4, 4), (4, 3), (3, 3),
                                           (3, 2), (2, 2), (2, 1), (1, 1))]
    extras = [rated_list(lang, t('rated', lang, g='B'), b, min(4, len(b))) if b else '', tail,
              t('desc_hub_detail', lang), t('desc_source', lang), t('desc_source_short', lang)]
    return fit(lead, middles, extras, sep)


def pair_description(lang, name, mname, mat, rated, pv):
    """The rating of this pair first, then what a reader does next: the
    materials rated A instead, the ones to avoid, what the grades mean."""
    _, stop, sep = desc_punct(lang)
    n_other = len(rd.MATERIALS) - 1
    if rated:
        bits, grades = [], []
        for v in rated:
            r = v['ratings'][mat]
            if r.get('k'):
                val = 'K'
                grades.append('K')
            elif r.get('single'):
                val = '%s (%s)' % (r['c20'], t('est' if r.get('est') else 'no_temp', lang))
                grades.append(r['w20'])
            else:
                val = '%s %s, %s %s' % (r['c20'] or '–', t('at20', lang), r['c50'] or '–', t('at50', lang))
                grades += [r['w20'], r['w50']]
            c = conc_label(v['conc'], lang)
            bits.append('%s: %s' % (c, val) if c else val)
        lead = '%s + %s: %s%s' % (mname, name, '; '.join(bits), stop)
        # Leave room for the source note: es and pt can share every other word.
        room = MAX_LEN - 16
        if len(lead) > (room if lang == 'pt' else MAX_LEN):
            k = len(bits) - 1
            lead = '%s + %s: %s …' % (mname, name, '; '.join(bits[:k]))
            while k > 1 and len(lead) > room:
                k -= 1
                lead = '%s + %s: %s …' % (mname, name, '; '.join(bits[:k]))
        meanings = '; '.join('%s: %s' % (g, t('k_value' if g == 'K' else 'g_' + g, lang))
                             for g in sorted({g for g in grades if g}, key='ABCDK'.index))
        first_extra = meanings + stop
    else:
        lead = t('desc_pair_nodata', lang, mat=mname, chem=name)
        first_extra = t('desc_untested', lang)

    conc = conc_label(pv['conc'], lang)
    basis = ' (%s)' % conc if conc else ''

    def label(g):
        return '%s %s%s' % (t('rated', lang, g=g), t('at20', lang), basis)

    a = by_priority([m for m, r in pv['ratings'].items() if r.get('w20') == 'A' and m != mat])
    d = by_priority([m for m, r in pv['ratings'].items() if r.get('w20') == 'D' and m != mat])
    middles = [rated_list(lang, label('A'), a, n) for n in range(min(6, len(a)), 0, -1)] + ['']
    return fit(lead, middles, [first_extra, rated_list(lang, label('D'), d, min(3, len(d))) if d else '',
                               t('desc_source', lang), t('desc_pair_detail', lang, n=n_other),
                               t('desc_source_short', lang)], sep)


# --- chemical page ----------------------------------------------------------

def names_list(codes, lang, slug=None, link_lang=None):
    sep = t('list_sep', lang)
    if not codes:
        return esc(t('none', lang))
    if slug:
        return sep.join('<a href="%s">%s</a>' % (pair_url(link_lang, slug, m),
                                                  esc(material_name(m, lang))) for m in codes)
    return esc(sep.join(material_name(m, lang) for m in codes))


def glance(lang, slug, chem, pv):
    ratings = pv['ratings']
    rows = []
    for g in 'ABCD':
        codes = by_priority([m for m, r in ratings.items() if r.get('w20') == g])
        rows.append((t('rated_' + g, lang), '%s <span class="cr-sub">(%d)</span>'
                     % (names_list(codes, lang, slug, lang), len(codes))))
    missing = by_priority([m for m in rd.MATERIALS if m not in ratings or not ratings[m].get('w20')])
    if missing:
        rows.append((t('no_data_for', lang), names_list(missing, lang)))
    worse = by_priority([m for m, r in ratings.items() if r.get('w20') and r.get('w50')
                         and rd.GRADE_RANK[r['w50']] > rd.GRADE_RANK[r['w20']]])
    if worse:
        sep = t('list_sep', lang)
        rows.append((t('worse_at_50', lang), sep.join(
            '%s (%s → %s)' % (esc(material_name(m, lang)), ratings[m]['c20'], ratings[m]['c50'])
            for m in worse)))
    pit = by_priority([m for m, r in ratings.items() if r.get('pit20') or r.get('pit50')])
    if pit:
        rows.append((t('pitting_for', lang), names_list(pit, lang)))
    if len(chem['variants']) > 1:
        dep = []
        for m in PRIORITY:
            seen = [(v, v['ratings'][m]) for v in chem['variants']
                    if m in v['ratings'] and v['ratings'][m].get('w20')]
            if len({r['w20'] for _, r in seen}) < 2:
                continue
            best = min(seen, key=lambda x: rd.GRADE_RANK[x[1]['w20']])
            worst = max(seen, key=lambda x: rd.GRADE_RANK[x[1]['w20']])
            dep.append('%s: %s (%s), %s (%s)' % (
                esc(material_name(m, lang)), best[1]['w20'], esc(variant_label(best[0], lang)),
                worst[1]['w20'], esc(variant_label(worst[0], lang))))
        if dep:
            rows.append((t('conc_dependent', lang), '; '.join(dep)))
    basis = (t('glance_basis', lang, conc=variant_label(pv, lang))
             if len(chem['variants']) > 1 or pv['conc'] else t('glance_basis_plain', lang))
    body = ''.join('<dt>%s</dt><dd>%s</dd>' % (esc(k), v) for k, v in rows)
    return '<section class="cr-card"><h2>%s</h2><p class="cr-sub">%s</p><dl class="cr-list">%s</dl></section>' % (
        esc(t('glance', lang)), esc(basis), body)


def figures(lang, name, chem, pv):
    """Rating profile and temperature shift for the row the summary is based on."""
    basis = ''
    if len(chem['variants']) > 1 or pv['conc']:
        basis = '<p class="cr-sub">%s</p>' % esc(t('glance_basis', lang, conc=variant_label(pv, lang)))
    profile = ('<div class="cr-fig"><h3>%s</h3>%s</div>' % (
        esc(t('fig_profile_h', lang)),
        diagrams.figure(diagrams.profile_bars(lang, name, pv), t('fig_profile_cap', lang),
                        diagrams.grade_key(lang))))
    shift = diagrams.temperature_shift(lang, name, pv)
    if shift:
        temp = diagrams.figure(shift, t('fig_temp_cap', lang), diagrams.temperature_key(lang))
    else:
        temp = '<p class="cr-sub">%s</p>' % esc(t('fig_temp_none', lang))
    temp = '<div class="cr-fig"><h3>%s</h3>%s</div>' % (esc(t('fig_temp_h', lang)), temp)
    return '<section class="cr-card">%s<div class="cr-figs">%s%s</div></section>' % (basis, profile, temp)


def facts(lang, chem, name):
    rows = []
    if chem['cas']:
        rows.append((t('cas', lang), esc(chem['cas'])))
    if chem['formula']:
        rows.append((t('formula', lang), esc(chem['formula'])))
    hz = hazard_text(chem['hazard'], lang) if chem['hazard'] else ''
    if hz:
        rows.append((t('hazard', lang), '%s <span class="cr-sub">(%s)</span>'
                     % (esc(hz), esc(t('hazard_note', lang)))))
    if chem['flammable']:
        rows.append((t('flammable', lang), esc(t('yes', lang))))
    concs = [variant_label(v, lang) for v in chem['variants']]
    if len(concs) > 1 or chem['variants'][0]['conc']:
        rows.append((t('concentrations', lang), esc('; '.join(concs))))
    aliases = chem['aliases_de'] if lang == 'de' else chem['aliases_en']
    aliases = [a for a in aliases if a.lower() != name.lower()]
    if aliases:
        rows.append((t('aliases', lang), esc('; '.join(aliases[:12]))))
    if lang != 'de':
        rows.append((t('source_name', lang), '<span lang="de">%s</span>' % esc(chem['name_de'])))
    if not rows:
        return ''
    body = ''.join('<dt>%s</dt><dd>%s</dd>' % (esc(k), v) for k, v in rows)
    return '<section class="cr-card"><h2>%s</h2><dl class="cr-facts">%s</dl></section>' % (
        esc(t('facts', lang)), body)


def matrix(lang, slug, name, chem):
    variants = chem['variants']
    head_cells = ''.join('<th class="c" scope="col">%s</th>' % esc(variant_label(v, lang))
                         for v in variants)
    body = ''
    for fam in rd.FAMILIES:
        body += '<tr class="fam"><th colspan="%d" scope="colgroup">%s</th></tr>' % (
            len(variants) + 1, esc(t('fam_' + fam, lang)))
        for m, (mslug, mfam) in rd.MATERIALS.items():
            if mfam != fam:
                continue
            cells = ''
            for v in variants:
                r = v['ratings'].get(m)
                if r is None:
                    cells += '<td class="c">%s</td>' % no_value(lang)
                elif r.get('k'):
                    cells += '<td class="c"><span class="g gN">K</span></td>'
                else:
                    cells += '<td class="c">%s</td>' % grade_span(r['c20'], r['w20'], r.get('est'))
            body += '<tr><th scope="row"><a href="%s">%s</a></th>%s</tr>' % (
                material_url(lang, m), esc(material_name(m, lang)), cells)
    ladder = diagrams.figure(
        diagrams.concentration_ladder(lang, name, chem, [variant_label(v, lang) for v in variants]),
        t('fig_ladder_cap', lang), diagrams.grade_key(lang))
    return ('<section class="cr-card cr-noads"><h2>%s</h2>%s'
            '<details class="cr-details"><summary>%s</summary><div class="cr-scroll"><table class="cr-tbl">'
            '<thead><tr><th scope="col">%s</th>%s</tr></thead><tbody>%s</tbody></table></div>'
            '%s</details></section>') % (
        esc(t('fig_ladder_h', lang)), ladder, esc(t('table_view', lang)),
        esc(t('material', lang)), head_cells, body, est_footnote(lang, [r for v in variants for r in v['ratings'].values()]))


def variant_table(lang, slug, name, chem, v, index, first, linked=None):
    body = ''
    missing = []
    for fam in rd.FAMILIES:
        rows = ''
        for m, (mslug, mfam) in rd.MATERIALS.items():
            if mfam != fam:
                continue
            if m not in v['ratings']:
                # a material the source does not rate is named under the table
                missing.append('<a href="%s">%s</a>' % (material_url(lang, m), esc(material_name(m, lang))))
                continue
            # The first table that rates a material links its badge to the
            # indexable pair page: pairs rated C or D appear in no "at a glance"
            # list, and without this link some had no internal link at all
            # (Ahrefs orphan pages).
            link = None
            if linked is not None and m not in linked and lang in INDEXED_LANGS \
                    and not is_thin_pair(chem, m):
                link = pair_url(lang, slug, m)
                linked.add(m)
            rows += '<tr><th scope="row"><a href="%s">%s</a></th>%s</tr>' % (
                material_url(lang, m), esc(material_name(m, lang)),
                rating_cells(v['ratings'].get(m), lang, link))
        if rows:
            body += '<tr class="fam"><th colspan="4" scope="colgroup">%s</th></tr>%s' % (
                esc(t('fam_' + fam, lang)), rows)
    title = t('table_h', lang)
    if len(chem['variants']) > 1 or v['conc']:
        title = '%s: %s, %s' % (title, name, variant_label(v, lang))
    note = ''
    if v['note']:
        note = '<p class="cr-sub">%s: <span lang="de">%s</span></p>' % (
            esc(t('remark', lang)), esc(v['note']))
    zone = ' id="compat-table-zone"' if first else ''
    return ('<section class="cr-card cr-noads" id="c%d"><h2>%s</h2>%s<div class="cr-scroll"%s>'
            '<table class="cr-tbl"><thead><tr><th scope="col">%s</th><th class="c" scope="col">20 °C</th>'
            '<th class="c" scope="col">50 °C</th><th scope="col">%s</th></tr></thead><tbody>%s</tbody>'
            '</table></div>%s%s</section>') % (
        index, esc(title), note, zone, esc(t('material', lang)), esc(t('remark', lang)), body,
        est_footnote(lang, v['ratings'].values()),
        ('<p class="cr-sub" style="margin-top:.6rem">%s: %s</p>' % (
            esc(t('not_listed', lang)), t('list_sep', lang).join(missing))) if missing else '')


def corrections(lang, chem, only=None):
    """Corrected and disputed values, with the reason (English) and references."""
    rows = []
    for v in chem['variants']:
        for c in v['corrections']:
            if only and c['material'] != only:
                continue
            key = 'disputed_row' if c['kind'] == 'disputed' else 'corrections_row'
            line = t(key, lang, mat=material_name(c['material'], lang),
                     conc=variant_label(v, lang), old=c['source_value'], new=c.get('value', ''))
            refs = ' '.join('<a href="%s" rel="nofollow noopener">[%d]</a>' % (esc(u), i + 1)
                            for i, u in enumerate(c.get('refs', [])))
            local = c.get('reasons', {}).get(lang)
            if local or lang == 'en':
                reason = esc(local or c['reason'])
            else:
                reason = '<span lang="en">%s</span>' % esc(c['reason'])
            rows.append('<li>%s %s %s</li>' % (esc(line), reason, refs))
    if not rows:
        return ''
    return ('<section class="cr-card"><h2>%s</h2><ul class="cr-list" style="padding-left:1.1rem;list-style:disc">%s</ul>'
            '<p class="cr-sub">%s</p></section>') % (
        esc(t('corrections_h', lang)), ''.join(rows), esc(t('source_scale', lang)))


FAQ_STRINGS = {
    'q_best_materials': {
        'en': 'Which materials resist {chem} at high concentrations?',
        'de': 'Welche Werkstoffe sind gegen {chem} bei hohen Konzentrationen beständig?',
        'es': '¿Qué materiales resisten {chem} a altas concentraciones?',
    },
    'a_best_materials': {
        'en': 'The materials with an A rating (resistant) for {chem} at 20 °C are: {mats}. These can generally be used in direct contact.',
        'de': 'Die Werkstoffe mit einer Bewertung A (beständig) für {chem} bei 20 °C sind: {mats}. Diese können in der Regel im direkten Kontakt verwendet werden.',
        'es': 'Los materiales con clasificación A (resistente) para {chem} a 20 °C son: {mats}. Estos pueden usarse en contacto directo.',
    },
    'q_avoid': {
        'en': 'Which materials should be avoided with {chem}?',
        'de': 'Welche Werkstoffe sollten bei {chem} vermieden werden?',
        'es': '¿Qué materiales deben evitarse con {chem}?',
    },
    'a_avoid': {
        'en': 'Materials rated D (not resistant) for {chem} are: {mats}. These should not be used in contact with {chem}.',
        'de': 'Werkstoffe mit der Bewertung D (nicht beständig) für {chem} sind: {mats}. Diese sollten nicht in Kontakt mit {chem} verwendet werden.',
        'es': 'Los materiales con clasificación D (no resistente) para {chem} son: {mats}. Estos no deben usarse en contacto con {chem}.',
    },
    'q_temp': {
        'en': 'Does temperature affect chemical resistance to {chem}?',
        'de': 'Beeinflusst die Temperatur die Beständigkeit gegenüber {chem}?',
        'es': '¿Afecta la temperatura la resistencia química a {chem}?',
    },
    'a_temp_yes': {
        'en': 'Yes. {n} of {total} tested materials show a worse rating at 50 °C than at 20 °C for {chem}. Materials affected include: {mats}.',
        'de': 'Ja. {n} von {total} getesteten Werkstoffen zeigen bei 50 °C eine schlechtere Bewertung als bei 20 °C für {chem}. Betroffene Werkstoffe: {mats}.',
        'es': 'Sí. {n} de {total} materiales ensayados muestran peor clasificación a 50 °C que a 20 °C para {chem}. Materiales afectados: {mats}.',
    },
    'a_temp_no': {
        'en': 'For {chem}, all tested materials maintain the same rating at both 20 °C and 50 °C.',
        'de': 'Für {chem} behalten alle getesteten Werkstoffe bei 20 °C und 50 °C die gleiche Bewertung.',
        'es': 'Para {chem}, todos los materiales ensayados mantienen la misma clasificación a 20 °C y 50 °C.',
    },
    'q_best_mat': {
        'en': 'Is {mat} safe for {chem}?',
        'de': 'Ist {mat} sicher für {chem}?',
        'es': '¿Es {mat} seguro para {chem}?',
    },
    'a_best_mat': {
        'en': '{mat} is rated {grade} for {chem} at 20 °C{extra}. A means very good resistance, B good resistance, C limited resistance and D not resistant.',
        'de': '{mat} wird für {chem} bei 20 °C mit {grade} bewertet{extra}. A bedeutet sehr gut beständig, B gut beständig, C eingeschränkt beständig und D nicht beständig.',
        'es': '{mat} tiene clasificación {grade} para {chem} a 20 °C{extra}. A significa resistencia muy buena, B buena resistencia, C resistencia limitada y D no resistente.',
    },
    'q_conc': {
        'en': 'Does concentration affect chemical resistance to {chem}?',
        'de': 'Beeinflusst die Konzentration die Beständigkeit gegenüber {chem}?',
        'es': '¿Afecta la concentración la resistencia química a {chem}?',
    },
    'a_conc': {
        'en': 'Yes. {chem} is tested at {k} concentrations ({concs}). Some materials change their rating depending on the concentration.',
        'de': 'Ja. {chem} wird bei {k} Konzentrationen getestet ({concs}). Einige Werkstoffe ändern ihre Bewertung je nach Konzentration.',
        'es': 'Sí. {chem} se ensaya a {k} concentraciones ({concs}). Algunos materiales cambian su clasificación según la concentración.',
    },
    'faq_h': {
        'en': 'Frequently Asked Questions',
        'de': 'Häufig gestellte Fragen',
        'es': 'Preguntas frecuentes',
    },
}


def chemical_faq(lang, name, chem, pv):
    """Generate FAQ items from the ratings data. Returns (faq_items, faq_html).
    faq_items is a list of (question, answer) for JSON-LD.
    faq_html is the visible FAQ section."""
    if lang not in ('en', 'de', 'es'):
        return [], ''
    ratings = pv['ratings']
    sep = t('list_sep', lang)
    faqs = []

    # Q1: best materials (A-rated)
    a_mats = by_priority([m for m, r in ratings.items() if r.get('w20') == 'A'])
    if a_mats:
        q = FAQ_STRINGS['q_best_materials'][lang].format(chem=name)
        a = FAQ_STRINGS['a_best_materials'][lang].format(
            chem=name, mats=sep.join(material_name(m, lang) for m in a_mats[:8]))
        faqs.append((q, a))

    # Q2: materials to avoid (D-rated)
    d_mats = by_priority([m for m, r in ratings.items() if r.get('w20') == 'D'])
    if d_mats:
        q = FAQ_STRINGS['q_avoid'][lang].format(chem=name)
        a = FAQ_STRINGS['a_avoid'][lang].format(
            chem=name, mats=sep.join(material_name(m, lang) for m in d_mats[:8]))
        faqs.append((q, a))

    # Q3: temperature effect
    worse = by_priority([m for m, r in ratings.items() if r.get('w20') and r.get('w50')
                         and rd.GRADE_RANK[r['w50']] > rd.GRADE_RANK[r['w20']]])
    total_both = sum(1 for r in ratings.values() if r.get('w20') and r.get('w50'))
    if total_both:
        q = FAQ_STRINGS['q_temp'][lang].format(chem=name)
        if worse:
            a = FAQ_STRINGS['a_temp_yes'][lang].format(
                chem=name, n=len(worse), total=total_both,
                mats=sep.join(material_name(m, lang) for m in worse[:6]))
        else:
            a = FAQ_STRINGS['a_temp_no'][lang].format(chem=name)
        faqs.append((q, a))

    # Q4: best-rated common material
    for m in ['PTFE', 'HDPE', 'PP', 'PVDF', 'EPDM', 'V4A']:
        r = ratings.get(m)
        if r and r.get('w20'):
            q = FAQ_STRINGS['q_best_mat'][lang].format(mat=material_name(m, lang), chem=name)
            extra = ''
            if r.get('w50') and r['w50'] != r['w20']:
                extra = ' (%s %s)' % (r['w50'], t('at50', lang))
            a = FAQ_STRINGS['a_best_mat'][lang].format(
                mat=material_name(m, lang), chem=name, grade=r['w20'], extra=extra)
            faqs.append((q, a))
            break

    # Q5: concentration effect (only if multiple variants)
    if len(chem['variants']) > 1:
        concs = sep.join(variant_label(v, lang) for v in chem['variants'])
        q = FAQ_STRINGS['q_conc'][lang].format(chem=name)
        a = FAQ_STRINGS['a_conc'][lang].format(chem=name, k=len(chem['variants']), concs=concs)
        faqs.append((q, a))

    if not faqs:
        return [], ''

    # Build visible HTML
    html_items = []
    for q, a in faqs:
        html_items.append(
            '<details><summary style="cursor:pointer;font-weight:600;color:#111827;padding:.5rem 0">'
            '%s</summary><p style="color:#374151;padding:0 0 .75rem;margin:0">%s</p></details>'
            % (esc(q), esc(a)))
    faq_html = ('<section class="cr-card"><h2>%s</h2>%s</section>'
                % (esc(FAQ_STRINGS['faq_h'][lang]), '\n'.join(html_items)))
    return faqs, faq_html


def chemical_page(lang, slug, page, chem, chrome, similar, pages):
    name = page['names'][lang]
    pv = primary_variant(chem)
    n_mats = len(rd.MATERIALS)
    title = t('title_chem', lang, chem=name, n=n_mats)
    if len(title) > 62:
        title = t('title_chem_short', lang, chem=name)
    title = ahrefs_title(title)
    desc = description(lang, name, pv, n_mats)
    url = SITE + chem_url(lang, slug)
    indexed = lang in INDEXED_LANGS
    alternates = []
    if indexed:
        alternates = [('x-default', SITE + chem_url('en', slug))]
        alternates += [(l, SITE + chem_url(l, slug)) for l in INDEXED_LANGS]
    crumbs = [(t('home', lang), home_url(lang)), (t('chemicals', lang), chem_base(lang)),
              (name, chem_url(lang, slug))]
    ld = [breadcrumb_ld(crumbs), {
        '@context': 'https://schema.org', '@type': 'WebPage', 'name': t('h1_chem', lang, chem=name),
        'description': desc, 'url': url, 'inLanguage': 'zh-Hans' if lang == 'zh' else lang,
        'dateModified': CONTENT_UPDATED,
        'isPartOf': {'@type': 'WebSite', 'name': 'ChemicalResistance.org', 'url': SITE + '/'},
        'about': {'@type': 'ChemicalSubstance', 'name': name,
                  **({'identifier': chem['cas']} if chem['cas'] else {})},
    }]
    if indexed:
        ld.append({
            '@context': 'https://schema.org', '@type': 'Dataset',
            'name': t('h1_chem', lang, chem=name), 'url': url, 'inLanguage': lang,
            'description': DATASET_DESC[lang].format(chem=name, n=n_mats, k=len(chem['variants'])),
            'dateModified': CONTENT_UPDATED,
            'variableMeasured': ['Resistance rating at 20 °C', 'Resistance rating at 50 °C'],
            'creator': {'@type': 'Organization', 'name': 'ChemicalResistance.org', 'url': SITE + '/'},
            'license': 'https://creativecommons.org/licenses/by-nc/4.0/',
            'isBasedOn': {'@type': 'CreativeWork', 'name': 'Beständigkeitsliste (chemical resistance list)',
                          'publisher': {'@type': 'Organization', 'name': 'Bürkle GmbH',
                                        'url': 'https://www.buerkle.de'}},
        })
    faq_items, faq_html = chemical_faq(lang, name, chem, pv)
    if faq_items:
        ld.append({
            '@context': 'https://schema.org', '@type': 'FAQPage',
            'mainEntity': [{'@type': 'Question', 'name': q,
                            'acceptedAnswer': {'@type': 'Answer', 'text': a}}
                           for q, a in faq_items],
        })
    header, footer = chrome[lang]

    lead = t('lead_chem', lang, n=n_mats)
    if len(chem['variants']) > 1:
        lead += ' ' + t('lead_variants', lang, k=len(chem['variants']))

    out = [head(lang, title, desc, url, '' if indexed else NOINDEX_GOOGLEBOT, alternates, ld), header]
    out.append('''
    <section class="bg-gradient-to-b from-emerald-50 to-white px-4 py-8">
        <div class="max-w-4xl mx-auto">
            <nav class="text-sm text-emerald-600 mb-3 cr-crumb" aria-label="Breadcrumb">
                <a href="%s">%s</a> › <a href="%s">%s</a> › %s
            </nav>
            <h1 class="text-3xl font-bold text-gray-900 mb-2">%s</h1>
            <p class="text-gray-600">%s</p>
        </div>
    </section>
    <main class="max-w-4xl mx-auto px-4 py-8">
''' % (home_url(lang), esc(t('home', lang)), chem_base(lang), esc(t('chemicals', lang)), esc(name),
       esc(t('h1_chem', lang, chem=name)), esc(lead)))

    diagrams.reset_ids()
    out.append(glance(lang, slug, chem, pv))
    out.append(figures(lang, name, chem, pv))
    out.append(facts(lang, chem, name))
    if len(chem['variants']) > 1:
        out.append(matrix(lang, slug, name, chem))
    linked = set()
    for i, v in enumerate(chem['variants']):
        out.append(variant_table(lang, slug, name, chem, v, i + 1, i == 0, linked))
    out.append('<section class="cr-card"><h2>%s</h2>%s</section>' % (esc(t('legend_h', lang)), legend(lang)))
    out.append(corrections(lang, chem))
    if faq_html:
        out.append(faq_html)
    if lang == 'en':
        out.append(affiliate_products.section(
            name, slug, pv['ratings'].get('HDPE', {}).get('w20')))
    out.append('<section class="cr-card"><h2>%s</h2><p>%s</p><p>%s</p></section>' % (
        esc(t('about_h', lang)), esc(t('about_p1', lang)), esc(t('about_p2', lang))))
    sim = similar.get(slug, [])
    if sim:
        links = ''.join('<a href="%s">%s <span class="cr-sub">%d %%</span></a>' % (
            chem_url(lang, s), esc(pages[s]['names'][lang]), round(share * 100)) for s, share in sim)
        out.append('<section class="cr-card"><h2>%s</h2><p class="cr-sub">%s</p><div class="cr-links">%s</div></section>' % (
            esc(t('similar_h', lang)), esc(t('similar_p', lang)), links))
    out.append('\n    </main>\n    %s\n</body>\n</html>\n' % footer)
    return '\n'.join(x for x in out if x)


# --- pair page --------------------------------------------------------------

def pair_page(lang, slug, page, chem, mat, chrome):
    name = page['names'][lang]
    mname = material_name(mat, lang)
    rated = [v for v in chem['variants'] if mat in v['ratings']]
    pv = primary_variant(chem)
    url = SITE + pair_url(lang, slug, mat)
    title = t('title_pair', lang, mat=mname, chem=name)
    if len(title) > 62:
        title = t('h1_pair', lang, mat=mname, chem=name)
    title = ahrefs_title(title)

    desc = pair_description(lang, name, mname, mat, rated, pv)

    if not rated:
        robots = NOINDEX_GOOGLEBOT        # no data → noindex for Google
    elif lang not in INDEXED_LANGS:
        robots = NOINDEX_GOOGLEBOT        # non-indexed language → noindex for Google
    elif is_thin_pair(chem, mat):
        robots = NOINDEX_GOOGLEBOT        # thin content → noindex for Google
    else:
        robots = HIDDEN_LISTED if HIDE_FROM_GOOGLE else ''   # substantial content
    crumbs = [(t('home', lang), home_url(lang)), (t('chemicals', lang), chem_base(lang)),
              (name, chem_url(lang, slug)), (mname, pair_url(lang, slug, mat))]
    pair_ld = [breadcrumb_ld(crumbs), {
        '@context': 'https://schema.org', '@type': 'WebPage',
        'name': t('h1_pair', lang, mat=mname, chem=name),
        'description': desc, 'url': url,
        'inLanguage': 'zh-Hans' if lang == 'zh' else lang,
        'dateModified': CONTENT_UPDATED,
        'isPartOf': {'@type': 'WebSite', 'name': 'ChemicalResistance.org', 'url': SITE + '/'},
    }]
    if rated and lang in INDEXED_LANGS:
        n_concs = len(rated)
        pair_ld.append({
            '@context': 'https://schema.org', '@type': 'Dataset',
            'name': '%s resistance of %s' % (name, mname) if lang == 'en'
                    else t('h1_pair', lang, mat=mname, chem=name),
            'url': url, 'inLanguage': lang,
            'description': DATASET_PAIR_DESC[lang].format(mat=mname, chem=name, k=n_concs),
            'dateModified': CONTENT_UPDATED,
            'variableMeasured': ['Resistance rating at 20 °C', 'Resistance rating at 50 °C'],
            'creator': {'@type': 'Organization', 'name': 'ChemicalResistance.org', 'url': SITE + '/'},
            'license': 'https://creativecommons.org/licenses/by-nc/4.0/',
            'isBasedOn': {'@type': 'CreativeWork',
                          'name': 'Beständigkeitsliste (chemical resistance list)',
                          'publisher': {'@type': 'Organization', 'name': 'Bürkle GmbH',
                                        'url': 'https://www.buerkle.de'}},
        })
    header, footer = chrome[lang]
    out = [head(lang, title, desc, url, robots, [], pair_ld), header]
    out.append('''
    <section class="bg-gradient-to-b from-emerald-50 to-white px-4 py-8">
        <div class="max-w-4xl mx-auto">
            <nav class="text-sm text-emerald-600 mb-3 cr-crumb" aria-label="Breadcrumb">
                <a href="%s">%s</a> › <a href="%s">%s</a> › <a href="%s">%s</a> › %s
            </nav>
            <h1 class="text-3xl font-bold text-gray-900 mb-2">%s</h1>
            <p class="text-gray-600">%s</p>
        </div>
    </section>
    <main class="max-w-4xl mx-auto px-4 py-8">
''' % (home_url(lang), esc(t('home', lang)), chem_base(lang), esc(t('chemicals', lang)),
       chem_url(lang, slug), esc(name), esc(mname), esc(t('h1_pair', lang, mat=mname, chem=name)),
       esc(material_full(mat, lang)) if lang in ('en', 'de', 'es') else ''))

    if rated:
        body = ''
        for v in chem['variants']:
            body += '<tr><th scope="row">%s</th>%s</tr>' % (
                esc(variant_label(v, lang)), rating_cells(v['ratings'].get(mat), lang))
        out.append(('<section class="cr-card cr-noads"><h2>%s</h2><div class="cr-scroll" id="compat-table-zone">'
                    '<table class="cr-tbl"><thead><tr><th scope="col">%s</th><th class="c" scope="col">20 °C</th>'
                    '<th class="c" scope="col">50 °C</th><th scope="col">%s</th></tr></thead><tbody>%s</tbody>'
                    '</table></div>%s</section>') % (
            esc(t('pair_rating_h', lang)), esc(t('concentration', lang)), esc(t('remark', lang)), body,
            est_footnote(lang, [v['ratings'].get(mat) for v in chem['variants']])))
    else:
        out.append('<section class="cr-card"><h2>%s</h2><p>%s</p></section>' % (
            esc(t('pair_rating_h', lang)), esc(t('pair_nodata', lang))))

    out.append(corrections(lang, chem, only=mat))

    # Mini-chart: how this material ranks among all 24
    mini_svg = diagrams.pair_mini_chart(lang, name, chem, mat, pv)
    mini_cap = t('fig_pair_chart_cap', lang)
    out.append('<section class="cr-card"><h2>%s</h2>'
               '<figure class="cr-fig">%s%s<figcaption>%s</figcaption></figure></section>' % (
                   esc(t('fig_pair_chart', lang)), mini_svg, diagrams.grade_key(lang),
                   esc(mini_cap)))

    # Editorial content — unique, data-driven paragraphs for indexed languages
    ed = editorial_content.editorial_html(lang, slug, page, chem, mat)
    if ed:
        out.append(ed)

    good = by_priority([m for m, r in pv['ratings'].items() if r.get('w20') in ('A', 'B') and m != mat])
    if good:
        rows = ''
        for fam in rd.FAMILIES:
            fam_codes = [m for m in good if rd.MATERIALS[m][1] == fam]
            if not fam_codes:
                continue
            rows += '<dt>%s</dt><dd>%s</dd>' % (esc(t('fam_' + fam, lang)), t('list_sep', lang).join(
                '<a href="%s">%s</a> %s' % (pair_url(lang, slug, m), esc(material_name(m, lang)),
                                           pv['ratings'][m]['w20']) for m in fam_codes))
        basis = ''
        if len(chem['variants']) > 1 or pv['conc']:
            basis = '<p class="cr-sub">%s</p>' % esc(t('glance_basis', lang, conc=variant_label(pv, lang)))
        out.append('<section class="cr-card"><h2>%s</h2>%s<dl class="cr-list">%s</dl></section>' % (
            esc(t('alternatives_h', lang)), basis, rows))

    note = material_note(mat, lang)
    if note:
        out.append('<section class="cr-card"><h2>%s</h2><p>%s</p></section>' % (
            esc(t('material_note_h', lang, mat=mname)), esc(note)))
    if lang == 'en':
        out.append(affiliate_products.section(
            name, slug, pv['ratings'].get('HDPE', {}).get('w20') if mat == 'HDPE' else None,
            compact=True))
    out.append('<section class="cr-card"><h2>%s</h2>%s</section>' % (esc(t('legend_h', lang)), legend(lang)))
    out.append('<section class="cr-card"><div class="cr-links"><a href="%s">%s</a><a href="%s">%s</a></div></section>' % (
        chem_url(lang, slug), esc(t('see_chemical', lang, chem=name)),
        material_url(lang, mat), esc(t('see_material', lang, mat=mname))))
    out.append('<section class="cr-card"><h2>%s</h2><p>%s</p><p>%s</p></section>' % (
        esc(t('about_h', lang)), esc(t('about_p1', lang)), esc(t('about_p2', lang))))
    out.append('\n    </main>\n    %s\n</body>\n</html>\n' % footer)
    return '\n'.join(x for x in out if x)


# --- the chemicals index of each language ------------------------------------

def patch_index(lang, pages, chems, changed, check):
    """Rebuild the A-Z list inside chemicals/[<lang>/]index.html from the
    registry, and replace the "1,650+" claim with the number of pages listed."""
    import re
    import unicodedata
    rel = chem_base(lang).lstrip('/') + 'index.html'
    with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
        page = f.read()
    m = re.search(r'(<div[^>]*id="chemicalsList"[^>]*>)[\s\S]*?(</div>\s*</section>)', page)
    if not m:
        print('no list in', rel)
        return

    def key(name):
        flat = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()
        return flat.lstrip('0123456789-,. ') or name.lower()

    groups = OrderedDict()
    for slug, p in sorted(pages.items(), key=lambda x: key(x[1]['names'][lang])):
        name = p['names'][lang]
        letter = key(name)[:1].upper() if lang != 'zh' else '#'
        groups.setdefault(letter, []).append((slug, name, chems[p['source']]))
    out = []
    for letter, items in groups.items():
        links = []
        for slug, name, chem in items:
            pv = primary_variant(chem)
            n_a = sum(1 for r in pv['ratings'].values() if r.get('w20') == 'A')
            n_d = sum(1 for r in pv['ratings'].values() if r.get('w20') == 'D')
            links.append(
                '<a href="%s" class="chem-link bg-white px-4 py-3 rounded-lg border border-gray-200 '
                'hover:border-emerald-500 hover:shadow-md transition-all text-sm" data-name="%s">%s'
                '<span class="block text-xs text-gray-500">%s%d A · %d D</span></a>' % (
                    chem_url(lang, slug), esc(' '.join([name, chem['name_en'], chem['cas']]).lower()),
                    esc(name), esc(chem['cas'] + ' · ') if chem['cas'] else '', n_a, n_d))
        head_html = ('<h2 class="text-2xl font-bold text-emerald-600 mb-4 border-b pb-2">%s</h2>' % letter
                     if lang != 'zh' else '')
        out.append('<div class="mb-8 letter-section">%s<div class="grid grid-cols-2 md:grid-cols-3 '
                   'lg:grid-cols-4 gap-3">\n%s\n</div></div>' % (head_html, '\n'.join(links)))
    new = page[:m.start()] + m.group(1) + '\n' + '\n'.join(out) + '\n' + m.group(2) + page[m.end():]
    new = re.sub(r'1[,.\u00a0\u202f ]?65[01]\+', str(len(pages)), new)
    write(rel, new, changed, check)


def patch_about(pages, chems, changed, check):
    """List every corrected and disputed value on the About pages."""
    import re
    scale = {'en': 'Source values use the scale 1 (very good) to 4 (not resistant).',
             'de': t('source_scale', 'de'), 'es': t('source_scale', 'es')}
    by_source = {p['source']: s for s, p in pages.items()}
    for lang, rel in (('en', 'about/index.html'), ('de', 'de-about/index.html'), ('es', 'es-about/index.html')):
        with open(os.path.join(ROOT, rel), encoding='utf-8') as f:
            page = f.read()
        rows = []
        for chem in chems.values():
            for v in chem['variants']:
                for c in v['corrections']:
                    slug = by_source.get(chem['name_de'])
                    if slug:
                        name = '<a href="%s" class="text-emerald-600 underline">%s</a>' % (
                            chem_url(lang, slug), esc(pages[slug]['names'][lang]))
                    else:
                        name = esc(chem['name_de'] if lang == 'de' else chem['name_en'])
                    key = 'disputed_row' if c['kind'] == 'disputed' else 'corrections_row'
                    line = t(key, lang, mat=material_name(c['material'], lang), conc=variant_label(v, lang),
                             old=c['source_value'], new=c.get('value', ''))
                    refs = ' '.join('<a href="%s" rel="nofollow noopener" class="underline">[%d]</a>'
                                    % (esc(u), i + 1) for i, u in enumerate(c['refs']))
                    reason = c.get('reasons', {}).get(lang) or c['reason']
                    rows.append('<li>%s. %s %s %s</li>' % (name, esc(line), esc(reason), refs))
        block = ('<!-- corrections:start -->\n<ul class="text-sm text-gray-600 space-y-2 list-disc pl-5">\n%s\n</ul>\n'
                 '<p class="text-xs text-gray-500 mt-3">%s</p>\n'
                 '                <!-- corrections:end -->') % ('\n'.join(rows), esc(scale[lang]))
        new = re.sub(r'<!-- corrections:start -->[\s\S]*?<!-- corrections:end -->', lambda _: block, page)
        write(rel, new, changed, check)


def main():
    check = '--check' in sys.argv
    with open(os.path.join(ROOT, 'data', 'chemical_pages.json'), encoding='utf-8') as f:
        registry = json.load(f)['pages']
    chems, stats = rd.load()
    pages = OrderedDict((s, p) for s, p in registry.items() if 'redirect_to' not in p)
    for slug, p in pages.items():
        if p['source'] not in chems:
            sys.exit('data/chemical_pages.json: %s points at unknown source %r' % (slug, p['source']))
    chrome = load_chrome()
    similar = similar_chemicals(pages, chems)

    changed = []
    counts = {'hub': 0, 'pair': 0}
    patch_about(pages, chems, changed, check)
    for lang in LANGS:
        patch_index(lang, pages, chems, changed, check)
        for slug, page in pages.items():
            chem = chems[page['source']]
            write(chem_url(lang, slug).lstrip('/') + 'index.html',
                  chemical_page(lang, slug, page, chem, chrome, similar, pages), changed, check)
            counts['hub'] += 1
            for mat in rd.MATERIALS:
                write(pair_url(lang, slug, mat).lstrip('/') + 'index.html',
                      pair_page(lang, slug, page, chem, mat, chrome), changed, check)
                counts['pair'] += 1
    # The redirect slugs in chemical_pages.json are served as 301s by the
    # Cloudflare Worker; commit dfedd271e2 deleted their meta-refresh stub
    # files, so no stubs are written here any more.
    print('chemical pages %(hub)d, pair pages %(pair)d' % counts)
    print('%s %d files' % ('would change' if check else 'wrote', len(changed)))


if __name__ == '__main__':
    main()
