# Nat Habit Product Risk Radar

A static, mobile-friendly single-page dashboard built with plain HTML, CSS, JavaScript, and Chart.js (zero build step, zero backend, ready for GitHub Pages).

## Purpose
Surface which Nat Habit SKUs drive the highest customer friction — led by texture/consistency, smell/odor, and packaging/breakage across Ready to Apply Fresh Henna Paste and Kacchi Neem Combs — and compare D2C (`nathabit.in`) ratings against marketplace reality (`Amazon.in`).

## Data & Zero-Synthetic-Data Guarantee
All numbers, charts, tables, and quotes on the page are computed live in the browser from [`reviews.json`](./reviews.json). Zero synthetic or illustrative data is used.

- **`nathabit.in`**: All 390 product pages in `nathabit.in/sitemap.xml` were scanned, capturing exact catalog star counts and collecting the **500 newest written reviews** (`2025-08-02` to `2026-11-30`) plus all **897 earlier 1–3★ written reviews** (`1,397` total verbatim reviews stored in `reviews.json`).
- **`Amazon.in`**: Ratings and review counts collected for Nat Habit listings and matched to the **top 40 SKUs** by `nathabit.in` review volume.
- **`Blinkit` & `Zepto`**: Checked live on `blinkit.com` and `zeptonow.com` web storefronts; neither publicly displays star ratings or review counts on web product cards or pages, and this is labeled transparently in the UI.
- **Theme classification**: Complaint themes (`Leak or Spillage`, `Smell Off / Odor`, `Expiry, Spoilage or Batch`, `Texture or Consistency`, `Packaging or Product Damage`, `Delivery or Order Issue`) are deterministically rule-classified from verbatim 1–3★ text (excluding negated/praise phrases) and labeled as rule-classified.

## Run Locally / Deploy to GitHub Pages
```bash
python3 -m http.server 8080
```
Then open `http://localhost:8080`. To deploy to GitHub Pages, push this directory to a repository and enable Pages from the root branch.

---
*Prepared by Lakshay Papneja, not affiliated with Nat Habit.*
