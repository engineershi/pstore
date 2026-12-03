# Fiverr listing — Amazon Affiliate Niche Validation Report

Everything below is ready to paste into Fiverr. **Do not paste this file** — the
marketplace copy is inside the fenced blocks. `trypstore.com` never appears in
the public copy; the only proof is the gallery images and the uploaded,
domain-free sample PDF.

Files in this folder:
- `01-cover.png`, `02-sample.png`, `03-whats-inside.png` — upload as the 3 gallery images, in order.
- `sample-report.pdf` — upload as the PDF preview (6 real report pages, no URL).
- `assets/` — source page renders used to build the images (do not upload).

---

## 1. Copy-paste fields

### Title (80 char max, must start "I will")
```
I will validate your Amazon affiliate niche with real commission math
```

Alternates if the primary is rejected:
```
I will research if your Amazon affiliate niche is worth building
I will write a 90 day Amazon affiliate niche validation report
```

### Category / metadata
- Category: **Business**
- Subcategory: **Market Research**
- Service type: Market Research
- Language: English
- Country: United States (marketplace the report models by default)

### Search tags (5, each ≤20 chars)
```
amazon affiliate
niche research
amazon associates
market research
keyword research
```

### Description (≤1200 chars)
```
Most niche research hands you a keyword spreadsheet and leaves the decision to you. This gives you the decision.

I take ONE Amazon affiliate niche, pull the live listing data, and calculate what a click is actually worth after Amazon's commission. Then I tell you whether the page can pay for the work it takes to rank it — and give you the 90-day plan to the first $1,000.

WHAT'S INSIDE
• Verdict: BUILD, CONDITIONAL or AVOID, with the reason in one paragraph
• Commission math: order value × category rate = value per click, plus the clicks you need
• Price band: where the money is (the same traffic pays up to 17x more in a better category)
• Competition read: review counts, rating spread, and whether the first page is beatable
• 90-day plan: the pages to publish first and the affiliate placement that converts

WHO IT'S FOR
Amazon Associates and affiliate-site owners about to spend weeks on a niche. Not for KDP book ideas — I have a separate gig for that.

WHY ME
I run a keyless Amazon niche-finder that models commission by category instead of the 4% / $40 default. A real sample report is attached.

TURNAROUND
2 business days from your answers. One niche per order.
```

### Packages

| | Basic | Standard | Premium |
|---|---|---|---|
| **Name** | One Niche — The Decision | Three Niches + Head-to-Head | Five Niches + Briefs + Call |
| **Price** | $49 | $89 | $149 |
| **Delivery** | 2 days | 3 days | 5 days |
| **Revisions** | 1 | 2 | 2 |
| **Niches validated** | 1 | 3 | 5 |
| Verdict + commission math | ✓ | ✓ | ✓ |
| Price band + competition read | ✓ | ✓ | ✓ |
| 90-day page plan | ✓ | ✓ | ✓ |
| Head-to-head vs 1 competitor per niche | — | ✓ | ✓ |
| Content briefs for the first 3 pages | — | — | ✓ |
| 30-minute strategy call | — | — | ✓ |

