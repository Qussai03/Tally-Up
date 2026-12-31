from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

CATEGORIES = [
    "groceries",
    "dining",
    "rent",
    "electricity",
    "internet",
    "gas",
    "subscriptions",
    "entertainment",
    "investing",
    "retail",
    "other",
    "credit card payment",
    "travel",
    "transfers",
]

CATEGORIES_FILE = "categories.json"

_ACH_TRAILER = re.compile(r"\b(PPD|WEB) ID:.*$")
_DATE_AND_AFTER = re.compile(r"\s\d{2}/\d{2}.*$")
_APPLE_PAY_MARKER = re.compile(r"^APLPAY ")
_PROCESSOR_PREFIX = re.compile(r"^(SQ \*|TST\*\s?|CTLP\*|SP \*?|PY \*|GDP[*=]|UEP\*|PAR\*|MED\*|WL \*)")
_ID_MARKER = re.compile(r"[#*^]")
_PHONE = re.compile(r"\b\d{3}-?\d{3}-?\d{4}\b")
_TOKEN_WITH_4_DIGITS = re.compile(r"\s\S*\d{4,}")
_STATE_CODE = re.compile(r"\s+[A-Z]{2}$")
_TRAILING_PUNCTUATION = re.compile(r"[^A-Z0-9]+$")


def _is_id_token(tok: str) -> bool:
    # Short mixed tokens like "5TH" or "42ND" are part of names, not ids.
    if tok.isdigit():
        return True
    has_digit = any(c.isdigit() for c in tok)
    has_alpha = any(c.isalpha() for c in tok)
    return has_digit and has_alpha and len(tok) >= 5


def normalize(description: str) -> str:
    s = re.sub(r"\s+", " ", description.upper()).strip()
    s = _ACH_TRAILER.sub("", s)
    s = _DATE_AND_AFTER.sub("", s)
    s = _APPLE_PAY_MARKER.sub("", s)
    s = _PROCESSOR_PREFIX.sub("", s)
    s = _ID_MARKER.split(s)[0]
    s = _PHONE.sub(" ", s)
    s = _TOKEN_WITH_4_DIGITS.split(s)[0]
    s = s.replace("'", "")
    words = s.split()
    s = " ".join(words[:1] + [w for w in words[1:] if not _is_id_token(w)])
    s = _STATE_CODE.sub("", s)
    return _TRAILING_PUNCTUATION.sub("", s).strip()


def _at_boundary(key: str, n: int) -> bool:
    return n == len(key) or not key[n].isalnum()


def resolve(key: str, mapping: dict[str, str]) -> str | None:
    best = None
    for saved in mapping:
        if key.startswith(saved) and _at_boundary(key, len(saved)):
            if best is None or len(saved) > len(best):
                best = saved
    return best


def _common_prefix(a: str, b: str) -> str:
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    while n > 0 and not (_at_boundary(a, n) and _at_boundary(b, n)):
        n -= 1
    return _TRAILING_PUNCTUATION.sub("", a[:n])


def suggest(key: str, mapping: dict[str, str]) -> tuple[str, str] | None:
    best = None
    for saved in mapping:
        shared = _common_prefix(key, saved)
        if sum(c.isalnum() for c in shared) >= 4 and (best is None or len(shared) > len(best[1])):
            best = (saved, shared)
    if best is None:
        return None
    shared = best[1]
    shared_is_a_city = any(saved.endswith(f" {shared}") for saved in mapping)
    categories_under_shared = {
        category for saved, category in mapping.items()
        if saved.startswith(shared) and _at_boundary(saved, len(shared))
    }
    if shared_is_a_city or len(categories_under_shared) > 1:
        return None
    return best


def prune(mapping: dict[str, str]) -> dict[str, str]:
    out = dict(mapping)
    for key in sorted(mapping, key=len, reverse=True):
        rest = {k: v for k, v in out.items() if k != key}
        cover = resolve(key, rest)
        if cover is not None and rest[cover] == out[key]:
            del out[key]
    return out


def load_categories(path: str = CATEGORIES_FILE) -> dict[str, str]:
    p = Path(path)
    if not p.exists():
        return {}
    with p.open() as f:
        return json.load(f)


