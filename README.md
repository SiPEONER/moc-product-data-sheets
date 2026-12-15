# MOC Product Data Sheets (MOC-PDS) and Product Ad Sheets (MOC-PAS)

Master templates and build kit for every MOC Products data sheet and ad sheet. Started 2026-11-05 from the designer's concept (Rev003 layout) with the MOC-BSM-001 brand fixes applied. Live library: https://datasheets.mocproducts.app (Data Sheets and Ad Sheets).

## Documents

- **MOC-PDS, Product Data Sheet** (`template.html`): the technical sheet. Built for every product.
- **MOC-PAS, Product Ad Sheet** (`ad_template.html`): the one-page sales sheet. Built for every product whose data file has an `"ad"` block. A product sold from an ad alone has `"pds": false` and gets no data sheet.

## Fitting long sheets

The build tries, in order, until a sheet fits: the standard layout; smaller running text (down to 8 pt, never below); Application full width under the description; a compact header (shorter band and bottle); two pages, with long instructions (and, if needed, Specifications) on page 2 under a slim band. The log says which one each sheet used.

Ad sheets step the claim down first (74 pt to 41 pt), then the running text, then narrow the text column for jugs and kits that are wider than a bottle. Ad sheets stay one page.

## Migrating the old sheets (done 2026-11-05, 215 products)

```
python3 tools/extract_ppd.py <old PDFs> --out drafts --img img   # read each old sheet: text, name (OCR), bottle photo
python3 tools/promote.py                                        # drafts -> products/*.json (names, sections, spelling)
python3 build.py
```

Ad sheets (done 2026-11-05):

```
python3 tools/extract_ad.py <old ad PDFs> --out drafts_ad --img img_ad   # claim, name, copy, benefits, fine print, photo
python3 tools/promote_ad.py                                            # match to the data sheet, newest ad wins
python3 build.py
```

`tools/promote_ad.py` lists the old ads set aside (service menus, service kits and programs: not single-product ads), the ads matched by hand (no item number printed), and the names of ad-only products.

`tools/promote.py` holds the hand-checked names, the library sections (by item-number range), and the spelling corrections; each correction is logged in the product's `review` list. Product claims and figures are never edited by the scripts.

## Product photos

```
python3 tools/photos.py swap picks.json   # put better cutouts in img/ (records the source in "photo")
python3 tools/photos.py normalize         # trim every photo to the product, cap at 1,800 px
python3 tools/upscale.py                  # 4x sharpen photos still under 900 px (stopgap until renders)
```

Package types 08 to 24 (see `package-types.csv` in the project notes) show the flat front label instead of a bottle: the newest print file from the New Logo Project folder, cropped to the front panel, saved to `img/labels/<item>.png`, with `photo.kind` set to `label` (the sheet then draws it as a keylined card across the band edge). Types 01 to 07 get new-label renders (additive bottles, 1 gal jugs and 5 gal pails done; aerosols, quarts and Pro Series rounds to come).

New-label renders come from the "Product label redesign" chat through `incoming-photos/` on Andy's computer. A plain `<item>.png` is the product's default image. A size suffix (`<item>_5gal.png`, later `_55gal`, `_32oz`, `_13oz`) is the image for that size only: it is stored as `img/sizes/<item>_<size>.png` and recorded in the product file under `photo_sizes`; it becomes the main photo (with `photo.package` set) only when the product has no new-label default image. On the data sheet, photos are drawn full height but capped at 2.24 in wide (2.12 in compact), so wide packages such as pails stop at the right margin.

Use only photos with the current MP label: most masters in the per-item folders of PPD photos carry the old M&C label; the "0 - New Logo" folder is current. Each product file's `photo` says where its photo came from and whether it was upscaled.

## Product names

Names are capped at two lines (the fit ladder narrows the type before it allows a third). Two optional fields in a product file control where a name breaks: `"name_keep": ["Cold-side"]` keeps a phrase on one line (never split at its hyphen), and `"name_break": ["Cold-side"]` forces the data sheet name onto a new line before that phrase. 1120 uses both: TURBOCLEAN / COLD-SIDE TURBO CLEANER.

## How it works

One layout (`template.html`) plus one data file per product (`products/<item>.json`). `build.py` fills the layout with each data file and writes three files per product to `out/`:

- `MOC-PDS-<item>_<Name>_REV-<x.y>.pdf`: the US Letter sheet to print or send
- `.png`: a preview image
- `.html`: the same sheet as a self-contained web page

```
pip install jinja2 playwright
python3 -m playwright install chromium
python3 build.py          # every product
python3 build.py 01011    # one product
```

The build stops with "Fix before release" when a sheet runs off the page or its description slides under the product photo. Shorten the copy and build again.

After the sheets, the build writes the public library site to `web/`: one card per product (every data file except the master template, `00000`), grouped by `library_section`. Commit `web/` with the sheets; the subdomain's Vercel project deploys that folder as-is (Root Directory `web`, no build command). `NOINDEX` at the top of `build.py` keeps search engines out until launch is approved.

