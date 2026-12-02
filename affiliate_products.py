"""Amazon affiliate block: "Recommended Safety Equipment".

Used by build_chemical_pages.py on the English chemical pages and pair
pages. English only: the tag is an amazon.com (US) Associates tag, and the
de/es/fr/pt/zh pages would need their own store and tag.

Products are listed once in PRODUCTS. To swap a product that has gone out of
stock, change its ASIN here and rebuild; never edit the published HTML.
ASINs were taken from amazon.com listing URLs on 2026-12-02. Amazon blocks
automated checks, so open the links by hand now and then.

The block makes no claim that a product suits a given chemical. The one
data-driven line is the storage container, which is shown only when the
Bürkle data rates HDPE A at 20 °C for the page's primary concentration.
"""

import html

TAG = 'coldcaseindex-20'

DISCLOSURE = ('As an Amazon Associate, ChemicalResistance.org earns from qualifying purchases. '
              'Product picks are general-purpose; they are not a resistance rating.')

GLOVE_NOTE = ('Glove resistance is not the same as the immersion ratings on this site. '
              "Check the glove maker's permeation and breakthrough data for your chemical "
              'and concentration before use.')

# id: (category, product name, one-line note, ASIN)
PRODUCTS = {
    'nitrile': ('Gloves', 'Ansell AlphaTec Solvex 37-175 nitrile gloves',
                'Flock-lined nitrile, 13 in. Common pick for oils, fuels and many solvents.',
                'B09XZ45PTC'),
    'butyl': ('Gloves', 'Honeywell North B174 butyl gloves',
              'Unsupported butyl, 17 mil, 14 in. Typically chosen for ketones and esters.',
              'B004D22AUO'),
    'neoprene': ('Gloves', 'Ansell Scorpio neoprene gloves',
                 'Neoprene-coated, 14 in. General acids, caustics and oils.',
                 'B000LDEWIM'),
    'goggles': ('Eye protection', 'Uvex Futura S345C splash goggles',
                'Indirect vent, anti-fog. ANSI Z87 chemical splash rated.',
                'B077GLT4HZ'),
    'faceshield': ('Face protection', 'Uvex Bionic S8500 face shield',
                   'Polycarbonate visor with chin guard; wear over goggles when pouring.',
                   'B001VXXUWK'),
    'spillkit': ('Spill response', 'Aldon Innovating Science universal mini spill kit',
                 'Lab-size kit for small spills. Not for hydrofluoric acid.',
                 'B01N5KS5RM'),
    'carboy': ('Storage', 'Foxx Life Sciences EZgrip 5 L HDPE carboy with spigot',
               'Leakproof HDPE carboy for decanting and dispensing.',
               'B00BUQ84ME'),
}

CSS = '''.cr-aff ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.75rem}
.cr-aff li{border:1px solid #e5e7eb;border-radius:.75rem;padding:.75rem .9rem;background:#f8fafc}
.cr-aff .k{display:block;font-size:.72rem;text-transform:uppercase;letter-spacing:.04em;color:#065f46;font-weight:600}
.cr-aff li a{display:block;color:#047857;font-weight:600;text-decoration:underline;margin:.15rem 0 .25rem}
.cr-aff li span.n{display:block;font-size:.82rem;color:#4b5563;line-height:1.45}
.cr-aff .cr-sub{margin-top:.75rem}'''


def url(asin):
    return 'https://www.amazon.com/dp/%s?tag=%s' % (asin, TAG)


def _item(pid, note=None):
    cat, name, default_note, asin = PRODUCTS[pid]
    return ('<li><span class="k">%s</span>'
            '<a href="%s" rel="sponsored nofollow noopener" target="_blank">%s</a>'
            '<span class="n">%s</span></li>') % (
        html.escape(cat), url(asin), html.escape(name), html.escape(note or default_note))


def section(chem_name, slug, hdpe_grade=None, compact=False):
    """The block for one page.

    chem_name   English chemical name, used in the storage line
    slug        chemical slug; drops the spill kit on hydrofluoric acid pages
    hdpe_grade  HDPE rating at 20 °C for the primary concentration, or None
    compact     pair pages get gloves, goggles and the spill kit only
    """
    ids = ['nitrile', 'butyl', 'neoprene', 'goggles']
    if not compact:
        ids.append('faceshield')
    if 'hydrofluoric' not in slug:
        ids.append('spillkit')
    items = [_item(i) for i in ids]
    if hdpe_grade == 'A':
        items.append(_item('carboy', 'HDPE is rated A for %s at 20 °C in the Bürkle data. '
                                     'Leakproof carboy for decanting and dispensing.' % chem_name))
    return ('<section class="cr-card cr-aff" aria-labelledby="cr-aff-h">'
            '<h2 id="cr-aff-h">Recommended Safety Equipment</h2>'
            '<p class="cr-sub">%s</p><ul>%s</ul><p class="cr-sub">%s</p></section>') % (
        html.escape(GLOVE_NOTE), ''.join(items), html.escape(DISCLOSURE))