def save_categories(mapping: dict[str, str], path: str = CATEGORIES_FILE) -> None:
    with Path(path).open("w") as f:
        json.dump(dict(sorted(mapping.items())), f, indent=2)
        f.write("\n")


def add_merchant_keys(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["merchant"] = df["description"].map(normalize)
    return df


def pending_merchants(
    df: pd.DataFrame, mapping: dict[str, str]
) -> list[dict[str, object]]:
    if df.empty:
        return []
    keyed = df if "merchant" in df.columns else add_merchant_keys(df)
    out: list[dict[str, object]] = []
    for key, group in keyed.groupby("merchant", sort=False):
        if resolve(key, mapping) is not None:
            continue
        match = suggest(key, mapping)
        out.append(
            {
                "key": key,
                "example": group["description"].iloc[0],
                "count": len(group),
                "suggestion": (
                    {"saved_key": match[0], "prefix": match[1], "category": mapping[match[0]]}
                    if match
                    else None
                ),
            }
        )
    return sorted(out, key=lambda e: (-e["count"], e["key"]))


def apply_tag(
    mapping: dict[str, str],
    key: str,
    category: str,
    merge_prefix: str | None = None,
) -> dict[str, str]:
    if category not in CATEGORIES:
        raise ValueError(f"Unknown category '{category}'. Expected one of {CATEGORIES}.")
    out = dict(mapping)
    if merge_prefix:
        out[merge_prefix] = category
        return prune(out)
    out[key] = category
    return out


def clear_tag(mapping: dict[str, str], merchant: str) -> tuple[dict[str, str], str | None]:
    key = resolve(normalize(merchant), mapping)
    if key is None:
        return mapping, None
    out = dict(mapping)
    del out[key]
    return out, key


def apply_categories(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    out = df if "merchant" in df.columns else add_merchant_keys(df)
    out = out.copy()
    out["category"] = [
        mapping[k] if (k := resolve(m, mapping)) is not None else None
        for m in out["merchant"]
    ]
    return out


def _prompt_for_category(
    key: str, raw_example: str, count: int, hint: tuple[str, str, str] | None
) -> str | None:
    print()
    print(f"  New merchant: {key}")
    print(f"    e.g. \"{raw_example}\"")
    print(f"    ({count} transaction{'s' if count != 1 else ''} in this data share this merchant)")
    if hint:
        similar, prefix, cat = hint
        print(f"    Looks like {similar} ({cat}).")
        print(f"    [Enter] same merchant: tag {cat} and remember \"{prefix}\" for all {prefix}… merchants")
    options = "  ".join(f"[{i + 1}] {c}" for i, c in enumerate(CATEGORIES))
    while True:
        choice = input(f"    Category?  {options}\n    > ").strip().lower()
        if hint and choice == "":
            return None
        if choice in CATEGORIES:
            return choice
        if choice.isdigit() and 1 <= int(choice) <= len(CATEGORIES):
            return CATEGORIES[int(choice) - 1]
        print("    Please enter a number or category name from the list.")


def categorize(
    df: pd.DataFrame,
    path: str = CATEGORIES_FILE,
    retag: str | None = None,
) -> tuple[pd.DataFrame, dict[str, int]]:
    mapping = load_categories(path)
    df = add_merchant_keys(df)

    if retag:
        mapping, cleared = clear_tag(mapping, retag)
        if cleared is not None:
            save_categories(mapping, path)
            print(f"Cleared saved category for '{cleared}' — you'll be asked again.")
        else:
            print(f"No saved category for '{normalize(retag)}'.")

    stats = {"auto": 0, "new": 0}
    total = len(df)

    while (todo := pending_merchants(df, mapping)):
        entry = todo[0]
        hint = None
        if entry["suggestion"]:
            s = entry["suggestion"]
            hint = (s["saved_key"], s["prefix"], s["category"])
        category = _prompt_for_category(
            entry["key"], entry["example"], entry["count"], hint
        )
        merge_prefix = None
        if category is None:
            merge_prefix, category = hint[1], hint[2]
        mapping = apply_tag(mapping, entry["key"], category, merge_prefix)
        save_categories(mapping, path)
        stats["new"] += entry["count"]

    stats["auto"] = total - stats["new"]
    df = apply_categories(df, mapping)
    return df, stats
