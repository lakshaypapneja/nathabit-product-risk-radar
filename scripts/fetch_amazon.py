#!/usr/bin/env python3
"""Collect Nat Habit product ratings and review counts from Amazon.in search pages."""

import html as html_lib
import json
import re
import subprocess
import time
from pathlib import Path


def fetch_page(url: str) -> str:
    cmd = [
        "curl", "-sL", "--compressed",
        "-A", "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "-H", "Accept-Language: en-IN,en;q=0.9",
        url,
    ]
    return subprocess.check_output(cmd, timeout=25).decode("utf-8", errors="ignore")


def parse_amazon_search(page_html: str):
    items = []
    blocks = re.split(r'data-component-type="s-search-result"', page_html)[1:]
    for blk in blocks:
        # Stop at next widget if any
        m_asin = re.search(r'/dp/(B0[A-Z0-9]{8})', blk)
        if not m_asin:
            continue
        asin = m_asin.group(1)

        h2s = [
            html_lib.unescape(re.sub(r"<[^>]+>", " ", h)).strip()
            for h in re.findall(r"<h2[^>]*>(.*?)</h2>", blk, re.S)
        ]
        h2s = [re.sub(r"\s+", " ", h) for h in h2s if h]
        if not h2s:
            continue

        is_nathabit = any("nat habit" in h.lower() for h in h2s[:2])
        if not is_nathabit:
            continue

        # If first h2 is just "Nat Habit", second h2 is product title
        if h2s[0].lower().strip() == "nat habit" and len(h2s) > 1:
            title = h2s[1]
        else:
            title = h2s[0]

        if "e-gift card" in title.lower():
            continue

        rating = None
        m_rat = re.search(r'(\d\.\d)\s+out of 5 stars', blk)
        if m_rat:
            rating = float(m_rat.group(1))

        review_count = None
        m_cnt = re.search(r'aria-label="([\d,]+)\s+ratings?"', blk)
        if m_cnt:
            review_count = int(m_cnt.group(1).replace(",", ""))
        else:
            m_cnt2 = re.search(r's-underline-text[^>]*>\s*\(?([\d,.]+[KkMm]?)\)?\s*<', blk)
            if m_cnt2:
                raw = m_cnt2.group(1).replace(",", "")
                if raw.lower().endswith("k"):
                    review_count = int(float(raw[:-1]) * 1000)
                elif raw.isdigit():
                    review_count = int(raw)

        items.append({
            "asin": asin,
            "title": title,
            "rating": rating,
            "review_count": review_count,
            "url": f"https://www.amazon.in/dp/{asin}",
        })
    return items


def main():
    queries = [
        "https://www.amazon.in/s?k=Nat+Habit&page=1",
        "https://www.amazon.in/s?k=Nat+Habit&page=2",
        "https://www.amazon.in/s?k=Nat+Habit&page=3",
        "https://www.amazon.in/s?k=Nat+Habit&page=4",
        "https://www.amazon.in/s?k=Nat+Habit+hair+oil+henna+nutrimask&page=1",
        "https://www.amazon.in/s?k=Nat+Habit+face+malai+ubtan+gel+soap&page=1",
        "https://www.amazon.in/s?k=Nat+Habit+neem+comb+lip+butter+serum&page=1",
        "https://www.amazon.in/s?k=Nat+Habit+shampoo+indigo+castor+gulab+jal&page=1",
    ]
    by_asin = {}
    for q in queries:
        try:
            page_html = fetch_page(q)
            found = parse_amazon_search(page_html)
            print(f"Fetched {q} -> {len(found)} Nat Habit items")
            for it in found:
                if it["asin"] not in by_asin or (it["review_count"] or 0) > (by_asin[it["asin"]]["review_count"] or 0):
                    by_asin[it["asin"]] = it
            time.sleep(0.8)
        except Exception as e:
            print(f"Error on {q}: {e}")

    items = sorted(by_asin.values(), key=lambda x: x["review_count"] or 0, reverse=True)
    print(f"\nTotal unique Nat Habit Amazon.in SKUs: {len(items)}")
    for i, it in enumerate(items[:45], 1):
        print(f"  {i:2d}. {str(it['review_count'] or 0):>6s} | {str(it['rating'] or '-'):>4s}* | {it['asin']} | {it['title'][:80]}")

    out_path = Path(__file__).parent / "amazon_skus.json"
    out_path.write_text(json.dumps(items, indent=2, ensure_ascii=False))
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
