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
            r"\b(texture|consisten\w*|watery|runny|lumpy|too\s+thick|too\s+dry|dried\s+up|grainy|gritty|sticky|greasy|very\s+oily|too\s+oily|curdled|separated|clump\w*|hard\s+to\s+apply|not\s+smooth|rough\s+(?:edges|finish|comb|teeth)|thick\s+paste|very\s+thick|very\s+thin|thin\s+consistency|paste\s+like)\b",
            re.I,
        ),
        "negative_required": re.compile(
            r"\b(watery|runny|lumpy|too\s+thick|too\s+dry|dried|grainy|gritty|sticky|greasy|too\s+oily|very\s+oily|curdled|separated|clump\w*|hard\s+to|not\s+smooth|rough|bad|worst|poor|dislike|hate|awkward|heavy|uncomfortable|weird|didn'?t\s+like|not\s+good|messy|difficult|oily\s+skin|pimples|breakout|acne|itch\w*|thin|paste)\b",
            re.I,
        ),
        "exclude": re.compile(
            r"\b(non[\s-]sticky|not\s+sticky|non[\s-]greasy|not\s+greasy|not\s+gritty|love\s+the\s+texture|great\s+texture|good\s+texture|soft\s+buttery\s+texture|smooth\s+texture|not\s+a\s+hard\s+waxy|which\s+i\s+prefer|feel\s+much\s+softer)\b",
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

VARIANT_ANCHORS = [
    "hibiscus", "tri-leaf", "trileaf", "neem", "bhringraj", "turmeric", "rosehip",
    "beetroot", "sandalwood", "chandan", "orange", "kiwi", "moringa", "lemon",
    "rose", "indigo", "flax", "walnut", "patchouli", "manjistha", "saffron",
    "tuberose", "castor", "gulab", "aloe", "pigment", "pigmentation", "night",
    "cocoa", "fig", "sweet", "delicate", "anti-dandruff", "anti-hairfall", "men",
]

EXACT_ASIN_OVERRIDES = {
    "hibiscus-navdha-shampoo": "B0D6WGTFQX",
    "pure-netraa": "B09TB4K37Y",
}

NO_EXACT_AMAZON_MATCH = {
    "dual-tooth-comb-henna-paste",
    "wide-tooth-comb-henna-paste",
    "multi-nut-shea-omega-3-malai",
    "all-day-malai-pigmentation",
    "pure-cold-pressed-castor-oil",
    "pure-saffron-tuberose-mukhalaya",
    "neem-bhringraj-nutrimask",
}


def fix_mojibake(text: str) -> str:
    if not text:
        return ""
    if "â€" in text or "Ã" in text:
        try:
            text = text.encode("latin-1").decode("utf-8")
        except Exception:
            replacements = {
                "â€™": "’", "â€˜": "‘", "â€œ": "“", "â€\x9d": "”", "â€\"": "—",
                "â€“": "–", "â€”": "—", "â€¦": "…", "Â ": " ", "Â": "",
            }
            for k, v in replacements.items():
                text = text.replace(k, v)
    return text.strip()


def build_preset_chip_set(all_revs: list) -> set:
    """Extract Nat Habit's multi-select survey chip phrases from pipe-delimited rows."""
    chips = set()
    for r in all_revs:
        body = fix_mojibake(r.get("body") or "")
        title = fix_mojibake(r.get("title") or "")
        if "|" in body and not title:
            for part in body.split("|"):
                p = part.strip().lower()
                # Treat all multi-word survey templates (>= 2 words) from pipe-delimited rows as preset chips
                if len(p.split()) >= 2:
                    chips.add(p)
    # Also include known single-chip NPS/survey prompts
    chips.update({
        "need more convincing before i can recommend to a friend",
        "your awesome products- they're my go-to!",
        "your products- i like them!",
    })
    return chips


def is_preset_chip_review(title: str, body: str, chip_set: set = None) -> bool:
    """Detect Nat Habit's multi-select or single-select preset survey chips (no title)."""
    if (title or "").strip():
        return False
    b = (body or "").strip()
    if not b:
        return False
    if "|" in b:
        return True
    if chip_set and b.lower() in chip_set:
        return True
    return False


def has_meaningful_text(title: str, body: str) -> bool:
    txt = re.sub(r"[\s\W_]+", "", (title or "") + (body or ""))
    return len(txt) >= 2


def is_comb_only_sku(title: str, slug: str) -> bool:
    low = (title + " " + slug).lower()
    if "comb" not in low:
        return False
    formulation_words = ["henna", "nutrimask", "oil", "dasabuti", "shampoo", "paste", "malai", "ubtan", "gel"]
    return not any(w in low for w in formulation_words)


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
    nh_slug = nh_sku["slug"]
    if nh_slug in NO_EXACT_AMAZON_MATCH:
        return None
    if nh_slug in EXACT_ASIN_OVERRIDES:
        target = EXACT_ASIN_OVERRIDES[nh_slug]
        for am in amazon_items:
            if am["asin"] == target:
                return {
                    "asin": am["asin"],
                    "title": am["title"],
                    "rating": am["rating"],
                    "review_count": am["review_count"],
                    "url": am["url"],
                    "match_confidence": 1.0,
                }

    nh_title = nh_sku["title"]
    nh_low = (nh_title + " " + nh_slug.replace("-", " ")).lower()
    nh_types = get_product_types(nh_low)
    nh_tokens = tokenize(nh_low)
    nh_variants = {v for v in VARIANT_ANCHORS if v in nh_low}
    is_nh_combo = "&" in nh_title or "combo" in nh_slug or "kit" in nh_title.lower()

    candidates = []
    for am in amazon_items:
        if am.get("rating") is None or (am.get("review_count") or 0) < 15:
            continue
        am_low = am["title"].lower()
        am_types = get_product_types(am_low)
        am_is_combo = any(k in am_low for k in ["combo", "duo", " and nat habit ", " & indigo", "kit"])
        if is_nh_combo != am_is_combo:
            continue

        if nh_types and am_types and not (nh_types & am_types):
            continue
        if "shampoo" in nh_types and "shampoo" not in am_types:
            continue
        if "shampoo" not in nh_types and "shampoo" in am_types:
            continue
        if "nutrimask" in nh_types and ("nutrimask" not in am_types or "shampoo" in am_types):
            continue
        if "comb" in nh_types and "comb" not in am_types:
            continue
        if "comb" not in nh_types and "comb" in am_types:
            continue
        if "henna" in nh_types and "henna" not in am_types:
            continue
        if "hair_oil" in nh_types and "hair_oil" not in am_types:
            continue
        if "face_oil" in nh_types and "face_oil" not in am_types:
            continue

        am_variants = {v for v in VARIANT_ANCHORS if v in am_low}
        if nh_variants and not (nh_variants & am_variants):
            continue
        if ("baby" in nh_low) != ("baby" in am_low):
            continue
        if ("kit" in nh_low or "pocket" in nh_low) and ("kit" not in am_low and "pocket" not in am_low):
            continue
        if "body" in nh_low and "face cream" in am_low:
            continue

        am_tokens = tokenize(am_low)
        overlap = nh_tokens & am_tokens
        if len(overlap) < 2 and not (nh_types == {"undereye"} and "undereye" in am_types):
            continue

        recall = len(overlap) / max(1, len(nh_tokens))
        precision = len(overlap) / max(1, len(am_tokens))
        type_overlap = len(nh_types & am_types) / max(1, len(nh_types | am_types)) if nh_types else 0.5
        score = 0.50 * recall + 0.20 * precision + 0.30 * type_overlap
        vol_bonus = min(0.15, math.log10(max(1, am["review_count"])) * 0.038)
        score += vol_bonus

        if score >= 0.56:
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
    if review["rating"] > 3:
        return []
    if is_preset_chip_review(review["title"], review["body"]):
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
            continue
        themes.append(tid)
    return themes


def main():
    catalog = json.loads((BASE / "catalog_scan.json").read_text())
    all_revs = json.loads((BASE / "nathabit_all_fetched_reviews.json").read_text())
    amazon_items = json.loads((BASE / "amazon_skus.json").read_text())

    sku_rank = {p["slug"]: idx for idx, p in enumerate(catalog)}
    chip_set = build_preset_chip_set(all_revs)

    # Step 1: Clean mojibake, drop blank rows AND all preset survey chip rows (both multi-chip and single-chip)
    # consistently across BOTH corpora so every stored review is genuine written prose.
    dedup_map = {}
    blank_removed = 0
    preset_chips_excluded = 0
    for r in all_revs:
        title = fix_mojibake(r.get("title") or "")
        body = fix_mojibake(r.get("body") or "")
        if not has_meaningful_text(title, body):
            blank_removed += 1
            continue
        if is_preset_chip_review(title, body, chip_set):
            preset_chips_excluded += 1
            continue
        author = fix_mojibake(r.get("author") or "Anonymous") or "Anonymous"
        r_clean = {**r, "title": title, "body": body, "author": author}
        norm_text = re.sub(r"\s+", " ", (title + " " + body).lower()).strip()
        synd_key = (author.lower(), r["date"], int(r["rating"]), norm_text)
        is_combo = "&" in r["sku_title"] or "combo" in r["sku_slug"]
        priority = (1 if is_combo else 0, sku_rank.get(r["sku_slug"], 9999))
        if synd_key not in dedup_map or priority < dedup_map[synd_key][0]:
            dedup_map[synd_key] = (priority, r_clean)

    unique_revs = [v[1] for v in dedup_map.values()]
    syndicated_removed = len(all_revs) - blank_removed - preset_chips_excluded - len(unique_revs)
    unique_revs.sort(key=lambda r: r["created_at"], reverse=True)

    # Corpus 1: Exact 500 newest genuine written prose reviews
    newest_500 = unique_revs[:500]
    newest_500_ids = {id(r) for r in newest_500}

    # Corpus 2: Strictly disjoint earlier 1-3★ written prose complaints (deduplicated by exact prose text)
    raw_earlier_low = [r for r in unique_revs[500:] if r["rating"] <= 3]
    archive_text_dedup = {}
    for r in raw_earlier_low:
        norm_text = re.sub(r"\s+", " ", (r["title"] + " " + r["body"]).lower()).strip()
        is_combo = "&" in r["sku_title"] or "combo" in r["sku_slug"]
        priority = (-int(r["date"].replace("-", "") or "0"), 1 if is_combo else 0, sku_rank.get(r["sku_slug"], 9999))
        if norm_text not in archive_text_dedup or priority < archive_text_dedup[norm_text][0]:
            archive_text_dedup[norm_text] = (priority, r)

    archive_low = sorted([v[1] for v in archive_text_dedup.values()], key=lambda r: r["created_at"], reverse=True)
    repeated_archive_texts_removed = len(raw_earlier_low) - len(archive_low)

    combined = []
    for idx, r in enumerate(newest_500 + archive_low, 1):
        in_n500 = id(r) in newest_500_ids
        themes = tag_themes(r)
        comb_only = is_comb_only_sku(r["sku_title"], r["sku_slug"])
        combined.append({
            "id": f"NH-{idx:04d}",
            "sku_slug": r["sku_slug"],
            "sku_title": r["sku_title"],
            "category": r["category"],
            "is_comb_only": comb_only,
            "is_preset_chip": False,
            "url": r["url"],
            "rating": r["rating"],
            "title": r["title"],
            "body": r["body"],
            "author": r["author"],
            "date": r["date"],
            "month": r["date"][:7] if len(r["date"]) >= 7 else "",
            "calendar_month": int(r["date"][5:7]) if len(r["date"]) >= 7 and r["date"][5:7].isdigit() else None,
            "source": "nathabit.in",
            "cohort": "newest_500" if in_n500 else "complaint_archive",
            "themes": themes,
        })

    # Compute exact site-wide weighted rating from all 390 catalog star counts
    cat_stars = Counter()
    for p in catalog:
        rd = p["review_data"]
        for k, s in [("one_star", "1"), ("two_star", "2"), ("three_star", "3"), ("four_star", "4"), ("five_star", "5")]:
            cat_stars[s] += rd.get(k) or 0
    total_cat_ratings = sum(cat_stars.values())
    site_weighted_avg = (
        sum(int(star) * cnt for star, cnt in cat_stars.items()) / total_cat_ratings
        if total_cat_ratings else 0.0
    )

    # Exact most recent 1-star date computed strictly from shipped reviews in reviews.json
    one_star_dates = sorted([r["date"] for r in combined if r["rating"] == 1 and r["date"]], reverse=True)
    most_recent_1star = one_star_dates[0] if one_star_dates else ""

    distinct_skus_archive = len({r["sku_slug"] for r in combined if r["cohort"] == "complaint_archive"})
    distinct_skus_newest = len({r["sku_slug"] for r in combined if r["cohort"] == "newest_500"})

    top40_skus = []
    for rank, p in enumerate(catalog[:40], 1):
        rd = p["review_data"]
        am = match_amazon_sku(p, amazon_items)
        top40_skus.append({
            "rank": rank,
            "slug": p["slug"],
            "title": p["title"],
            "category": p.get("category") or "Uncategorized",
            "is_comb_only": is_comb_only_sku(p["title"], p["slug"]),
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

    output = {
        "metadata": {
            "brand": "Nat Habit",
            "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "sources": {
                "nathabit_in": {
                    "products_scanned": len(catalog),
                    "total_catalog_reviews": total_cat_ratings,
                    "site_weighted_avg_rating": round(site_weighted_avg, 2),
                    "catalog_star_counts": dict(cat_stars),
                    "most_recent_one_star_date": most_recent_1star,
                    "newest_written_count": len(newest_500),
                    "newest_distinct_skus": distinct_skus_newest,
                    "newest_date_range": [newest_500[-1]["date"], newest_500[0]["date"]],
                    "complaint_archive_count": len(archive_low),
                    "complaint_archive_distinct_skus": distinct_skus_archive,
                    "complaint_archive_date_range": [archive_low[-1]["date"], archive_low[0]["date"]] if archive_low else [],
                    "total_stored_reviews": len(combined),
                    "cleaning_log": {
                        "blank_reviews_removed": blank_removed,
                        "syndicated_duplicates_removed": syndicated_removed,
                        "preset_chips_excluded": preset_chips_excluded,
                        "preset_chip_templates_matched": len(chip_set),
                        "archive_repeated_texts_removed": repeated_archive_texts_removed,
                    },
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
    print(f"Site-wide weighted avg: {site_weighted_avg:.2f}* across {total_cat_ratings:,} catalog ratings")
    print(f"Most recent 1* date: {most_recent_1star}")
    print(f"Disjoint corpora: newest_500={len(newest_500)} ({distinct_skus_newest} SKUs) + complaint_archive={len(archive_low)} ({distinct_skus_archive} SKUs) = {len(combined)} total")
    print("Cleaning log:", output["metadata"]["sources"]["nathabit_in"]["cleaning_log"])

    arch_rows = [r for r in combined if r["cohort"] == "complaint_archive"]
    matched_any = [r for r in arch_rows if r["themes"]]
    arch_12 = [r for r in arch_rows if r["rating"] <= 2]
    matched_12 = [r for r in arch_12 if r["themes"]]
    print(f"Archive theme coverage: {len(matched_any)}/{len(arch_rows)} ({len(matched_any)/len(arch_rows)*100:.1f}%) | 1-2* coverage: {len(matched_12)}/{len(arch_12)} ({len(matched_12)/len(arch_12)*100:.1f}%)")
    for td in output["metadata"]["theme_definitions"]:
        cnt = sum(1 for r in arch_rows if td["id"] in r["themes"])
        print(f"  {td['label']:30s}: {cnt:3d}")


if __name__ == "__main__":
    main()
