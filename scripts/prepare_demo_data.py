"""Create data/processed/demo_sales.csv from the Online Retail II Parquet file.

Run from the project root after notebooks/01_first_look.ipynb has created
data/processed/online_retail.parquet:

    python scripts/prepare_demo_data.py
"""

from pathlib import Path

import pandas as pd

from sales_assistant.demo_data import online_retail_to_template

SOURCE = Path("data/processed/online_retail.parquet")
TARGET = Path("data/processed/demo_sales.csv")


def main() -> None:
    raw = pd.read_parquet(SOURCE)
    demo = online_retail_to_template(raw)
    demo.to_csv(TARGET, index=False)
    print(f"Wrote {len(demo):,} rows to {TARGET}")


if __name__ == "__main__":
    main()
