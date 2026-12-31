from __future__ import annotations

import warnings
from pathlib import Path

import pandas as pd

COLUMN_ALIASES = {
    "date": ["posting date", "trans. date", "transaction date", "post date", "date"],
    "description": ["description", "merchant", "payee"],
    "amount": ["amount"],
    "debit": ["debit"],
    "credit": ["credit"],
    "balance": ["balance", "running balance"],
}


def find_csv_files(directory: str) -> list[Path]:
    root = Path(directory)
    if not root.exists():
        raise FileNotFoundError(f"Statements folder not found: {root}")
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() == ".csv")
    return files


def _find_column(columns: list[str], aliases: list[str]) -> str | None:
    lowered = {c.lower().strip(): c for c in columns}
    for alias in aliases:
        if alias in lowered:
            return lowered[alias]
    return None


def _parse_dates(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, format="%m/%d/%Y", errors="coerce")
    if parsed.isna().all():
        parsed = pd.to_datetime(series, errors="coerce")
    return parsed


# (account, sign that makes money out negative, is a credit card, headers that identify it)
_FORMATS = [
    ("Chase", 1, False, ("posting date",)),
    ("Capital One", 1, True, ("card no.",)),
    ("Discover", -1, True, ("trans. date",)),
    ("American Express", -1, True, ("card member", "appears on your statement as", "extended details")),
]

SUPPORTED_ACCOUNTS = {account: is_card for account, _sign, is_card, _sig in _FORMATS}

# For exports whose header doesn't name the bank, such as Amex's minimal Date/Description/Amount.
_FOLDER_HINTS = {
    "amex": ("American Express", -1, True),
    "american express": ("American Express", -1, True),
    "chase": ("Chase", 1, False),
}


def _detect_format(columns: list[str], path: Path) -> tuple[str, int, bool]:
    lowered = {c.lower().strip() for c in columns}
    for account, sign, is_card, signature in _FORMATS:
        if lowered.intersection(signature):
            return account, sign, is_card
    hinted = _FOLDER_HINTS.get(path.parent.name.strip().lower())
    if hinted:
        return hinted
    return path.parent.name or "Unknown", 1, False


def detect_account(path: Path) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.ParserWarning)
        header = pd.read_csv(path, dtype=str, nrows=0, index_col=False)
    lowered = {c.lower().strip() for c in header.columns}
    for account, _sign, _is_card, signature in _FORMATS:
        if lowered.intersection(signature):
            return account
    return "Unsorted"


def _load_one(path: Path) -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.ParserWarning)
        # Chase rows carry one more field than the header; without index_col=False every column shifts left.
        raw = pd.read_csv(path, dtype=str, keep_default_na=False, index_col=False)
    cols = list(raw.columns)

    date_col = _find_column(cols, COLUMN_ALIASES["date"])
    desc_col = _find_column(cols, COLUMN_ALIASES["description"])
    amount_col = _find_column(cols, COLUMN_ALIASES["amount"])
    debit_col = _find_column(cols, COLUMN_ALIASES["debit"])
    credit_col = _find_column(cols, COLUMN_ALIASES["credit"])
    balance_col = _find_column(cols, COLUMN_ALIASES["balance"])
    split_amount = amount_col is None and debit_col is not None and credit_col is not None

    missing = [
        name
        for name, col in [("date", date_col), ("description", desc_col), ("amount", amount_col)]
        if col is None and not (name == "amount" and split_amount)
    ]
    if missing:
        raise ValueError(
            f"{path.name}: could not find column(s) for {missing}. "
            f"Found headers: {cols}"
        )

    account, sign, is_card = _detect_format(cols, path)

    out = pd.DataFrame()
    out["date"] = _parse_dates(raw[date_col])
    out["description"] = raw[desc_col].str.strip()
    if account == "American Express":
        # 20 characters of name, 20 of city, then the state; a long name runs into the city.
        out["description"] = out["description"].str.replace(
            r"^(.{20})(?=.{20}[A-Z]{2}$)", r"\1 ", regex=True
        )
    if split_amount:
        debit = pd.to_numeric(raw[debit_col], errors="coerce")
        credit = pd.to_numeric(raw[credit_col], errors="coerce")
        out["amount"] = credit.sub(debit, fill_value=0)
    else:
        out["amount"] = pd.to_numeric(raw[amount_col], errors="coerce") * sign
    out["balance"] = raw[balance_col].str.strip() if balance_col else ""
    out["source_file"] = path.name
    out["account"] = account
    out["is_card"] = is_card
    type_col = _find_column(cols, ["type"])
    debit_card = raw[type_col].str.strip().str.upper() == "DEBIT_CARD" if type_col else False
    out["on_card"] = is_card | debit_card

    bad = out["date"].isna() | out["amount"].isna()
    if bad.any():
        out = out[~bad]
    return out


def _rename_to_standard(path: Path, frame: pd.DataFrame) -> Path:
    if frame.empty:
        return path
    account = frame["account"].iloc[0]
    first, last = frame["date"].min().normalize(), frame["date"].max().normalize()
    week_start = first - pd.Timedelta(days=first.dayofweek)
    week_end = last + pd.Timedelta(days=6 - last.dayofweek)
    standard = f"{account}_{week_start.date()}_{week_end.date()}"
    target = path.with_name(f"{standard}.csv")
    n = 1
    while True:
        if target == path:
            return path
        if not target.exists():
            break
        target = path.with_name(f"{standard}_{n}.csv")
        n += 1
    path.rename(target)
    print(f"Renamed {path.name} -> {target.name}")
    return target


def load_transactions(directory: str) -> tuple[pd.DataFrame, int]:
    files = find_csv_files(directory)
    if not files:
        return pd.DataFrame(
            columns=[
                "date", "description", "amount", "balance",
                "source_file", "account", "is_card", "on_card", "is_outflow",
            ]
        ), 0

    frames = []
    for path in files:
        frame = _load_one(path)
        renamed = _rename_to_standard(path, frame)
        frame["source_file"] = renamed.name
        frames.append(frame)
    merged = pd.concat(frames, ignore_index=True)

    # Overlapping downloads collapse, but two identical purchases in one file both survive.
    fingerprint = ["date", "description", "amount", "balance"]
    merged["_repeat_in_file"] = merged.groupby(fingerprint + ["source_file"]).cumcount()
    merged = (
        merged.drop_duplicates(subset=fingerprint + ["_repeat_in_file"])
        .drop(columns="_repeat_in_file")
        .reset_index(drop=True)
    )

    merged["is_outflow"] = merged["amount"] < 0
    merged = merged.sort_values("date").reset_index(drop=True)
    return merged, len(files)
