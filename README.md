# Indian E-Commerce Transaction Analysis

End-to-end data cleaning, exploratory data analysis and statistical investigation for the C-DAC PG-DBDA Statistics & Data Insights capstone.

## Dataset scope

- Raw file: approximately 491.45 MB as observed in Google Colab.
- Raw records: 2,030,000 rows x 30 columns.
- Exact duplicate extra rows removed: 30,000.
- Deduplicated records: 2,000,000.
- Unique customers: 481,901.
- Observation period described in the assignment: January 2022 - December 2024.

The raw and transaction-level analysis-ready CSV files are intentionally not included in this repository. Keep them in Google Drive or local storage and follow the project paths in the notebook.

## Repository contents

```text
.
├── README.md
├── .gitignore
├── requirements.txt
├── GITHUB_PUSH_GUIDE.md
├── notebooks/
│   └── capstone-eda.ipynb
├── scripts/
│   └── data_cleaning.py
├── reports/
│   ├── data-cleaning-report.pdf
│   ├── eda-report.pdf
│   ├── executive-summary.pdf
│   ├── final_eda_*.csv
│   └── final_analysis_metrics.json
└── visualizations/
    └── *.png
```

## Run the project

Python 3.10+ is recommended.

```bash
pip install -r requirements.txt
```

Run the cleaning and feature-engineering pipeline:

```bash
python scripts/data_cleaning.py \
  --input data/raw/ecommerce-transactions-raw.csv \
  --clean-output data/processed/ecommerce-transactions-cleaned.csv \
  --analysis-output data/processed/ecommerce-transactions-analysis-ready.csv \
  --chunksize 100000
```

Open `notebooks/capstone-eda.ipynb` in Google Colab, update the Drive folder if needed, then run the notebook from top to bottom. The notebook can skip cleaning if an analysis-ready file already exists.

## Verified profiling and analytical findings

| Measure | Observed result |
|---|---:|
| Deduplicated rows | 2,000,000 |
| Exact duplicate extra rows removed | 30,000 |
| Unique customers | 481,901 |
| Repeat customers | 448,084 (92.98%) |
| Return-flag-positive records | 300,549 (15.03% of all rows) |
| Invalid discounts | 190,616 (9.53%) |
| Valid-discount price mismatches | 90,575 (5.01% of valid-discount rows) |
| Negative GST records | 90,718 |
| Negative shipping values | 10,003 |
| Order-status / return-flag conflicts | 650,413 (32.52%) |
| Formula-based item value, valid-discount rows | INR 9.436 billion |

## Important analytical limitations

- `return_flag` is provisional as a return metric because it conflicts with `order_status` on 650,413 deduplicated records. Both original fields are retained; neither should silently overwrite the other.
- Formula-based item value is `product_price * (1 - discount_percent / 100) * quantity`, calculated only when discount is between 0 and 100. The formula-derived price is an analytical reconciliation assumption; original `final_price` is preserved.
- The 5% / 12% / 18% GST rates are inferred from patterns in the dataset and require independent tax-owner validation.
- All 1,969,926 non-negative, non-null shipping observations in the final aggregate sum to INR 0. Positive shipping economics and shipping-savings estimates are not supported.
- The schema has no `cost_of_goods`; profit margin cannot be calculated.
- The schema has no promised-delivery date or SLA; on-time delivery cannot be calculated.
- Customer observed spend is not customer lifetime value (CLV).
- Financial scenarios in the reports are illustrative assumptions, not realized savings or forecasts.
- Several category, payment, segment and reason distributions are unusually balanced. Confirm dataset provenance and sampling design before generalizing to a live marketplace.

## Deliverables

- `reports/data-cleaning-report.pdf` - 3 pages.
- `reports/eda-report.pdf` - 6 pages.
- `reports/executive-summary.pdf` - 1 page.
- Aggregated EDA tables, final statistical metrics and visualization PNGs.

The raw dataset and large transaction-level outputs must not be committed to GitHub.
