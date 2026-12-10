#!/usr/bin/env python3
"""Fetch all 1-3 star reviews and newest 4-5 star reviews across nathabit.in."""

import json
import ssl
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CTX = ssl._create_unverified_context()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Content-Type": "application/json",
    "Accept": "application/json",
}


def fetch_review_page(pid: str, page: int, rating: int):
    payload = {
        "product_id": pid,
        "current_page": page,
        "apply_filter": True,
        "filter_rating": rating,
    }
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                "https://nathabit.in/api/v1/reviews",
                data=json.dumps(payload).encode("utf-8"),
                headers=HEADERS,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15, context=SSL_CTX) as resp:
                return json.loads(resp.read().decode("utf-8", errors="ignore"))
        except Exception as e:
            if attempt == 2:
                return {"error": str(e), "data": []}
            time.sleep(0.5 * (attempt + 1))


def fetch_all_for_product_rating(prod: dict, rating: int, max_pages: int = 20):
    pid = prod["shopify_product_id"]
    out = []
    first = fetch_review_page(pid, 1, rating)
    rows = first.get("data") or []
    total_pages = min(first.get("total_page") or 1, max_pages)
    for r in rows:
        out.append((prod, r))
    for pg in range(2, total_pages + 1):
        res = fetch_review_page(pid, pg, rating)
        for r in (res.get("data") or []):
            out.append((prod, r))
    return out


def main():
    base = Path(__file__).parent
    catalog = json.loads((base / "catalog_scan.json").read_text())

    # Build list of (prod, rating, max_pages) tasks:
    # - ALL 1, 2, 3 star reviews across entire catalog
    # - Top 2 pages of 4-star reviews for products with 4-star reviews (up to top 80 products by review count)
    # - Page 1 of 5-star reviews is already in catalog_scan.json, plus we can fetch page 2 for top 50 products
    tasks = []
    for idx, p in enumerate(catalog):
        rd = p["review_data"]
        if (rd.get("one_star") or 0) > 0:
            tasks.append((p, 1, 30))
        if (rd.get("two_star") or 0) > 0:
            tasks.append((p, 2, 30))
        if (rd.get("three_star") or 0) > 0:
            tasks.append((p, 3, 30))
        if (rd.get("four_star") or 0) > 0 and idx < 80:
            tasks.append((p, 4, 2))
        if (rd.get("five_star") or 0) > 0 and idx < 50:
            tasks.append((p, 5, 2))

    print(f"Total fetch tasks: {len(tasks)}")
    t0 = time.time()
    all_reviews = []

    # Include page-1 reviews already scraped from catalog_scan.json
    for p in catalog:
        for r in (p["review_data"].get("data") or []):
            all_reviews.append((p, r))

    with ThreadPoolExecutor(max_workers=15) as ex:
        futs = [ex.submit(fetch_all_for_product_rating, p, rating, mp) for (p, rating, mp) in tasks]
        done = 0
        for fut in as_completed(futs):
            done += 1
            all_reviews.extend(fut.result())
            if done % 50 == 0 or done == len(tasks):
                print(f"  Completed {done}/{len(tasks)} tasks ({time.time()-t0:.1f}s), raw reviews: {len(all_reviews)}")

    # Deduplicate by (shopify_product_id, customer_name, created_at, overall_rating, review_details)
    seen = set()
    deduped = []
    for p, r in all_reviews:
        details = (r.get("review_details") or "").strip()
        title = (r.get("review_title") or "").strip()
        if not details and not title:
            continue
        key = (
            p["shopify_product_id"],
            (r.get("customer_name") or "").strip(),
            (r.get("created_at") or "").strip(),
            r.get("overall_rating"),
            title,
            details,
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append({
            "sku_slug": p["slug"],
            "sku_title": p["title"],
            "shopify_product_id": p["shopify_product_id"],
            "category": p.get("category") or "Uncategorized",
            "url": p["url"],
            "rating": int(r.get("overall_rating") or 0),
            "title": title,
            "body": details,
            "author": (r.get("customer_name") or "Anonymous").strip() or "Anonymous",
            "date": (r.get("created_at") or "")[:10],
            "created_at": r.get("created_at") or "",
            "source": "nathabit.in",
        })

    deduped.sort(key=lambda x: x["created_at"], reverse=True)
    out_path = base / "nathabit_all_fetched_reviews.json"
    out_path.write_text(json.dumps(deduped, indent=2, ensure_ascii=False))
    print(f"Saved {len(deduped)} unique written reviews to {out_path}")

    from collections import Counter
    print("Rating breakdown of ALL fetched:", Counter(r["rating"] for r in deduped))
    print("Rating breakdown of NEWEST 500:", Counter(r["rating"] for r in deduped[:500]))
    print("Newest 500 date range:", deduped[499]["date"], "to", deduped[0]["date"])
    low = [r for r in deduped if r["rating"] <= 2]
    print(f"Total 1-2 star written reviews fetched: {len(low)}")
    if low:
        print("Newest 10 1-2 star dates:", [r["date"] for r in low[:10]])
        print("By year for 1-2 star:", Counter(r["date"][:4] for r in low))
    three = [r for r in deduped if r["rating"] == 3]
    print(f"Total 3 star written reviews fetched: {len(three)}")
    if three:
        print("By year for 3 star:", Counter(r["date"][:4] for r in three))


if __name__ == "__main__":
    main()
