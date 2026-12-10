#!/usr/bin/env python3
"""Build reviews.json from scraped nathabit.in + Amazon.in data. Zero synthetic data."""

import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parent
ROOT = BASE.parent

# Negation / praise exclusions per theme so positive mentions are NEVER counted as complaints
THEME_RULES = {
    "leak_spillage": {
        "match": re.compile(
            r"\b(leak|leaked|leaking|leakage|spill|spilled|spilling|spillage|ooz\w*|seep\w*|dripp\w*)\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(no\s+leak\w*|not\s+leak\w*|without\s+leak\w*|zero\s+leak\w*|leak[\s-]proof|no\s+spill\w*|non[\s-]drip\w*)\b",
            re.I,
        ),
    },
    "smell_off": {
        "match": re.compile(
            r"\b(smell|smells|smelly|odour|odor|stink\w*|foul|rancid|pungent|fragrance|scent|aroma)\b",
            re.I,
        ),
        "negative_required": re.compile(
            r"\b(bad|worst|poor|horrible|terrible|awful|weird|unpleasant|dislike|hate|too\s+strong|very\s+strong|strong\s+smell|pungent|foul|rancid|rotten|stink\w*|chemical|artificial|off|doesn'?t\s+smell\s+(?:good|nice)|didn'?t\s+smell\s+(?:good|nice)|not\s+(?:good|nice|pleasant)|intense|headache|overpowering|irritat\w*|bitter|sour|weird\s+scent|smell\s+is\s+(?:bad|weird|not|too|very|awkward|horrible|awful|off))\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(good\s+smell|nice\s+smell|great\s+smell|amazing\s+smell|love\s+the\s+(?:texture\s+and\s+)?smell|pleasant\s+smell|smells?\s+(?:good|great|nice|amazing|heavenly|fresh|divine|lovely))\b",
            re.I,
        ),
    },
    "expiry_batch": {
        "match": re.compile(
            r"\b(expir\w*|stale|fungus|fungal|mold|mould|spoil\w*|rotten|old\s+batch|bad\s+batch|shelf\s*life|sheld\s*life|old\s+stock|ferment\w*|went\s+bad|throw\s+\d+\s+away|throw\s+away)\b",
            re.I,
        ),
        "exclude": re.compile(r"\b(long\s+shelf\s*life|fresh\s+batch)\b", re.I),
    },
    "texture_consistency": {
        "match": re.compile(
            r"\b(texture|consisten\w*|watery|runny|lumpy|too\s+thick|too\s+dry|very\s+dry|dried\s+up|grainy|gritty|sticky|greasy|very\s+oily|too\s+oily|curdled|separated|clump\w*|hard\s+to\s+apply|not\s+smooth|rough\s+(?:edges|finish|comb|teeth)|thick\s+paste|very\s+thick|very\s+thin|thin\s+consistency|wax\w*)\b",
            re.I,
        ),
        "negative_required": re.compile(
            r"\b(watery|runny|lumpy|too\s+thick|too\s+dry|very\s+dry|dried|grainy|gritty|sticky|greasy|too\s+oily|very\s+oily|curdled|separated|clump\w*|hard\s+to|not\s+smooth|rough|bad|worst|poor|dislike|hate|awkward|heavy|uncomfortable|weird|didn'?t\s+like|not\s+good|messy|difficult|dryness|dries|oily\s+skin|pimples|breakout|acne|itch\w*)\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(non[\s-]sticky|not\s+sticky|non[\s-]greasy|not\s+greasy|not\s+gritty|love\s+the\s+texture|great\s+texture|good\s+texture|soft\s+buttery\s+texture|smooth\s+texture|not\s+a\s+hard\s+waxy|which\s+i\s+prefer)\b",
            re.I,
        ),
    },
    "packaging_damage": {
        "match": re.compile(
            r"\b(packag\w*|broken|cracked|dented|damaged|unsealed|tamper\w*|seal\s+(?:was\s+)?(?:open|broken)|cap\s+(?:broken|loose)|lid\s+(?:broken|loose)|pump\s+(?:not\s+working|broken)|tube\s+(?:damaged|torn)|bottle\s+(?:broken|cracked)|tin\s+(?:dented|damaged)|teeth\s+(?:broken|broke)|tooth\s+(?:broken|broke)|broke\s+in|came\s+broken|received\s+broken|dropper\s+(?:broken|damaged)|broken\s+dropper)\b",
            re.I,
        ),
        "negative_required": re.compile(
            r"\b(broken|cracked|dented|damaged|unsealed|tamper\w*|loose|torn|broke|poor|bad|worst|improve|cheap|flimsy|small\s+packaging|waste|not\s+good|missing|defective|leak\w*|spill\w*|open|hard\s+to\s+open|difficult\s+to\s+open|fragile|sharp|rough|split)\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(good\s+packaging|nice\s+packaging|great\s+packaging|loved\s+the\s+packaging|packaging\s+(?:is|was)\s+(?:good|great|nice|cute|neat|intact|safe)|well\s+packaged|pretty\s+box)\b",
            re.I,
        ),
    },
    "delivery": {
        "match": re.compile(
            r"\b(deliver\w*|shipping|courier|late|delay\w*|dispatch\w*|transit|missing\s+item|wrong\s+product|wrong\s+item|never\s+received|not\s+received|incomplete\s+order|didn'?t\s+receive|not\s+delivered|still\s+waiting)\b",
            re.I,
        ),
        "negative_required": re.compile(
            r"\b(late|delay\w*|slow|missing|wrong|never|not\s+received|not\s+delivered|incomplete|damage\w*|broken|poor|bad|worst|horrible|terrible|waiting|days|weeks|took\s+too\s+long|didn'?t\s+receive|issue|problem)\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(fast\s+delivery|quick\s+delivery|timely\s+delivery|on[\s-]time\s+delivery|delivered\s+on\s+time|prompt\s+delivery|good\s+delivery)\b",
            re.I,
        ),
    },
}