## Adding a product

1. Copy `products/00000.json` (the master template) to `products/<item>.json`.
2. Fill in the fields, following the rules below.
3. Put the bottle render in `img/<item>.png`: a rendered bottle with the current label art, transparent PNG, at least 1,200 px tall. Leave `image` empty to show the placeholder frame.
4. Run `python3 build.py <item>`.

## Fields

| Field | What goes in it |
| --- | --- |
| `item` | Five-digit item number, without the # |
| `name` | Product name, title case (the sheet sets it in capitals) |
| `category` | Top label in the band, e.g. Automotive Additives & Lubricants |
| `library_section` | Group on the library site, e.g. Engine Treatments |
| `rev`, `issued` | Decimal revision (3.0) and year |
| `image` | Path to the photo cutout, or empty |
| `features` | 5 to 7 items. `{ "lead": "...", "text": "..." }` for a bold lead-in, or `{ "text": "..." }` |
| `description` | One paragraph, about 80 words |
| `specs` | Rows of `[test, ASTM method, typical result]`; leave the method empty for N/A; 8 rows at most |
| `application` | One or two sentences |
| `packaging` | One row per size: `[fill, case quantity, case weight]` |
| `ratings` | Optional performance ratings, e.g. `["Gloss 8", "Durability 4"]` |
| `ad` | Optional ad sheet block: `headline` (the claim), `description` (paragraphs split by a blank line), `benefits_label` (e.g. Performance Benefits), `benefits`, `footnotes` (fine print for starred claims), `callout`, `image` (optional ad photo), `rev` |
| `pds` | `false` for an ad-only product (no data sheet) |
| `photo` | Where the photo came from (`source`), its height (`px`), and `upscaled` when it was sharpened from a low-res original |
| `source`, `review` | Where the data came from, and what still needs a product expert's check |

## Files

- `assets/fonts/`: Montserrat 400/700/900 (OFL licence included)
- `assets/logos/`: box logo, knockout (used on the sheet) and primary
- `img/`: bottle images. The two current ones are stand-ins cut from the concept PDF (about 390 px wide); they will be replaced by rendered bottles with the label art applied.
- `web/`: the public library site (generated; Vercel deploys this folder)

`out/` (working files), `site/` (the internal review page), `drafts/`, `drafts_ad/`, `img_ad/` (extraction output) and `review/` (the product-expert review list) are kept out of git; they live in the build kit in Andy's MOC-BRAND-STYLE-GUIDE folder.

## Compatibility charts (updated 2026-11-23)

- `charts/<slug>.json` -> `python3 tools/charts.py` -> `/charts/<slug>` pages, PDFs in `/charts/pdf/` and the `/charts/` home page. Six charts: atf-0411, atf-0413, atf-0611, cvt, dct-dsg, coolant. All drafts until a product expert signs off (`status`).
- The `/charts/` home page searches every chart at once and links into a chart with `?q=`, which pre-fills that chart's search. A search that matches a chart's "do not use" list shows a Not recommended notice instead of "no match".
- The "For the product expert" box sits at the bottom of each draft page and is never in the PDF.

## Technical Service Bulletins (MOC-TSB, added 2026-11-23)

- `tsb/<vol>-<no>.json` is one bulletin (Machine & Equipment Department); `tsb/img/` holds its figures. `python3 tools/tsb.py` builds every PDF (`tsb_template.html`, Letter, fitted to one page by shrinking the photo row, else run on to more pages) and the pages at `/tsb/` and `/tsb/<vol>-<no>`.
- Sources: OneDrive "MOC Support - Technical Service Bulletins/<year>/" (15 PDFs, Vol. 22 No. 01 to Vol. 26 No. 04) plus the EDR Advanced Module draft in "MOC_PDS_TSB_Art_Team_Package" (filed as Vol. 26 No. 05, Andy 2026-11-23).
- 2011 to 2021 (added 2026-11-23): 166 bulletins from the same OneDrive year folders (167 PDFs; "Vol 15 No 17 - Smart Tech Engine Flush" is a duplicate of 15-18 and is left out). The two 2019 "MOC Bulletin" notices are filed as 19-EN1 and 19-EN2. Original attachments (Do-It-Right sheets, flyers, adapter charts) are kept as page images after the bulletin, marked "as issued; not redrawn". Long bulletins run to more pages instead of shrinking the type.
- Old bulletins were extracted and edited by `tools/tsb_legacy/` (extract.py reads the PDFs, edit.py applies the light edit, overrides.py holds the hand fixes). They are kept for the record: the JSON files are now the source, so edit those directly.
- Figures are cropped from 400 dpi renders of the original PDFs, so arrows and labels drawn over the photos stay.
- Copy is a light brand edit (Andy, 2026-11-23): same facts, part numbers, steps and dates; "NEW!!" becomes the NEW tag; stock openers trimmed; typos fixed. Each JSON keeps its `source` file name.
- A new bulletin: add `tsb/<vol>-<no>.json` and its images, run `python3 tools/tsb.py`, then `build.py`'s site step to update the nav count.

