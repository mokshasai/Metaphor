"""Google Forms energy-drink survey -> clean data, agent profiles and holdout labels.

Design goals:
- Fail fast on a changed form schema instead of silently mis-mapping answers.
- Keep ambiguous measurements missing and flag them for manual inspection.
- Keep price-shock evaluation answers OUT of the model-facing profiles.
- Preserve the original workbook separately. No automatic external API calls.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

FIELDS = [
    "timestamp", "budget", "frequency", "activities", "motivation", "skip_reason",
    "brands", "favorites", "likes", "sugar_preference", "unavailable_alternative",
    "purchase_location", "typical_price", "max_price", "price_increase_25",
    "discount_behavior",
]
MISSING = {"", "n/a", "na", "none", "not applicable", "idk", "unknown", "-"}
WORDS = {
    "one": 1, "once": 1, "two": 2, "twice": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def tidy(value) -> str:
    """Normalize whitespace while preserving the respondent's actual words."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return re.sub(r"\s+", " ", str(value)).strip()


def missing(value) -> bool:
    return tidy(value).lower() in MISSING


def source_rows(input_path: Path) -> list[tuple[int, list[str]]]:
    """Return nonblank rows with original sheet row number.

    openpyxl's declared worksheet dimensions can be incomplete, so dimensions
    are reset before streaming all rows in read-only mode.
    """
    if input_path.suffix.lower() == ".csv":
        with input_path.open(encoding="utf-8-sig", newline="") as fp:
            rows = list(csv.reader(fp))
    elif input_path.suffix.lower() == ".xlsx":
        workbook = load_workbook(input_path, read_only=True, data_only=True)
        try:
            sheet = workbook.active
            sheet.reset_dimensions()
            rows = list(sheet.iter_rows(values_only=True))
        finally:
            workbook.close()
    else:
        raise ValueError("Input must be .xlsx or .csv")

    if not rows:
        raise ValueError("Input is empty")
    header = [tidy(v) for v in rows[0]]
    if (
        len(header) != 16
        or not header[1].lower().startswith("how would you describe your discretionary spending")
        or "25%" not in header[14]
    ):
        raise ValueError(
            "Unexpected Google Form schema. Check column names/order; "
            "refusing to silently mis-map columns."
        )
    result=[]
    for row_number,row in enumerate(rows[1:],start=2):
        if len(row)>len(header):
            raise ValueError(f"Unexpected extra columns in input row {row_number}")
        # Spreadsheet/CSV tools may trim trailing blank optional-answer cells.
        padded=list(row)+[None]*(len(header)-len(row))
        if any(not missing(v) for v in padded):
            result.append((row_number,[tidy(v) for v in padded]))
    return result


def budget(value) -> str | None:
    normalized = tidy(value).lower().strip(" .")
    valid = {"very limited", "limited", "moderate", "comfortable", "very comfortable"}
    return normalized if normalized in valid else None


def frequency(value) -> tuple[float | None, str | None]:
    """Return drinks per week only when one count and one time unit are clear."""
    text = tidy(value).lower()
    if missing(text):
        return None, None
    for word, num in WORDS.items():
        text = re.sub(r"\b" + word + r"\b", str(num), text)
    if re.search(r"\b(almost daily|most days)\b", text):
        return None, "approximate_daily"
    if re.search(r"\b(daily|every day|each day|per day|a day)\b", text) and not re.search(r"\d", text):
        return 7.0, None
    if re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to|or)\s*(\d+(?:\.\d+)?)", text):
        return None, "range_not_converted"
    numbers = re.findall(r"(?<!\w)\d+(?:\.\d+)?(?!\w)", text)
    if len(numbers) != 1:
        return None, "unclear_frequency"
    n = float(numbers[0])
    unit = None
    if re.search(r"\b(day|daily|each day)\b", text):
        unit = "day"
    elif re.search(r"\b(week|weekly)\b", text):
        unit = "week"
    elif re.search(r"\b(month|monthly)\b", text):
        unit = "month"
    elif re.search(r"\b(year|yearly)\b", text):
        unit = "year"
    if not unit:
        return None, "no_time_unit"
    weekly = n * {"day": 7, "week": 1, "month": 12 / 52, "year": 1 / 52}[unit]
    if weekly > 50:
        return None, "implausible_frequency"
    return round(weekly, 3), None


def sugar(value) -> str | None:
    text = tidy(value).lower()
    if missing(text):
        return None
    if re.search(r"\b(both|either|no preference|doesn.t matter|idc)\b", text):
        return "both_or_no_preference"
    if re.search(r"sugar[ -]?free|sugarfree|zero sugar", text):
        if re.search(r"\b(regular|sometimes|exception|occasionally)\b", text):
            return "mixed_or_conditional"
        return "sugar_free"
    if re.search(r"\bregular\b", text):
        return "regular"
    return None