# Product-type tokens to enforce same-category matching on Amazon.in
TYPE_GROUPS = [
    ("shampoo", ["shampoo"]),
    ("nutrimask", ["nutrimask", "hair mask"]),
    ("henna", ["henna"]),
    ("indigo", ["indigo"]),
    ("facewash", ["face wash", "facewash", "tikta"]),
    ("ubtan", ["ubtan", "lepa", "face pack"]),
    ("lip", ["lip butter", "lip balm"]),
    ("undereye", ["netraa", "netraā", "under eye", "undereye"]),
    ("soap", ["soap"]),
    ("comb", ["comb"]),
    ("hair_oil", ["hair oil", "dasabuti", "castor", "stain boost"]),
    ("face_oil", ["mukhalaya", "face oil", "kumkumadi"]),
    ("gel", ["aloe vera", "face gel", "gel moisturiser"]),
    ("malai", ["malai", "face cream", "body cream", "hand cream"]),
    ("powder", ["baby powder", "kusha"]),
    ("gulab", ["gulab jal", "rose water"]),
]


def get_product_types(text: str):
    low = text.lower()
    return {name for name, kws in TYPE_GROUPS if any(k in low for k in kws)}


def tokenize(text: str):
    stop = {
        "nat", "habit", "fresh", "pure", "for", "and", "with", "of", "the", "to", "in",
        "pack", "set", "natural", "all", "men", "women", "hair", "skin", "face",
        "body", "ml", "gm", "g", "x", "100", "200", "ayurvedic", "organic", "hrs", "48hr",
    }
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) >= 3 and w not in stop}


