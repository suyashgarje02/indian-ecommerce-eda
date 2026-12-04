"""Reusable, chunked cleaning and analytical-feature pipeline.

Example:
python scripts/data_cleaning.py --input data/raw/ecommerce-transactions-raw.csv \
  --clean-output data/processed/ecommerce-transactions-cleaned.csv \
  --analysis-output data/processed/ecommerce-transactions-analysis-ready.csv

The raw file is never modified. Exact full-row duplicates are removed using a
64-bit row fingerprint maintained across chunks. Rows with the same transaction
ID but different contents are retained for investigation (they are not silently
collapsed). Original financial source columns are retained in both outputs.
"""
from __future__ import annotations

import argparse
import json
import logging
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

LOGGER = logging.getLogger("ecommerce_cleaning")
DATE_COLUMNS = ["transaction_date", "delivery_date", "return_date"]
CATEGORICAL_COLUMNS = [
    "product_category", "sub_category", "payment_mode", "order_status",
    "return_reason", "customer_segment", "device_type", "browser_type",
]
TAX_RATES = {
    "Books": 0.05,
    "Clothing": 0.05,
    "Groceries": 0.05,
    "Home": 0.12,
    "Beauty": 0.18,
    "Electronics": 0.18,
    "Furniture": 0.18,
    "Sports": 0.18,
}
EXPECTED_COLUMNS = [
    "transaction_id", "user_id", "product_id", "product_category",
    "sub_category", "product_price", "discount_percent", "final_price",
    "quantity", "transaction_date", "payment_mode", "order_status",
    "delivery_date", "delivery_days", "return_flag", "return_reason",
    "return_date", "seller_rating", "customer_rating", "buyer_state",
    "seller_state", "customer_segment", "gst_amount", "shipping_cost",
    "refund_amount", "device_type", "browser_type", "session_duration_min",
    "has_reviews", "loyalty_member",
]