Package descriptions (paste into each package's description box):
```
BASIC — One niche, fully validated. Verdict, commission math, price band, competition read, and the 90-day plan. One revision.
```
```
STANDARD — Three niches so you can compare. Everything in Basic for each niche, plus a head-to-head against one named competitor. Two revisions.
```
```
PREMIUM — Five niches and a build plan. Everything in Standard, plus content briefs for the first three pages of your chosen niche and a 30-minute strategy call. Two revisions.
```

### Gig extras (3)
| Extra | Price | +Delivery |
|---|---|---|
| Extra niche (same report format) | $29 | +1 day |
| 24-hour delivery | $39 | — |
| Head-to-head vs a named competitor | $19 | +1 day |

### Requirements (ask at checkout; mark 1–3 required)
```
1. What niche or product idea should I validate? (One sentence is fine.) [required]
2. What are you deciding: start a new site, pick a product, or enter a market? [required]
3. What is your target monthly revenue from this niche, if known? [required]
4. Do you already have traffic or pages? (Share URLs in the order chat, not here.)
5. What is your deadline? (A date, not "ASAP".)
```

### FAQ (paste as gig FAQ)
```
Q: Is this the same as your KDP gig?
A: No. KDP asks "will the book sell?". This asks "will the affiliate page earn its keep?". Different math.

Q: Do you guarantee rankings or earnings?
A: No. You get the data, the assumptions and the plan. Google decides the rest.

Q: What counts as one niche?
A: One keyword-level market, e.g. "best espresso machines for small kitchens". Not a whole category like "kitchen".

Q: What if the niche is a bad idea?
A: I tell you. An AVOID verdict with the reason is a successful report — it saves you weeks.

Q: What do you need from me?
A: The three required answers at checkout. That is enough to start.

Q: How fast is delivery?
A: 2 business days after your answers. The 24-hour extra is available if you need it sooner.

Q: Will you write the content?
A: This is research plus a plan. Premium adds briefs for the first three pages.

Q: Can you validate a product instead of a niche?
A: Yes. Give me the product idea; the commission math and competition read still apply.

Q: Which Amazon marketplace?
A: US by default. Tell me if you sell in another marketplace and I will adjust the commission table.

Q: Refunds?
A: Handled through Fiverr. If I cannot deliver a usable report, I will cancel the order.
```

### Seller bio (About the seller, ≤600 chars)
```
Operator, not a researcher-for-hire. I build keyless Amazon niche tools that score markets on category commission math. I have modelled per-click value from grocery (~$0.03) to jewelry (~$0.51) — the 17x spread most niche reports ignore. I write the report I wished existed before building affiliate pages: one verdict, the money, and the next 90 days.
```

---

## 2. Image / PDF upload order
1. `01-cover.png` — cover (1280×769, 288 KB)
2. `02-sample.png` — real pages + verdict/click/callouts (1280×769, 262 KB)
3. `03-whats-inside.png` — five deliverables (1280×769, 171 KB)
4. PDF preview: `sample-report.pdf` (6 pages, 35 KB, no URL)

Do **not** upload `assets/*` — those are the raw page renders.

---

## 3. Owner fulfilment SOP (internal)

### Generate the report
```bash
cd /root/projects/trypstore.com/app
PSTORE_DB=app/pstore.db python3 report.py "<buyer niche>" --mine \
  --prepared-for "<Buyer first name>" --out "/tmp/report-<buyer-slug>.pdf"
```
- `--mine` fetches the niche live if it is not already saved. If mining fails,
  mine it in the admin console first, then re-run without `--mine`.
- `--prepared-for` puts the buyer's name on the cover.
- Check the PDF opens, the verdict is present, and the money table is not blank.
- For 3 or 5 niches, build each PDF and either deliver a zip or merge with
  `pdfunite a.pdf b.pdf c.pdf bundle.pdf`.

### Delivery message
```
Hi {buyer},

Your report is attached: {niche}-validation.pdf

Verdict: {BUILD | CONDITIONAL | AVOID}. The short version: {one sentence with
the value per click and the clicks needed for $1,000}.

If one assumption looks wrong for your market, reply here and I will re-run
that single number.

— Salahuddin
```

### Rules
- Keep every message, file and payment inside Fiverr. No email, no invoice, no
  external checkout.
- Never guarantee rankings or income; the report already says "estimate, not a
  promise".
- An AVOID report is a delivered product, not a refund.
- Mark the order complete only after the PDF is attached and the message sent.

---

## 4. Launch plan (7 days)
1. Publish the gig at $49 / $89 / $149 with the 3 images + sample PDF.
2. Post the free sample (gallery page 2) in two Amazon Associates / affiliate
   communities — no link to Fiverr, answer a real "is this niche good?" question.
3. Message the last 5 people who asked you a niche question; offer the Basic at
   launch price in exchange for an honest review **inside Fiverr**.
4. First 3 orders: deliver in <24h even if not paid for the rush extra. Reviews
   are the compounding asset.
5. Kill criteria: if <2 orders in 14 days, rewrite the title around a single
   high-intent phrase ("Amazon affiliate niche research") before changing price.

Compliance: no external URLs, no contact info, no fake badges, no earnings
guarantees, no off-platform payment.
