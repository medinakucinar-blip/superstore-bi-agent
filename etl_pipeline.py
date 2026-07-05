"""
ETL pipeline — Superstore Sales -> Supabase (star schema)
IT 501 Business Intelligence — Final Project

Usage:
    export SUPABASE_DB_URL="postgresql://postgres:<password>@<host>:5432/postgres"
    python etl_pipeline.py --source Sample-Superstore.csv

What it does:
    1. Reads the flat Kaggle CSV.
    2. Builds four dimension tables (date, customer, product, location)
       by extracting and de-duplicating the relevant columns.
    3. Builds the fact table by mapping each row to its dimension keys.
    4. Loads everything into the Supabase Postgres instance defined
       by schema.sql, in dependency order (dimensions first).

This script is idempotent: it truncates the target tables before
each load, so it can be re-run safely during development.
"""

import argparse
import os
import sys

import pandas as pd
from sqlalchemy import create_engine, text


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    unique_dates = pd.to_datetime(dates.dropna().unique())
    dim = pd.DataFrame({"date_id": unique_dates})
    dim["day"] = dim["date_id"].dt.day
    dim["month"] = dim["date_id"].dt.month
    dim["month_name"] = dim["date_id"].dt.month_name()
    dim["quarter"] = dim["date_id"].dt.quarter
    dim["year"] = dim["date_id"].dt.year
    dim["day_of_week"] = dim["date_id"].dt.day_name()
    dim["is_weekend"] = dim["date_id"].dt.dayofweek >= 5
    return dim


def build_dim_customer(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df[["Customer ID", "Customer Name", "Segment"]]
        .drop_duplicates(subset=["Customer ID"])
        .rename(columns={
            "Customer ID": "customer_id",
            "Customer Name": "customer_name",
            "Segment": "segment",
        })
    )


def build_dim_product(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df[["Product ID", "Product Name", "Category", "Sub-Category"]]
        .drop_duplicates(subset=["Product ID"])
        .rename(columns={
            "Product ID": "product_id",
            "Product Name": "product_name",
            "Category": "category",
            "Sub-Category": "sub_category",
        })
    )


def build_dim_location(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["Country", "City", "State", "Postal Code", "Region"]]
        .drop_duplicates()
        .rename(columns={
            "Country": "country",
            "City": "city",
            "State": "state",
            "Postal Code": "postal_code",
            "Region": "region",
        })
        .reset_index(drop=True)
    )
    dim.insert(0, "location_id", dim.index + 1)
    return dim


def build_fact_sales(df: pd.DataFrame, dim_location: pd.DataFrame) -> pd.DataFrame:
    merged = df.merge(
        dim_location,
        left_on=["Country", "City", "State", "Postal Code", "Region"],
        right_on=["country", "city", "state", "postal_code", "region"],
        how="left",
    )
    fact = pd.DataFrame({
        "row_id": merged["Row ID"],
        "order_id": merged["Order ID"],
        "order_date_id": pd.to_datetime(merged["Order Date"]),
        "ship_date_id": pd.to_datetime(merged["Ship Date"]),
        "ship_mode": merged["Ship Mode"],
        "customer_id": merged["Customer ID"],
        "product_id": merged["Product ID"],
        "location_id": merged["location_id"],
        "sales": merged["Sales"],
        "quantity": merged["Quantity"],
        "discount": merged["Discount"],
        "profit": merged["Profit"],
    })
    return fact


def load_table(engine, df: pd.DataFrame, table_name: str) -> None:
    with engine.begin() as conn:
        conn.execute(text(f"truncate table {table_name} cascade"))
    df.to_sql(table_name, engine, if_exists="append", index=False, chunksize=1000)
    print(f"Loaded {len(df):,} rows into {table_name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, help="Path to the Superstore CSV file")
    args = parser.parse_args()

    db_url = os.environ.get("SUPABASE_DB_URL")
    if not db_url:
        sys.exit("SUPABASE_DB_URL environment variable is not set")

    df = pd.read_csv(args.source, encoding="latin-1")

    dim_date = pd.concat([
        build_dim_date(df["Order Date"]),
        build_dim_date(df["Ship Date"]),
    ]).drop_duplicates(subset=["date_id"])

    dim_customer = build_dim_customer(df)
    dim_product = build_dim_product(df)
    dim_location = build_dim_location(df)
    fact_sales = build_fact_sales(df, dim_location)

    engine = create_engine(db_url)

    # Dimensions first, fact table last, to respect foreign keys.
    load_table(engine, dim_date, "dim_date")
    load_table(engine, dim_customer, "dim_customer")
    load_table(engine, dim_product, "dim_product")
    load_table(engine, dim_location.drop(columns=[]), "dim_location")
    load_table(engine, fact_sales, "fact_sales")

    print("ETL run complete.")


if __name__ == "__main__":
    main()
