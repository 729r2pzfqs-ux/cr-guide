# Build pipeline

The published HTML is committed and served as is (GitHub Pages, `main`, root).
Since September 2026 everything that shows a rating is generated from one data
layer. Do not edit ratings, titles or descriptions in the HTML by hand.

## Data

| File | Role |
|---|---|
| `data/Beständigkeitsliste Bürkle.xlsx` | The source. Never edited. |
| `resistance_data.py` | Reads the spreadsheet: concentration, estimates `( )`, pitting `L`, `K`, synonym rows. |
| `diagrams.py` | Inline SVG diagrams. Rules are in its docstring: no script, hex colours, 320-wide viewBox, title and desc. |
| `data/chemical_names_en.json` | English name for each German source name. |
| `data/chemical_pages.json` | Which chemicals have a page, the source row group each page shows, names in six languages, redirects. |
| `data/chemical_classes.json` | Chemical class of each chemical, assigned by hand. Read through `class_stats.py`. |
| `data/rating_overrides.json` | Corrected and disputed values, each with a reason and references. |
| `data/meta_descriptions.json` | Descriptions of hand-maintained pages, 120-160 characters. Read by `apply_meta_descriptions.py`. |
| `affiliate_products.py` | Amazon "Recommended Safety Equipment" block on English chemical and pair pages: products, ASINs, tag, disclosure. Swap an ASIN here and rebuild. |
| `data/chemicals_burkle_full.json` | OUTPUT for the in-browser tools. Written by `export_frontend_data.py`. |

## Build, in this order

```bash
python3 resistance_data.py          # summary only, checks that overrides apply
python3 export_frontend_data.py     # data for homepage lookup, compare, charts
python3 build_chemical_pages.py     # chemical pages, pair pages, chemicals index, About corrections list
python3 build_material_tables.py    # tables inside the material pages
python3 build_polyurethane_pages.py # polyurethane pages (external data, not in Bürkle)
python3 build_industry_charts.py    # the 18 industry chart pages
python3 apply_meta_descriptions.py  # descriptions of pages no generator owns
python3 build_chart_tables.py       # static rows and group figures in chart pages
python3 build_compare_pages.py      # comparison pages (en, de, es) and the compare index
python3 build_tool_pages.py         # viscosity, storage, index pages, silicone notice
python3 fix_page_quality.py         # badge colours and structured data on patched pages
python3 fix_social_tags.py          # og:type/og:url and X card tags where missing
python3 fix_internal_links.py       # run twice if it reports changes
python3 noindex_french.py           # keeps French out of the index, see below
python3 build_sitemap.py            # always last
python3 ping_indexnow.py            # optional: .github/workflows/indexnow.yml pings changed pages after each push
```

Every script takes `--check` and is idempotent. `fix_cross_language.py`,
`fix_consent_order.py` and `patch_generators.py` still apply; run the `build_*`
scripts again after `fix_cross_language.py`.

Meta descriptions are 120-160 characters, answer first, unique per page.
`meta_text.fit()` holds the window and stops the build when a page cannot meet
it. `description` and `pair_description` in `build_chemical_pages.py` and `page`
in `build_compare_pages.py` build them from the data; industry charts and
polyurethane keep theirs in `build_industry_charts.py` and
`build_polyurethane_pages.py`; every other page is listed in
`data/meta_descriptions.json`. Percentages in those hand-written texts are the
share of rows rated A or B at 20 °C, from `class_stats`, and do not update when
the data changes. The title template from the Ahrefs fixes (commit `5c3e82dfd2`,
October 2026) is `ahrefs_title` in `page_i18n.py`.
Redirect stubs are no longer written — the Cloudflare Worker
serves those URLs as 301s (`worker/`, commit `dfedd271e2`). The industry
chart pages under `charts/` are written whole by `build_industry_charts.py`
and are skipped by `build_chart_tables.py` and left alone by
`fix_page_quality.py`.

## Index policy

| Pages | Robots | Sitemap |
|---|---|---|
| Chemical pages en, de, es (283 each) | indexable | yes |
| Material pages en, de, es | indexable | yes |
| Charts, compare index, tools en, de, es | indexable | yes |
| Comparison pages en, de, es (276 each) | `googlebot: noindex`, other engines index | yes, for Bing |
| Pair pages en, de, es with substantial data | `googlebot: noindex`, other engines index | yes, for Bing |
| Thin pair pages, or without a rating | `googlebot: noindex` | no |
| Everything fr, pt, zh | `robots: noindex,follow`, no hreflang pointing at it | no |
| Legacy/redirect URLs | 301 from the Cloudflare Worker, no HTML on disk | no |

French was taken out of the index on 2026-09-28 (`noindex_french.py`), so only
English, German and Spanish are indexed.

Pair and comparison pages were hidden from Google on 2026-12-29, after the fall
in Google's June 2026 spam update. The switch is one constant,
`HIDE_FROM_GOOGLE` in `build_chemical_pages.py`: set it to `False` and rebuild
to offer them again. Search Console lists them as "Excluded by noindex", as
intended, and Bing keeps them.

## Adding a chemical page

Add an entry to `data/chemical_pages.json` with the exact German name of the
source row group as `source`, and the six names. Run the build. A page never
picks its data by name matching.

## Changing a rating

Add an entry to `data/rating_overrides.json`. Use `corrected` only when at
least two independent published sources disagree with the source in the unsafe
direction; otherwise `disputed`. Give the references.

## Retired scripts

`generate_chemical_pages.py`, `generate_chemical_material_pages.py`,
`generate_pair_pages.py`, `enrich_chemical_pages.py`, `create_chemicals.py`,
the `add_*.py`, `fix_ratings*.py`, `fix_*mappings.py`, `ctr_optimize*.py`,
`fix_meta_descriptions.py`, `seo_*.py`, `generate_zh_pages.py`,
`rebuild_materials.py`, `fix_german_chemical_names.py` and `build_index.py`
exit with a message. They are kept for history only.
