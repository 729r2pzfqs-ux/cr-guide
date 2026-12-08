#!/usr/bin/env python3
"""Complete the Open Graph and X (Twitter) card tags on indexable pages.

    python3 fix_social_tags.py            # rewrite
    python3 fix_social_tags.py --check    # report only

The Ahrefs audit of 1 Dec 2026 flagged /charts/ for incomplete Open Graph
tags (no og:type or og:url) and 16 pages (the chart pages and the de/es
chemical indexes) for a missing X card. Material pages had the same gap.

For every indexable page that has og:title:
  * og:type (website) and og:url (the canonical URL) are added when missing;
  * twitter:card (summary_large_image) plus twitter:title, twitter:description
    and twitter:image, copied from the og tags, are added when the page has
    no twitter:card.

Pages with noindex are left alone. Run after the generators and before
build_sitemap.py. Idempotent.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {'.git', '.venv', '__pycache__', 'node_modules', 'data', 'worker'}


def og(head, prop):
    m = re.search(r'<meta property="og:%s" content="([^"]*)"' % prop, head)
    return m.group(1) if m else None


def fix(page):
    end = page.find('</head>')
    if end < 0:
        return page
    head = page[:end]
    if re.search(r'<meta[^>]+name="(?:robots|googlebot)"[^>]+noindex', head) or og(head, 'title') is None:
        return page
    add = []
    if og(head, 'type') is None:
        add.append('<meta property="og:type" content="website">')
    if og(head, 'url') is None:
        m = re.search(r'<link rel="canonical" href="([^"]+)"', head)
        if m:
            add.append('<meta property="og:url" content="%s">' % m.group(1))
    if 'name="twitter:card"' not in head:
        add.append('<meta name="twitter:card" content="summary_large_image">')
        for prop in ('title', 'description', 'image'):
            value = og(head, prop)
            if value is not None and 'name="twitter:%s"' % prop not in head:
                add.append('<meta name="twitter:%s" content="%s">' % (prop, value))
    if not add:
        return page
    # insert after the last og: tag, keeping its indentation
    last = list(re.finditer(r'\n([ \t]*)<meta property="og:[^>]*>', head))[-1]
    indent = last.group(1)
    text = ''.join('\n' + indent + tag for tag in add)
    return page[:last.end()] + text + page[last.end():]


def main():
    check = '--check' in sys.argv
    changed = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if not name.endswith('.html'):
                continue
            path = os.path.join(base, name)
            with open(path, encoding='utf-8') as f:
                page = f.read()
            new = fix(page)
            if new != page:
                changed.append(os.path.relpath(path, ROOT))
                if not check:
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(new)
    print('%s %d pages' % ('would change' if check else 'changed', len(changed)))


if __name__ == '__main__':
    main()
