#!/usr/bin/env python3
"""Scan nathabit.in sitemap product pages and collect catalog + newest reviews."""

import json
import re
import ssl
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CTX = ssl.create_default_context()
    SSL_CTX.check_hostname = False
    SSL_CTX.verify_mode = ssl.CERT_NONE

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def post_json(url: str, payload: dict, timeout: int = 15) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={**HEADERS, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def extract_json_object_after(text: str, key_marker: str):
    idx = text.find(key_marker)
    if idx == -1:
        return None
    start = text.find("{", idx + len(key_marker))
    if start == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, min(len(text), start + 150000)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    return None


def unescape_rsc(raw: str) -> str:
    # RSC embeds JSON inside a JS string literal where quotes are escaped as \"
    try:
        return json.loads('"' + raw.replace("\n", "\\n").replace("\r", "\\r") + '"')
    except Exception:
        return raw.replace('\\"', '"').replace("\\\\", "\\")


def parse_product_page(url: str):
    slug = url.rstrip("/").split("/")[-1]
    try:
        html = fetch_text(url, timeout=15)
    except Exception as e:
        return {"slug": slug, "url": url, "error": str(e)}

    # Extract product title from JSON-LD or <title>
    title = None
    ld_matches = re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    category = None
    price = None
    for ld in ld_matches:
        try:
            obj = json.loads(ld)
            if isinstance(obj, dict) and obj.get("@type") == "Product":
                title = obj.get("name")
                offers = obj.get("offers")
                if isinstance(offers, dict):
                    price = offers.get("price")
                elif isinstance(offers, list) and offers:
                    price = offers[0].get("price")
                break
        except Exception:
            pass
    if not title:
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        if m:
            title = re.sub(r"\s*\|\s*Nat Habit.*$", "", m.group(1).strip())

    # Extract shopifyProductId near reviewData
    rev_idx = html.find('reviewData\\":')
    if rev_idx == -1:
        rev_idx = html.find('reviewData":')
    if rev_idx == -1:
        return {"slug": slug, "url": url, "title": title, "shopify_product_id": None, "review_data": None}

    window = html[max(0, rev_idx - 400) : rev_idx + 20]
    m_pid = re.search(r'shopifyProductId\\?":\\?"(\d+)\\?"', window)
    if not m_pid:
        m_pid = re.search(r'shopifyProductId\\?":\\?"(\d+)\\?"', html)
    shopify_pid = m_pid.group(1) if m_pid else None

    # Extract category from collection/category in HTML if present
    m_cat = re.search(r'\\"category\\":\{\\"data\\":\{\\"attributes\\":\{\\"(?:name|title)\\":\\"([^"\\]+)\\"', html)
    if m_cat:
        category = m_cat.group(1)

    # Extract reviewData JSON object
    marker = 'reviewData\\":'
    escaped = True
    if html.find(marker) == -1:
        marker = 'reviewData":'
        escaped = False

    # Because escaped JSON has \" instead of ", let's unescape a slice around reviewData
    if escaped:
        slice_txt = html[rev_idx : rev_idx + 50000]
        # Find end of the script push string: \n"])</script>
        end_script = slice_txt.find('"])</script>')
        if end_script != -1:
            slice_txt = slice_txt[:end_script]
        unesc = slice_txt.replace('\\"', '"').replace('\\\\"', '\\"').replace("\\\\", "\\")
        raw_obj = extract_json_object_after(unesc, 'reviewData":')
    else:
        raw_obj = extract_json_object_after(html[rev_idx : rev_idx + 50000], 'reviewData":')

    review_data = None
    if raw_obj:
        try:
            review_data = json.loads(raw_obj)
        except Exception as e:
            return {"slug": slug, "url": url, "title": title, "shopify_product_id": shopify_pid, "parse_error": str(e)}

    return {
        "slug": slug,
        "url": url,
        "title": title or slug.replace("-", " ").title(),
        "category": category,
        "price": price,
        "shopify_product_id": shopify_pid,
        "review_data": review_data,
    }


def main():
    print("Fetching sitemap.xml...")
    xml = fetch_text("https://nathabit.in/sitemap.xml")
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    prod_urls = sorted(set(u for u in locs if "/products/" in u))
    print(f"Found {len(prod_urls)} product URLs in sitemap.xml")

    results = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = {ex.submit(parse_product_page, u): u for u in prod_urls}
        done = 0
        for fut in as_completed(futs):
            done += 1
            res = fut.result()
            results.append(res)
            if done % 50 == 0 or done == len(prod_urls):
                print(f"  Scanned {done}/{len(prod_urls)} pages ({time.time()-t0:.1f}s)")

    valid = [r for r in results if r.get("shopify_product_id") and r.get("review_data")]
    # Deduplicate by shopify_product_id (some URLs may be aliases)
    by_pid = {}
    for r in valid:
        pid = r["shopify_product_id"]
        rd = r["review_data"]
        tr = rd.get("total_reviews") or 0
        if pid not in by_pid or tr > (by_pid[pid]["review_data"].get("total_reviews") or 0):
            by_pid[pid] = r

    unique_products = sorted(
        by_pid.values(),
        key=lambda x: x["review_data"].get("total_reviews") or 0,
        reverse=True,
    )
    print(f"Unique products with reviewData: {len(unique_products)}")
    print("Top 15 by total_reviews:")
    for p in unique_products[:15]:
        rd = p["review_data"]
        print(
            f"  {rd.get('total_reviews', 0):5d} revs | {rd.get('avg_rating', 0):.1f}* | "
            f"1*:{rd.get('one_star', 0):3d} 2*:{rd.get('two_star', 0):3d} | {p['title']} ({p['slug']})"
        )

    out_path = Path(__file__).parent / "catalog_scan.json"
    out_path.write_text(json.dumps(unique_products, indent=2, ensure_ascii=False))
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
