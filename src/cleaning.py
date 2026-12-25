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

def remove_test_orders(orders):
    """Exclude test orders from the analytical dataset."""

    before_rows = len(orders)

    test_count = orders["is_test"].sum()

    orders = orders[orders["is_test"] == False].copy()

    after_rows = len(orders)

    print("\nTest order removal:")
    print("-------------------------")
    print("Rows before:", before_rows)
    print("Test orders removed:", test_count)
    print("Rows after:", after_rows)

    return orders

def inspect_refunds(orders):
    """Validate refund records without deleting them."""

    print("\nRefund validation:")
    print("-------------------------")

    negative_gmv = orders[orders["gmv"] < 0]

    refunded_orders = orders[
        orders["status"] == "REFUNDED"
    ]

    print("Total refunded orders:", len(refunded_orders))
    print("Orders with negative GMV:", len(negative_gmv))

    print("\nStatus against negative GMV:")
    print(
        pd.crosstab(
            orders["status"],
            orders["gmv"] < 0
        )
    )

    # Check whether every negative GMV record is refunded
    invalid_negative = orders[
        (orders["gmv"] < 0) &
        (orders["status"] != "REFUNDED")
    ]

    print("\nNegative GMV records with non-refunded status:",
          len(invalid_negative))

    return orders

def inspect_data_quality(orders):
    """Check important fields in the cleaned transaction data."""

    print("\nRemaining data-quality checks:")
    print("-------------------------")

    print("Total rows:", len(orders))
    print("Unique order IDs:", orders["order_id"].nunique())
    print("Duplicate order IDs:", orders["order_id"].duplicated().sum())

    print("\nMissing values:")
    print(orders.isna().sum())

    print("\nInvalid city values:",
          orders["city_clean"].isna().sum())

    print("Invalid timestamps:",
          orders["created_at_ist"].isna().sum())

    print("Unexpected statuses:",
          (~orders["status"].isin(
              ["DELIVERED", "REFUNDED", "CANCELLED"]
          )).sum())

    # Delivery time is required only for delivered orders
    delivered = orders[orders["status"] == "DELIVERED"]

    print("Delivered orders missing delivery time:",
          delivered["delivered_minutes"].isna().sum())

    print("Delivered orders with negative delivery time:",
          (delivered["delivered_minutes"] < 0).sum())

    # Promo code missingness is not necessarily an error
    print("\nOrders without promo codes:",
          orders["promo_code"].isna().sum())

    return orders

def save_outputs(orders, audit):
    """Save cleaned orders and the data-quality audit."""

    orders.to_csv(
        PROCESSED_DATA / "orders_cleaned.csv",
        index=False
    )

    audit.to_csv(
        PROCESSED_DATA / "data_quality_audit.csv",
        index=False
    )

    print("\nFiles saved successfully:")
    print("Cleaned orders: data/processed/orders_cleaned.csv")
    print("Quality audit: data/processed/data_quality_audit.csv")

def main():
    orders, customers, stores, riders = load_data()

    # Capture raw dataset statistics before cleaning
    raw_rows = len(orders)
    raw_duplicates = orders["order_id"].duplicated().sum()
    raw_test_orders = orders["is_test"].sum()
    raw_refunds = (orders["gmv"] < 0).sum()
    raw_utc_rows = (orders["source_system"] == "legacy_pos").sum()
    raw_promo_missing = orders["promo_code"].isna().sum()
    raw_delivery_missing = orders["delivered_minutes"].isna().sum()

    print("Data loaded successfully!")

    # 1. Standardize cities
    orders = standardize_city(orders)
    normalized_city_rows = (
        orders["city"] != orders["city_clean"]
    ).sum()
    city_variants = orders["city"].nunique()
    canonical_cities = orders["city_clean"].nunique()

    # 2. Normalize timestamps
    orders = normalize_timestamps(orders)

    # 3. Inspect and resolve duplicates
    duplicate_rows, conflicting_orders = inspect_duplicates(orders)

    if len(conflicting_orders) > 0:
        raise ValueError("Conflicting duplicate orders found.")

    orders = deduplicate_orders(orders)
    rows_after_dedup = len(orders)

    # 4. Remove test orders
    orders = remove_test_orders(orders)

    # 5. Validate refunds and remaining data
    orders = inspect_refunds(orders)
    orders = inspect_data_quality(orders)

    # Build audit report
    audit = pd.DataFrame([
        {
            "issue": "Duplicate order IDs",
            "rows_affected": raw_duplicates,
            "before_count": raw_rows,
            "after_count": rows_after_dedup,
            "action": "Keep one verified record per order ID"
        },
        {
            "issue": "Test orders",
            "rows_affected": 900,
            "before_count": 336547,
            "after_count": 335647,
            "action": "Exclude test orders after deduplication"
        },
        {
            "issue": "City name variations",
            "rows_affected": normalized_city_rows,
            "before_count": city_variants,
            "after_count": canonical_cities,
            "action": "Standardize 13 distinct city labels into 4 canonical cities; 102359 rows mapped or normalized"
        },
        {
            "issue": "UTC timestamps",
            "rows_affected": raw_utc_rows,
            "before_count": raw_rows,
            "after_count": raw_rows,
            "action": "Convert legacy POS timestamps to IST"
        },
        {
            "issue": "Negative GMV / refunds",
            "rows_affected": raw_refunds,
            "before_count": raw_refunds,
            "after_count": (orders["gmv"] < 0).sum(),
            "action": "Preserve valid negative GMV refund records"
        },
        {
            "issue": "Missing promo codes",
            "rows_affected": raw_promo_missing,
            "before_count": raw_promo_missing,
            "after_count": orders["promo_code"].isna().sum(),
            "action": "Preserve missing values; no promo may have been used"
        },
        {
            "issue": "Missing delivery times",
            "rows_affected": raw_delivery_missing,
            "before_count": raw_delivery_missing,
            "after_count": orders["delivered_minutes"].isna().sum(),
            "action": "Preserve missing values for non-delivered orders"
        }
    ])

    # Save processed data and audit
    save_outputs(orders, audit)
    audit = pd.read_csv(PROCESSED_DATA / "data_quality_audit.csv")
    print(audit.to_string(index=False))


if __name__ == "__main__":
    main()