def _trim_text(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.select_dtypes(include=["object", "string"]).columns:
        s = df[col].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
        df[col] = s.mask(s.eq(""))
    for col in CATEGORICAL_COLUMNS:
        if col in df:
            df[col] = df[col].astype("string").str.title()
    for col in ["buyer_state", "seller_state"]:
        if col in df:
            df[col] = df[col].astype("string").str.upper()
    return df


def _parse_dates(df: pd.DataFrame, audit: Counter) -> pd.DataFrame:
    for col in DATE_COLUMNS:
        if col not in df:
            continue
        original = df[col]
        parsed = pd.to_datetime(original, format="mixed", dayfirst=True, errors="coerce")
        audit[f"{col}_unparseable"] += int((original.notna() & parsed.isna()).sum())
        df[col] = parsed
    return df


def _normalize_binary(df: pd.DataFrame, col: str, audit: Counter) -> None:
    if col not in df:
        return
    raw = df[col].astype("string").str.strip().str.lower()
    mapped = raw.map({"1": 1, "0": 0, "yes": 1, "no": 0,
                      "true": 1, "false": 0})
    numeric = pd.to_numeric(raw, errors="coerce")
    mapped = mapped.fillna(numeric.where(numeric.isin([0, 1])))
    audit[f"{col}_unrecognized"] += int((raw.notna() & mapped.isna()).sum())
    df[col] = mapped.astype("Int8")


def clean_and_engineer(df: pd.DataFrame, audit: Counter) -> pd.DataFrame:
    """Normalize fields, preserve sources, and add quality/analysis columns."""
    df = _trim_text(df)
    df = _parse_dates(df, audit)
    _normalize_binary(df, "return_flag", audit)
    _normalize_binary(df, "has_reviews", audit)

    if "loyalty_member" in df:
        raw = df["loyalty_member"].astype("string").str.strip().str.lower()
        loyalty_map = {"yes": "Yes", "no": "No", "true": "Yes", "false": "No", "1": "Yes", "0": "No"}
        mapped = raw.map(loyalty_map)
        df["loyalty_member"] = mapped.fillna(df["loyalty_member"].astype("string"))

    discount = pd.to_numeric(df["discount_percent"], errors="coerce")
    price = pd.to_numeric(df["product_price"], errors="coerce")
    quantity = pd.to_numeric(df["quantity"], errors="coerce")
    valid_discount = discount.between(0, 100)
    expected_price = price * (1 - discount / 100)
    tolerance = np.maximum(0.02, expected_price.abs() * 0.00001)

    df["flag_invalid_discount"] = ~valid_discount
    df["flag_final_price_mismatch"] = (
        valid_discount
        & (pd.to_numeric(df["final_price"], errors="coerce") - expected_price).abs().gt(tolerance)
    )
    df["analysis_final_price"] = expected_price.where(valid_discount)
    df["analysis_line_value"] = df["analysis_final_price"] * quantity

    category = df["product_category"].astype("string").str.title()
    df["analysis_gst_rate"] = category.map(TAX_RATES)
    df["flag_unmapped_tax_category"] = df["analysis_gst_rate"].isna()
    df["analysis_gst_amount"] = df["analysis_line_value"] * df["analysis_gst_rate"]
    df["analysis_order_value"] = df["analysis_line_value"] + df["analysis_gst_amount"]
    df["assignment_value_18pct"] = df["analysis_line_value"] * 1.18

    shipping = pd.to_numeric(df["shipping_cost"], errors="coerce")
    gst = pd.to_numeric(df["gst_amount"], errors="coerce")
    df["flag_negative_shipping"] = shipping.lt(0)
    df["analysis_shipping_cost"] = shipping.where(shipping.ge(0))
    df["flag_negative_gst"] = gst.lt(0)

    status = df["order_status"].astype("string").str.strip().str.casefold()
    returned = pd.to_numeric(df["return_flag"], errors="coerce")
    df["flag_return_status_conflict"] = (
        (status.eq("returned") & returned.ne(1))
        | (status.ne("returned") & returned.eq(1))
    ).fillna(False)

    transaction_date = pd.to_datetime(df["transaction_date"], errors="coerce")
    delivery_date = pd.to_datetime(df["delivery_date"], errors="coerce")
    delivery_diff = (delivery_date - transaction_date).dt.total_seconds() / 86400
    df["flag_delivery_before_order"] = delivery_diff.lt(0).fillna(False)
    df["analysis_delivery_days"] = delivery_diff.where(delivery_diff.ge(0))

    audit["invalid_discount"] += int((~valid_discount).sum())
    audit["price_mismatches"] += int(df["flag_final_price_mismatch"].sum())
    audit["negative_gst"] += int(df["flag_negative_gst"].sum())
    audit["negative_shipping"] += int(df["flag_negative_shipping"].sum())
    audit["return_status_conflicts"] += int(df["flag_return_status_conflict"].sum())
    audit["delivery_before_transaction"] += int(df["flag_delivery_before_order"].sum())
    audit["unmapped_tax_category"] += int(df["flag_unmapped_tax_category"].sum())
    return df


def run_pipeline(input_path: Path, clean_output: Path, analysis_output: Path,
                 chunksize: int = 100_000) -> dict:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input CSV not found: {input_path}")
    clean_output.parent.mkdir(parents=True, exist_ok=True)
    analysis_output.parent.mkdir(parents=True, exist_ok=True)

    audit: Counter = Counter()
    seen_row_hashes: set[int] = set()
    first_clean = first_analysis = True
    source_columns: list[str] | None = None

    for chunk_no, chunk in enumerate(pd.read_csv(input_path, chunksize=chunksize, low_memory=False), 1):
        if source_columns is None:
            source_columns = list(chunk.columns)
            missing = sorted(set(EXPECTED_COLUMNS) - set(source_columns))
            if missing:
                raise ValueError(f"CSV is missing expected columns: {missing}")

        source_rows = len(chunk)
        audit["source_rows"] += source_rows

        # Fingerprint the untouched row before standardization. This catches exact
        # full-record duplicates across chunk boundaries, not just within a chunk.
        hashes = pd.util.hash_pandas_object(chunk, index=False).to_numpy(dtype="uint64")
        keep = np.ones(source_rows, dtype=bool)
        removed = 0
        for i, h in enumerate(hashes):
            key = int(h)
            if key in seen_row_hashes:
                keep[i] = False
                removed += 1
            else:
                seen_row_hashes.add(key)
        chunk = chunk.loc[keep].copy()
        audit["exact_duplicate_rows_removed"] += removed
        audit["deduplicated_rows"] += len(chunk)

        cleaned = _trim_text(chunk.copy())
        cleaned = _parse_dates(cleaned, audit)
        _normalize_binary(cleaned, "return_flag", audit)
        _normalize_binary(cleaned, "has_reviews", audit)
        if "loyalty_member" in cleaned:
            s = cleaned["loyalty_member"].astype("string").str.strip().str.lower()
            mapping = {"yes":"Yes", "no":"No", "true":"Yes", "false":"No", "1":"Yes", "0":"No"}
            cleaned["loyalty_member"] = s.map(mapping).fillna(cleaned["loyalty_member"].astype("string"))
        cleaned.to_csv(clean_output, mode="w" if first_clean else "a", header=first_clean, index=False)
        first_clean = False

        analysis = clean_and_engineer(cleaned.copy(), audit)
        analysis.to_csv(analysis_output, mode="w" if first_analysis else "a", header=first_analysis, index=False)
        first_analysis = False
        LOGGER.info("Chunk %d | source rows=%s | retained rows=%s | exact duplicates removed=%s",
                    chunk_no, f"{audit['source_rows']:,}", f"{audit['deduplicated_rows']:,}", f"{audit['exact_duplicate_rows_removed']:,}")

    payload = {
        "input_file": str(input_path),
        "clean_output": str(clean_output),
        "analysis_output": str(analysis_output),
        "chunksize": chunksize,
        "counts": dict(audit),
        "tax_rates_inferred_from_dataset": TAX_RATES,
        "methodology": [
            "Raw CSV was not modified.",
            "Only exact full-row duplicates were removed; different rows sharing an ID are retained.",
            "All original columns were retained in both outputs.",
            "Invalid discounts and financial anomalies were flagged, not imputed.",
            "Analysis prices were calculated only for discounts in [0,100].",
            "GST rates are inferred from the dataset and require independent validation.",
            "Negative shipping is excluded from analysis_shipping_cost; original shipping_cost remains unchanged.",
            "Return/status conflicts are retained and flagged.",
        ],
    }
    audit_path = analysis_output.with_suffix(".audit.json")
    audit_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    LOGGER.info("Pipeline complete. Audit saved to %s", audit_path)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Chunked e-commerce cleaning and feature engineering")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--clean-output", required=True, type=Path)
    parser.add_argument("--analysis-output", required=True, type=Path)
    parser.add_argument("--chunksize", type=int, default=100_000)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    if args.chunksize <= 0:
        parser.error("--chunksize must be positive")
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO),
                        format="%(asctime)s | %(levelname)s | %(message)s")
    run_pipeline(args.input, args.clean_output, args.analysis_output, args.chunksize)


if __name__ == "__main__":
    main()