def match_amazon_sku(nh_sku: dict, amazon_items: list):
    nh_title = nh_sku["title"]
    nh_slug = nh_sku["slug"]
    nh_types = get_product_types(nh_title + " " + nh_slug.replace("-", " "))
    nh_tokens = tokenize(nh_title + " " + nh_slug.replace("-", " "))
    is_nh_combo = "&" in nh_title or "combo" in nh_slug or "kit" in nh_title.lower()

    candidates = []
    for am in amazon_items:
        if am.get("rating") is None or not am.get("review_count"):
            continue
        am_types = get_product_types(am["title"])
        # Require at least one matching product type when nh_types is non-empty
        if nh_types and am_types and not (nh_types & am_types):
            continue
        # Don't match a standalone shampoo to a nutrimask or vice versa
        if "shampoo" in nh_types and "shampoo" not in am_types:
            continue
        if "nutrimask" in nh_types and "shampoo" in am_types and "nutrimask" not in am_types:
            continue
        # Don't match a standalone non-comb product to a comb
        if "comb" not in nh_types and "comb" in am_types:
            continue
        # Don't match a comb-only SKU to a henna-only listing
        if nh_types == {"comb"} and "henna" in am_types:
            continue

        am_tokens = tokenize(am["title"])
        overlap = nh_tokens & am_tokens
        if not overlap:
            continue

        recall = len(overlap) / max(1, len(nh_tokens))
        precision = len(overlap) / max(1, len(am_tokens))
        type_overlap = len(nh_types & am_types) / max(1, len(nh_types)) if nh_types else 0.5
        score = 0.55 * recall + 0.20 * precision + 0.25 * type_overlap

        # Prefer flagship ASINs with higher review volume (log-scaled tie-breaker)
        vol_bonus = min(0.18, math.log10(max(1, am["review_count"])) * 0.045)
        score += vol_bonus

        # Penalize matching a combo to a non-combo if an exact match exists
        am_is_combo = any(k in am["title"].lower() for k in ["combo", "duo", " and nat habit ", " & indigo"])
        if is_nh_combo != am_is_combo:
            score -= 0.14

        if score >= 0.48:
            candidates.append((score, am))

    if not candidates:
        return None
    candidates.sort(key=lambda x: (x[0], x[1]["review_count"] or 0), reverse=True)
    best_score, best = candidates[0]
    return {
        "asin": best["asin"],
        "title": best["title"],
        "rating": best["rating"],
        "review_count": best["review_count"],
        "url": best["url"],
        "match_confidence": round(min(best_score, 1.0), 2),
    }


def tag_themes(review: dict):
    # Only tag complaint themes on 1-3 star reviews (never 4-5 star praise)
    if review["rating"] > 3:
        return []
    # Skip Nat Habit's positive multi-select checkbox tags (pipe-delimited praise strings)
    if "|" in (review["body"] or "") and not (review["title"] or "").strip():
        return []
    text = f"{review['title']} {review['body']}".strip()
    if not text:
        return []

    themes = []
    for tid, rule in THEME_RULES.items():
        if not rule["match"].search(text):
            continue
        if rule.get("exclude") and rule["exclude"].search(text):
            continue
        if rule.get("negative_required") and not rule["negative_required"].search(text):
            # For 3-star reviews, require explicit negative cue; for 1-2 star, still require it for generic words like "smell"/"texture"/"packaging"
            continue
        themes.append(tid)
    return themes


