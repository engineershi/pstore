# Fiverr gig kit — Amazon Affiliate Niche Validation Report

Ready-to-upload assets for the $49/$89/$149 gig. Everything here is offline and
self-contained; no external URLs appear in the public copy or images.

## Upload checklist
1. **Gig title** — paste from `listing.md` → Title (69/80 chars).
2. **Category** — Business → Market Research.
3. **Tags** — the 5 from `listing.md` (all ≤20 chars).
4. **Description** — the single safe block under "Description" (1181/1200 chars,
   no `trypstore.com`, no URLs).
5. **3 gallery images**, in this order:
   - `01-cover.png` (1280×769, 288 KB)
   - `02-sample.png` (1280×769, 262 KB)
   - `03-whats-inside.png` (1280×769, 171 KB)
6. **PDF preview** — `sample-report.pdf` (6 pages, 35 KB, 0 URL hits).
7. **Packages** — Basic $49 / Standard $89 / Premium $149 from `listing.md`.
8. **Extras** — extra niche $29, 24-hour $39, head-to-head $19.
9. **Requirements** — the 5 questions; mark 1–3 required.
10. **FAQ** — paste the 10 Q&As.
11. **Publish**, then run the 7-day launch plan in `listing.md`.

## File map
| File | Purpose |
|---|---|
| `listing.md` | Full copy-paste listing, packages, FAQ, extras, SOP, launch plan |
| `01-cover.png` | Cover: "Will this niche pay for the page?" + real verdict page |
| `02-sample.png` | Real report spread + VIABLE / $1.23 / 810 callouts |
| `03-whats-inside.png` | The five deliverables |
| `sample-report.pdf` | Sanitized 6-page sample (real pages 2–7, no domain) |
| `01-cover.html`, `02-sample.html`, `03-whats-inside.html` | Source for the images |
| `assets/report-verdict.png`, `assets/report-math.png` | High-res page renders used in the tiles |

## How the images were made (reproducible)
The tiles are 1280×769 HTML screenshots so text is crisp and nothing is cropped:
```bash
cd ops/fiverr
chromium --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=1 --window-size=1280,769 --virtual-time-budget=3000 \
  --screenshot="$PWD/01-cover.png" "file://$PWD/01-cover.html"
```
The sample PDF is pages 2–7 of the live report (verdict → 90-day plan), so it
contains no website URL:
```bash
pdftoppm -png -r 160 -f 2 -l 2 sample.pdf assets/report-verdict
pdftoppm -png -r 160 -f 3 -l 3 sample.pdf assets/report-math
pdfseparate -f 2 -l 7 sample.pdf part-%d.pdf
pdfunite part-2.pdf part-3.pdf part-4.pdf part-5.pdf part-6.pdf part-7.pdf sample-report.pdf
```

## Verified
- All three PNGs are exactly **1280×769** and under Fiverr's 5 MB limit.
- Each HTML prints to **1 page**; all headline/callout text is present (no clipping).
- Public description: 1181 chars, no URL, no brand domain.
- `sample-report.pdf`: 6 pages, 0 `trypstore`/`http`/`www.` hits.

## Compliance guardrails
- Keep all contact and payment inside Fiverr.
- No ranking or income guarantees; the report itself says "estimate, not a promise".
- No external links, no Fiverr logos/badges, no fake scarcity.
- An AVOID verdict is a delivered product, not a refund.