def price(value) -> tuple[float | None, str | None, str]:
    """Parse a clear USD single-serving price.

    Ranges, currencies other than USD, packs and multibuys are not guessed.
    """
    text = tidy(value).lower().replace(",", "")
    if missing(text):
        return None, None, "missing"
    if "£" in text or "€" in text:
        return None, None, "non_usd_currency"
    if re.search(r"\b(case|pack|multipack|container|tub|bulk|box)\b", text) and not re.search(
        r"per can|/can|each can|per drink|a can", text
    ):
        return None, None, "bulk_or_pack_price"
    if re.search(r"(\b\d+\s*for\s*\$?\d|\b\d+\s*/\s*\$?\d)", text):
        return None, None, "multi_buy_price"
    converted = re.sub(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s+dollars?\b",
        lambda match: str(WORDS[match.group(1)]), text,
    )
    if re.search(r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*\$?(\d+(?:\.\d+)?)", converted):
        return None, None, "price_range"
    numbers = re.findall(r"(?<!\w)\d+(?:\.\d+)?(?!\w)", converted)
    if len(numbers) != 1:
        return None, None, "unclear_price"
    amount = float(numbers[0])
    if amount < 0.25 or amount > 15:
        return None, None, "outlier_or_wrong_unit"
    return round(amount, 2), "USD_per_serving", "parsed"


def label(value) -> tuple[str | None, str]:
    """Return an initial *provisional* outcome, never a researcher-verified label."""
    text = tidy(value).lower()
    if missing(text):
        return None, "missing"
    uncertainty = bool(re.search(r"\b(maybe|might|possibly|probably|consider|depends|unless|if |eventually|sometimes|occasionally|likely)\b", text))
    switch = bool(re.search(r"\b(switch|change brands?|competitor|other brand|alternative|transition|cheaper brand)\b", text))
    stop = bool(re.search(r"\b(stop|not buy|wouldn.t (buy|drink)|would not (buy|drink)|quit|give up|no longer buy)\b", text))
    keep = bool(re.search(r"\b(still buy|still purchase|keep (buying|drinking)|continue (buying|purchasing|drinking)|stick with|stay with|same (one|brand)|would buy it)\b", text))
    less = bool(re.search(r"\b(less|reduce|cut back|fewer)\b", text))
    if uncertainty or sum((switch, stop, keep)) > 1 or (less and (switch or stop)):
        return None, "conditional_or_mixed"
    if stop:
        return "stop", "high"
    if switch:
        return "switch", "high"
    if less and keep:
        return "buy_less", "high"
    if keep:
        return "keep", "high"
    return None, "unclassified"


def safe_text(value) -> str:
    """Redact obvious emails/phones. This is NOT comprehensive anonymization."""
    text = tidy(value)
    text = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[REDACTED_EMAIL]", text)
    text = re.sub(
        r"(?<!\w)(?:\+?1[ -]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\w)",
        "[REDACTED_PHONE]", text,
    )
    return text[:750]


def _write_csv(path: Path, records: list[dict]):
    """Create a UTF-8 CSV with one fixed schema across rows."""
    if not records:
        raise ValueError(f"No records to export: {path.name}")
    with path.open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def create(input_file: str | Path, output_dir: str | Path) -> dict:
    """Transform a known 16-column survey export and return QA statistics."""
    rows = source_rows(Path(input_file))
    if not rows:
        raise ValueError("The survey has no completed responses")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    cleaned, profiles, holdout, review = [], [], [], []
    used_ids: Counter = Counter()
    for row_number, values in rows:
        if len(values) != len(FIELDS):
            raise ValueError(f"Unexpected column count on row {row_number}")
        raw = dict(zip(FIELDS, values))
        # Do not include the held-out target answer OR timestamp in agent IDs.
        # Otherwise a changed answer would change model-evaluation join IDs.
        # Duplicate target-independent submissions get a suffix for uniqueness.
        # Hashes are pseudonyms, not anonymity guarantees.
        fingerprint = hashlib.sha256(json.dumps([v for i,v in enumerate(values) if i not in (0, 14)], ensure_ascii=False).encode()).hexdigest()[:16]
        occurrence = used_ids[fingerprint]
        used_ids[fingerprint] += 1
        agent_id = "c_" + fingerprint + (f"_{occurrence+1}" if occurrence else "")

        weekly, weekly_note = frequency(raw["frequency"])
        typical, _, typical_status = price(raw["typical_price"])
        ceiling, _, ceiling_status = price(raw["max_price"])
        budget_value = budget(raw["budget"])
        sugar_value = sugar(raw["sugar_preference"])
        provisional, label_status = label(raw["price_increase_25"])

        issues = []
        for name, value in (("budget", budget_value), ("drinks_per_week", weekly), ("sugar_preference", sugar_value)):
            if value is None:
                issues.append("unparsed_" + name)
        if typical is None:
            issues.append("typical_price_" + typical_status)
        if ceiling is None:
            issues.append("max_price_" + ceiling_status)
        if typical is not None and ceiling is not None and ceiling < typical:
            issues.append("max_price_below_typical")
        if provisional is None:
            issues.append("manual_review_price_response_" + label_status)

        cleaned.append({
            "agent_id": agent_id, "source_row": row_number, "timestamp": raw["timestamp"],
            "budget": budget_value, "drinks_per_week": weekly, "frequency_parse_note": weekly_note,
            "sugar_preference": sugar_value,
            "typical_price_usd_per_serving": typical, "typical_price_status": typical_status,
            "max_price_usd_per_serving": ceiling, "max_price_status": ceiling_status,
            # Keep all target labels only in evaluation_labels_PRIVATE.csv.
            "review_flags": "|".join(issues),
        })
        # Important: keep the holdout answer, class and original timestamp out of model-facing features.
        profiles.append({
            "agent_id": agent_id, "budget": budget_value, "drinks_per_week": weekly,
            "sugar_preference": sugar_value,
            "typical_price_usd_per_serving": typical,
            "max_price_usd_per_serving": ceiling,
            "activities": safe_text(raw["activities"]),
            "motivation": safe_text(raw["motivation"]),
            "skip_reason": safe_text(raw["skip_reason"]),
            "brands": safe_text(raw["brands"]),
            "favorite_products": safe_text(raw["favorites"]),
            "likes": safe_text(raw["likes"]),
            "unavailable_alternative": safe_text(raw["unavailable_alternative"]),
            "purchase_location": safe_text(raw["purchase_location"]),
            "discount_behavior": safe_text(raw["discount_behavior"]),
        })
        holdout.append({
            "agent_id": agent_id, "price_shock_label": provisional,
            "label_status": label_status,
            "original_answer": safe_text(raw["price_increase_25"]),
        })
        if issues:
            review.append({
                "agent_id": agent_id, "source_row": row_number, "issues": "|".join(issues),
                "original_budget": safe_text(raw["budget"]),
                "original_frequency": safe_text(raw["frequency"]),
                "original_typical_price": safe_text(raw["typical_price"]),
                "original_max_price": safe_text(raw["max_price"]),
                "original_price_response": safe_text(raw["price_increase_25"]),
            })

    # Build personas from the same restricted profile data, NEVER from holdout answers.
    from .personas import write_personas
    write_personas(profiles, output / "personas.jsonl")

    _write_csv(output / "cleaned_features.csv", cleaned)
    _write_csv(output / "evaluation_labels_PRIVATE.csv", holdout)
    if review:
        _write_csv(output / "manual_review_PRIVATE.csv", review)
    else:
        _write_csv(output / "manual_review_PRIVATE.csv", [{
            "agent_id": "", "source_row": "", "issues": "", "original_budget": "",
            "original_frequency": "", "original_typical_price": "", "original_max_price": "",
            "original_price_response": "",
        }])
    with (output / "agent_profiles.jsonl").open("w", encoding="utf-8") as fp:
        for profile in profiles:
            fp.write(json.dumps(profile, ensure_ascii=False) + "\n")

    counts = Counter(row["price_shock_label"] or "manual_review" for row in holdout)
    summary = {
        "input_file": Path(input_file).name,
        "response_count": len(cleaned),
        "cleaned_features_count": len(cleaned),
        "agent_profiles_count": len(profiles),
        "frequency_parsed": sum(row["drinks_per_week"] is not None for row in cleaned),
        "typical_price_parsed": sum(row["typical_price_usd_per_serving"] is not None for row in cleaned),
        "max_price_parsed": sum(row["max_price_usd_per_serving"] is not None for row in cleaned),
        "price_shock_labels": dict(counts),
        "manual_review_rows": len(review),
        "notes": [
            "No target labels or original target responses are included in model-facing profiles OR cleaned features.",
            "Agent IDs are SHA256-derived from non-target, non-timestamp fields; pseudonymous, not anonymous.",
            "Label decisions are conservative: review conditional responses before evaluation.",
            "No demographic or population representativeness assumptions are made.",
            "Original form responses remain unchanged; preserve them in restricted-access storage.",
        ],
    }
    (output / "qa_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    # Direct CLI calls use the same immutable version manager as the Streamlit app.
    from .dataset_versions import import_file
    cli = argparse.ArgumentParser(description="Import a Google Forms CSV/XLSX as a new dataset version")
    cli.add_argument("--input", required=True)
    args = cli.parse_args()
    print(json.dumps(import_file(args.input), indent=2))