def main():
    catalog = json.loads((BASE / "catalog_scan.json").read_text())
    all_revs = json.loads((BASE / "nathabit_all_fetched_reviews.json").read_text())
    amazon_items = json.loads((BASE / "amazon_skus.json").read_text())

    all_revs.sort(key=lambda r: r["created_at"], reverse=True)
    newest_500 = all_revs[:500]
    newest_500_keys = {
        (r["shopify_product_id"], r["author"], r["created_at"], r["rating"], r["body"])
        for r in newest_500
    }
    archive_low = [r for r in all_revs[500:] if r["rating"] <= 3]

    combined = []
    for idx, r in enumerate(newest_500 + archive_low, 1):
        key = (r["shopify_product_id"], r["author"], r["created_at"], r["rating"], r["body"])
        in_n500 = key in newest_500_keys
        themes = tag_themes(r)
        combined.append({
            "id": f"NH-{idx:04d}",
            "sku_slug": r["sku_slug"],
            "sku_title": r["sku_title"],
            "category": r["category"],
            "url": r["url"],
            "rating": r["rating"],
            "title": r["title"],
            "body": r["body"],
            "author": r["author"],
            "date": r["date"],
            "month": r["date"][:7] if len(r["date"]) >= 7 else "",
            "calendar_month": int(r["date"][5:7]) if len(r["date"]) >= 7 and r["date"][5:7].isdigit() else None,
            "source": "nathabit.in",
            "cohort": "newest_500" if in_n500 else "archive_1_3_star",
            "themes": themes,
        })

    top40_skus = []
    for rank, p in enumerate(catalog[:40], 1):
        rd = p["review_data"]
        am = match_amazon_sku(p, amazon_items)
        top40_skus.append({
            "rank": rank,
            "slug": p["slug"],
            "title": p["title"],
            "category": p.get("category") or "Uncategorized",
            "url": p["url"],
            "price_inr": p.get("price"),
            "nathabit_rating": rd.get("avg_rating"),
            "nathabit_review_count": rd.get("total_reviews") or 0,
            "star_counts": {
                "1": rd.get("one_star") or 0,
                "2": rd.get("two_star") or 0,
                "3": rd.get("three_star") or 0,
                "4": rd.get("four_star") or 0,
                "5": rd.get("five_star") or 0,
            },
            "amazon": am,
            "quick_commerce": {
                "blinkit": None,
                "zepto": None,
                "note": "Ratings not publicly displayed on Blinkit/Zepto web storefronts (verified Dec 2026).",
            },
        })

    cat_stars = Counter()
    for p in catalog:
        rd = p["review_data"]
        for k, s in [("one_star", "1"), ("two_star", "2"), ("three_star", "3"), ("four_star", "4"), ("five_star", "5")]:
            cat_stars[s] += rd.get(k) or 0

    output = {
        "metadata": {
            "brand": "Nat Habit",
            "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sources": {
                "nathabit_in": {
                    "products_scanned": len(catalog),
                    "total_catalog_reviews": sum(cat_stars.values()),
                    "catalog_star_counts": dict(cat_stars),
                    "newest_written_count": len(newest_500),
                    "newest_date_range": [newest_500[-1]["date"], newest_500[0]["date"]],
                    "archive_1_3_star_count": len(archive_low),
                    "total_stored_reviews": len(combined),
                },
                "amazon_in": {
                    "skus_collected": len(amazon_items),
                    "top40_matched": sum(1 for s in top40_skus if s["amazon"] is not None),
                },
                "quick_commerce": {
                    "platforms_checked": ["Blinkit", "Zepto"],
                    "public_web_ratings_visible": False,
                    "note": "Checked blinkit.com (Gurugram) and zeptonow.com live; neither displays star ratings or review counts on public web pages.",
                },
            },
            "theme_definitions": [
                {"id": "leak_spillage", "label": "Leak or Spillage"},
                {"id": "smell_off", "label": "Smell Off / Odor"},
                {"id": "expiry_batch", "label": "Expiry, Spoilage or Batch"},
                {"id": "texture_consistency", "label": "Texture or Consistency"},
                {"id": "packaging_damage", "label": "Packaging or Product Damage"},
                {"id": "delivery", "label": "Delivery or Order Issue"},
            ],
        },
        "top_40_skus": top40_skus,
        "reviews": combined,
    }

    out_path = ROOT / "reviews.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False))
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    print("\n=== TOP 40 AMAZON MATCHES (CLEANED) ===")
    matched = [s for s in top40_skus if s["amazon"]]
    print(f"Matched {len(matched)}/40 SKUs")
    for s in top40_skus[:20]:
        am = s["amazon"]
        if am:
            print(f"  {s['rank']:2d}. NH:{s['nathabit_rating']}* ({s['nathabit_review_count']:4d}) | AM:{am['rating']}* ({am['review_count']:5d}) | {s['title'][:34]:34s} <-> {am['title'][:45]}")
        else:
            print(f"  {s['rank']:2d}. NH:{s['nathabit_rating']}* ({s['nathabit_review_count']:4d}) | AM: NONE         | {s['title'][:34]}")

    print("\n=== CLEANED THEME COUNTS & SAMPLE QUOTES ===")
    for td in output["metadata"]["theme_definitions"]:
        tid = td["id"]
        hits_all = [r for r in combined if tid in r["themes"]]
        hits_500 = [r for r in hits_all if r["cohort"] == "newest_500"]
        print(f"  {td['label']:30s}: full={len(hits_all):3d} | newest_500={len(hits_500):2d}")
        for r in hits_all[:2]:
            print(f"     [{r['rating']}* | {r['date']} | {r['sku_title'][:28]}] {(r['title'] + ' ' + r['body']).strip()[:105]}")

    avg_nh = sum(s["nathabit_rating"] for s in matched) / len(matched)
    avg_am = sum(s["amazon"]["rating"] for s in matched) / len(matched)
    print(f"\nMatched top-40 ({len(matched)}): avg nathabit.in={avg_nh:.2f}* vs avg Amazon.in={avg_am:.2f}* (gap={avg_am - avg_nh:+.2f}*)")


if __name__ == "__main__":
    main()
