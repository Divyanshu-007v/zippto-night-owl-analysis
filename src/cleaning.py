from pathlib import Path
import pandas as pd

# Project folder paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DATA = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA = PROJECT_ROOT / "data" / "processed"

# Create processed folder if it doesn't exist
PROCESSED_DATA.mkdir(parents=True, exist_ok=True)


def load_data():
    """Load the original dataset files."""

    orders = pd.read_csv(RAW_DATA / "orders.csv")
    customers = pd.read_csv(RAW_DATA / "customers.csv")
    stores = pd.read_csv(RAW_DATA / "stores.csv")
    riders = pd.read_csv(RAW_DATA / "riders.csv")

    return orders, customers, stores, riders

def standardize_city(orders):
    """Convert different city spellings into canonical city names."""

    city_mapping = {
        "bengaluru": "Bengaluru",
        "bangalore": "Bengaluru",
        "blr": "Bengaluru",

        "mumbai": "Mumbai",
        "bombay": "Mumbai",

        "gurugram": "Gurugram",
        "gurgaon": "Gurugram",

        "hyderabad": "Hyderabad",
        "hyd": "Hyderabad"
    }

    # Preserve original values for auditing
    orders["city_original"] = orders["city"]

    # Normalize capitalization and extra spaces
    orders["city_clean"] = (
        orders["city"]
        .str.strip()
        .str.lower()
        .map(city_mapping)
    )

    return orders

def normalize_timestamps(orders):
    """Convert all order timestamps into IST."""

    orders["created_at_ist"] = pd.Series(
        pd.NaT,
        index=orders.index,
        dtype="datetime64[ns, Asia/Kolkata]"
    )

    # App timestamps are already in IST but have no timezone information
    app_mask = orders["source_system"] == "app"

    app_times = pd.to_datetime(
        orders.loc[app_mask, "created_at"],
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce"
    )

    orders.loc[app_mask, "created_at_ist"] = (
        app_times.dt.tz_localize("Asia/Kolkata")
    )

    # Legacy POS timestamps are in UTC
    legacy_mask = orders["source_system"] == "legacy_pos"

    legacy_times = pd.to_datetime(
        orders.loc[legacy_mask, "created_at"],
        utc=True,
        errors="coerce"
    )

    orders.loc[legacy_mask, "created_at_ist"] = (
        legacy_times.dt.tz_convert("Asia/Kolkata")
    )

    return orders

def inspect_duplicates(orders):
    """Check whether repeated order IDs contain conflicting information."""

    duplicate_rows = orders[
        orders["order_id"].duplicated(keep=False)
    ].copy()

    # Fields that should match if two rows represent the same order
    comparison_columns = [
        "customer_id",
        "store_id",
        "rider_id",
        "city_clean",
        "created_at_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test"
    ]

    # Count distinct values in each field for every repeated order ID
    differences = (
        duplicate_rows
        .groupby("order_id")[comparison_columns]
        .nunique(dropna=False)
    )

    # An order ID is conflicting if any comparison field has >1 value
    conflicting_orders = differences[
        (differences > 1).any(axis=1)
    ]

    print("\nDuplicate investigation:")
    print("-------------------------")

    print("Rows belonging to duplicate IDs:", len(duplicate_rows))
    print("Unique duplicate order IDs:", duplicate_rows["order_id"].nunique())
    print("Conflicting order IDs:", len(conflicting_orders))

    print("\nDuplicate source combinations:")
    print(
        duplicate_rows.groupby("order_id")["source_system"]
        .agg(lambda x: " + ".join(sorted(x.unique())))
        .value_counts()
    )

    if len(conflicting_orders) > 0:
        print("\nConflicting records:")
        print(conflicting_orders.head(10))
    else:
        print("\nNo business-field conflicts found after normalization.")

    return duplicate_rows, conflicting_orders

def deduplicate_orders(orders):
    """Keep one canonical record per order ID."""

    before_rows = len(orders)

    # Preserve source information before removing duplicate rows
    orders["source_systems"] = (
        orders.groupby("order_id")["source_system"]
        .transform(lambda x: ", ".join(sorted(x.unique())))
    )

    # Prefer app records over legacy_pos records
    orders["source_priority"] = orders["source_system"].map({
        "app": 1,
        "legacy_pos": 2
    })

    # Sort so the preferred record comes first
    orders = orders.sort_values(
        ["order_id", "source_priority"]
    )

    # Keep one record per order ID
    orders = orders.drop_duplicates(
        subset="order_id",
        keep="first"
    ).copy()

    orders = orders.drop(columns=["source_priority"])

    after_rows = len(orders)
    rows_removed = before_rows - after_rows

    print("\nDeduplication results:")
    print("-------------------------")
    print("Rows before:", before_rows)
    print("Rows after:", after_rows)
    print("Duplicate rows removed:", rows_removed)
    print("Remaining duplicate IDs:", orders["order_id"].duplicated().sum())

    return orders


def main():
    orders, customers, stores, riders = load_data()

    print("Data loaded successfully!")

    orders = standardize_city(orders)
    orders = normalize_timestamps(orders)

    print("\nCleaning checks:")
    print("-------------------------")

    print("\nCity mapping:")
    print(orders[["city", "city_clean"]].drop_duplicates())

    print("\nTimestamp samples:")
    print(orders[["source_system", "created_at", "created_at_ist"]].head(10))

    print("\nMissing standardized cities:", orders["city_clean"].isna().sum())
    print("Missing normalized timestamps:", orders["created_at_ist"].isna().sum())

    duplicate_rows, conflicting_orders = inspect_duplicates(orders)

    if len(conflicting_orders) > 0:
        raise ValueError("Conflicting duplicate orders found. Stopping cleaning.")

    orders = deduplicate_orders(orders)


if __name__ == "__main__":
    main()