## Service category coding (2026-11-24)

- `service_categories.csv` lists the 114 service-department products with their category, band word, sub category and grade, from the "Service Department Category + Color Coding" doc (Andy signed off 2026-11-20). Not used by the build yet.
- The data sheet header does not show the category band for now (Andy, 2026-11-24): it stays aligned with the other sheets. A band in the header was tried and taken out the same morning.
- F3 label images (77 service labels with the color band) swapped in on 2026-11-24.

## Site shell (2026-11-24)

- `site.css` is the one copy of the library frame (fonts, sheet, masthead and nav, hero, search field, buttons, section bar, card grid, footer). `build.py` copies it to `web/site.css`; every page links it (`site.css` or `../site.css`) before its own content styles. Change the frame there, never in a page template.
- The masthead is `build.nav_html(current, prefix)`: brand plus the five libraries with their counts, current library marked. Data Sheets, Ad Sheets, Product Images, Compatibility Charts and Service Bulletins all use it.
- Card grids (charts, bulletins, images): `.cards` clips the last column's and last row's 1px rules under the 2px frame. Whatever ends `main` drops its bottom rule; the footer's top rule is the only one.
- Check alignment with `node "MOC-BRAND-STYLE-GUIDE/Claude outputs/resource-library-layout-audit.js"` from the kit root: every template prints the same frame, masthead, nav, hero and title numbers at 1920, 1440, 1280, 1024, 768 and 390 px. Its "over" list shows the grid cards' last 1px, which the grid clips on purpose, and the Data and Ad Sheets section index, which scrolls sideways inside itself on tablets and phones.

## Template rules

- **Page:** US Letter, one page, 0.7 in side margins. Black band at the top, black footer band.
- **Type:** Montserrat 400, 700 and 900 only. Product name 34 pt Black, uppercase, -0.01em, two lines at most (the build widens the line while it clears the bottle, then steps down to 30, 27 or 24 pt). Caps labels 0.10em. Body 9.25 pt, tracking 0.
- **Color:** #000000 and #FFFFFF only. The bottle render is the one full-color element.
- **Logo:** box logo, knockout, 0.5 in wide, 0.25 in from the top and right edges.
- **Doc number:** `MOC-PDS-<item> // REV x.y` in the footer. Revisions continue the old count (Rev003 = REV 3.0).
- **Sections, in this order:** 01 // Outstanding Features, 02 // Description, 03 // Specifications, 04 // Application, 05 // Packaging.
- **Features:** 5 to 7, nine lines at most. Optional bold lead-in, then `//` and the benefit; one style per sheet. Any number cites its test.
- **Description:** one paragraph, about 80 words. Name the product in full once (MOC® Motor Oil Conditioner).
- **Specifications:** Test, ASTM Method, Typical Results; 8 rows at most; N/A where no method applies.
- **Packaging:** Fill in fl. oz. with mL, matching the label; then Case Quantity and Case Weight.
- **Bottle:** a rendered bottle with the current label art, transparent PNG, at least 1,200 px tall, same camera and lighting on every sheet.
- **Copy:** no em dashes; `//` between parts of a label or address; MOC is a partner, never a vendor.

## Deploy

Push to `main`; Vercel deploys `web/` to https://datasheets.mocproducts.app (Vercel project `moc-product-data-sheets-web`, Root Directory `web`, no build command). The project's `.vercel.app` addresses redirect to the custom domain (`web/vercel.json`). Run `python3 build.py` and commit `web/` together with any product change, so the live site always matches the data files.

## Application Guides (MOC-APG, added 2026-12-15)

- `guides/<slug>.json` is one guide: a lookup by make, model year and (where it matters) car or truck. `guides/img/<slug>/` holds its art; `guides/brands/` holds partner logos (vector paths copied exactly from the partner's own artwork, never redrawn).
- `python3 tools/guides.py` builds `/guides/` (index), `/guides/<slug>` (the step-by-step lookup page, `guide_template.html`) and two PDFs per guide in `/guides/pdf/` (`guide_print.html`): a one-page shop poster sorted by product, and a two-page A to Z sheet (every make, then clip profiles, install steps and notes). The PDFs use the MOC Doc Spec standard header and footer; a partner logo replaces the MOC logo in the header.
- A new guide is a new data file plus its art: no new design or code. Rows give one code per model year; `combos` lists combined codes (MC/T = MC on alloy wheels, T on steel wheels). Groups "Passenger cars" and "Trucks / SUVs" are a choice for the tech; "Most / Some vehicles" are shown together because the source names no models.
- Links: `/guides/<slug>?make=bmw&year=2015` (and `&type=Trucks / SUVs`) opens straight on the answer; the QR codes on the PDFs point at the guide page.
- First guide: Bison Wheel Weights (`wheel-weights`), from Bison's Wheel Weight Application Guide (2011 to 2025, 38 rows, every cell checked against the original's colors and text). Draft until Bison data review; its open questions are in the guide's `review` list and in the page's review box.
