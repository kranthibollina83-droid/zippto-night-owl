
from pathlib import Path
import pandas as pd
import json

# ============================================================
# STEP 1: FIND PROJECT FOLDERS
# ============================================================

project_folder = Path(__file__).resolve().parent.parent

raw_folder = project_folder / "data" / "raw"
processed_folder = project_folder / "data" / "processed"
reports_folder = project_folder / "reports"

processed_folder.mkdir(parents=True, exist_ok=True)
reports_folder.mkdir(parents=True, exist_ok=True)


# ============================================================
# STEP 2: CREATE COMMON CITY MAPPING
# ============================================================

city_mapping = {
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad"
}


# ============================================================
# STEP 3: CREATE INVENTORY AND REPORT STORAGE
# ============================================================

raw_inventory = []
processed_inventory = []
report_lines = []

# Metrics required for business questions Q10 and Q11
raw_utc_rows = 0
total_duplicates_removed = 0
test_orders_removed = 0


def show(message=""):
    print(message)
    report_lines.append(str(message))


def inventory_record(file_name, df):
    return {
        "file_name": file_name,
        "number_of_rows": df.shape[0],
        "number_of_columns": df.shape[1],
        "column_names": ", ".join(df.columns),
        "data_types": ", ".join(df.dtypes.astype(str)),
        "missing_values": df.isnull().sum().sum(),
        "exact_duplicate_rows": df.duplicated().sum()
    }


def standardize_city(df):
    if "city" in df.columns:
        df["city"] = (
            df["city"]
            .str.strip()
            .str.lower()
            .replace(city_mapping)
        )

    return df


show("ZIPPTO NIGHT OWL - DATA INVENTORY")
show("=" * 60)


# ============================================================
# STEP 4: READ AND PROCESS EACH FILE
# ============================================================

for file_path in sorted(raw_folder.iterdir()):

    show("\n" + "=" * 60)
    show(f"FILE NAME: {file_path.name}")
    show("=" * 60)

    # --------------------------------------------------------
    # CSV FILES
    # --------------------------------------------------------

    if file_path.suffix == ".csv":

        df = pd.read_csv(file_path)

        # Preserve original inventory before cleaning
        raw_inventory.append(
            inventory_record(file_path.name, df)
        )

        show(f"Original rows: {df.shape[0]}")
        show(f"Original columns: {df.shape[1]}")

        show("\nORIGINAL MISSING VALUES")
        show(df.isnull().sum())

        show("\nORIGINAL EXACT DUPLICATES")
        show(df.duplicated().sum())

        # ----------------------------------------------------
        # ORDERS DATASET CLEANING
        # ----------------------------------------------------

        if file_path.name == "orders.csv":

            # Save raw UTC-stamped row count for Q11
            raw_utc_rows = (
                df["created_at"]
                .astype(str)
                .str.endswith("Z")
                .sum()
            )

            show("\nRAW UTC TIMESTAMP INVESTIGATION")
            show(f"Raw rows explicitly stamped in UTC: {raw_utc_rows}")

            # PROMO CODE INVESTIGATION

            show("\nPROMO CODE INVESTIGATION")

            missing_promo = df[df["promo_code"].isna()]
            available_promo = df[df["promo_code"].notna()]

            show(f"Missing promo code rows: {len(missing_promo)}")
            show(
                f"Missing promo with zero discount: "
                f"{(missing_promo['discount'] == 0).sum()}"
            )
            show(
                f"Missing promo with positive discount: "
                f"{(missing_promo['discount'] > 0).sum()}"
            )

            show(f"Available promo code rows: {len(available_promo)}")
            show(
                f"Available promo with zero discount: "
                f"{(available_promo['discount'] == 0).sum()}"
            )
            show(
                f"Available promo with positive discount: "
                f"{(available_promo['discount'] > 0).sum()}"
            )

            # DELIVERY MINUTES INVESTIGATION

            show("\nDELIVERY MINUTES INVESTIGATION")

            missing_delivery = df[df["delivered_minutes"].isna()]

            show("\nMissing delivery minutes by status:")
            show(missing_delivery["status"].value_counts().to_string())

            show("\nTotal rows by status:")
            show(df["status"].value_counts().to_string())

            # FIRST EXACT DUPLICATE CLEANING

            before_first_cleaning = len(df)

            first_duplicates_removed = df.duplicated().sum()

            show("\nFIRST DUPLICATE INVESTIGATION")
            show(f"Exact duplicate rows: {first_duplicates_removed}")

            repeated_ids = df["order_id"].value_counts()
            show(
                f"Order IDs appearing more than once: "
                f"{(repeated_ids > 1).sum()}"
            )

            df = df.drop_duplicates().copy()

            show("\nFIRST DUPLICATE CLEANING")
            show(f"Rows before cleaning: {before_first_cleaning}")
            show(f"Rows after cleaning: {len(df)}")
            show(f"Rows removed: {first_duplicates_removed}")

            # CITY STANDARDIZATION

            show("\nCITY STANDARDIZATION IN ORDERS")

            df = standardize_city(df)

            show(df["city"].value_counts().to_string())
            show(f"Unique cities: {df['city'].nunique()}")
            show(f"Missing city values: {df['city'].isna().sum()}")

            # SECOND DUPLICATE CLEANING AFTER CITY STANDARDIZATION

            second_duplicates_removed = df.duplicated().sum()

            show("\nDUPLICATES AFTER CITY STANDARDIZATION")
            show(f"Additional exact duplicates: {second_duplicates_removed}")

            before_second_cleaning = len(df)

            df = df.drop_duplicates().copy()

            show(f"Rows before second cleaning: {before_second_cleaning}")
            show(f"Rows after second cleaning: {len(df)}")
            show(f"Additional rows removed: {second_duplicates_removed}")

            # UTC TO IST CONVERSION

            show("\nTIMESTAMP CONVERSION TO IST")

            legacy_mask = df["source_system"] == "legacy_pos"
            app_mask = df["source_system"] == "app"

            df["created_at_ist"] = pd.NaT

            df.loc[legacy_mask, "created_at_ist"] = (
                pd.to_datetime(
                    df.loc[legacy_mask, "created_at"],
                    utc=True
                )
                .dt.tz_convert("Asia/Kolkata")
                .dt.tz_localize(None)
            )

            df.loc[app_mask, "created_at_ist"] = pd.to_datetime(
                df.loc[app_mask, "created_at"]
            )

            show(
                df[
                    ["order_id", "source_system",
                     "created_at", "created_at_ist"]
                ].head(10).to_string(index=False)
            )

            # VERIFY REPEATED ORDER IDs

            business_columns = [
                "customer_id",
                "store_id",
                "rider_id",
                "city",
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

            repeated_orders = df[
                df.duplicated(subset="order_id", keep=False)
            ].copy()

            order_counts = repeated_orders.groupby("order_id").size()

            comparison = (
                repeated_orders.groupby("order_id")[business_columns]
                .nunique(dropna=False)
            )

            matching_groups = comparison.eq(1).all(axis=1)

            # Verify each group has one app and one legacy POS record
            source_check = (
                repeated_orders.groupby("order_id")["source_system"]
                .agg(list)
            )

            valid_source_groups = source_check.apply(
                lambda sources: sorted(sources) == ["app", "legacy_pos"]
            )

            show("\nCROSS-SYSTEM DUPLICATE VERIFICATION")

            show(f"Repeated order ID groups: {len(comparison)}")
            show(f"Groups with matching business details: {matching_groups.sum()}")
            show(f"Groups with conflicting business details: {(~matching_groups).sum()}")
            show(f"Groups with one app and one legacy POS: {valid_source_groups.sum()}")
            show(f"Groups with unexpected source combinations: {(~valid_source_groups).sum()}")

            # Only remove a duplicate when all checks pass
            verified_duplicate_ids = comparison.index[
                matching_groups
                & valid_source_groups
                & order_counts.eq(2)
            ]

            legacy_duplicate_mask = (
                df["order_id"].isin(verified_duplicate_ids)
                & (df["source_system"] == "legacy_pos")
            )

            before_cross_system_cleaning = len(df)

            cross_system_duplicates_removed = legacy_duplicate_mask.sum()

            df = df[~legacy_duplicate_mask].copy()

            show("\nCROSS-SYSTEM DUPLICATE CLEANING")
            show(f"Rows before cleaning: {before_cross_system_cleaning}")
            show(f"Verified legacy POS rows removed: {cross_system_duplicates_removed}")
            show(f"Rows after cleaning: {len(df)}")
            show(f"Remaining repeated order IDs: {df['order_id'].duplicated().sum()}")

            # TEST ORDER INVESTIGATION

            show("\nTEST ORDER INVESTIGATION")

            test_orders = df[df["is_test"] == True]

            show(f"Test order rows: {len(test_orders)}")
            show(f"Unique test order IDs: {test_orders['order_id'].nunique()}")
            show("\nTest order status distribution:")
            show(test_orders["status"].value_counts().to_string())

            # REMOVE TEST ORDERS

            before_test_cleaning = len(df)

            test_order_mask = df["is_test"] == True
            test_orders_removed = test_order_mask.sum()

            df = df[~test_order_mask].copy()

            show("\nTEST ORDER CLEANING")
            show(f"Rows before cleaning: {before_test_cleaning}")
            show(f"Test orders removed: {test_orders_removed}")
            show(f"Rows after cleaning: {len(df)}")
            show(f"Remaining test orders: {df['is_test'].sum()}")

            # FINAL ORDERS CLEANING SUMMARY

            total_duplicates_removed = (
                first_duplicates_removed
                + second_duplicates_removed
                + cross_system_duplicates_removed
            )

            show("\nFINAL ORDERS CLEANING SUMMARY")
            show(f"Original rows: {len(pd.read_csv(file_path))}")
            show(f"Duplicate rows removed: {total_duplicates_removed}")
            show(f"Test rows removed: {test_orders_removed}")
            show(f"Final cleaned rows: {len(df)}")

        # ----------------------------------------------------
        # DIMENSION DATASET CITY STANDARDIZATION
        # ----------------------------------------------------

        elif file_path.name in [
            "customers.csv",
            "stores.csv",
            "riders.csv"
        ]:

            show("\nCITY STANDARDIZATION")

            df = standardize_city(df)

            show(df["city"].value_counts().to_string())
            show(f"Unique cities: {df['city'].nunique()}")
            show(f"Missing city values: {df['city'].isna().sum()}")

        # ----------------------------------------------------
        # SAVE PROCESSED CSV
        # ----------------------------------------------------

        output_path = processed_folder / file_path.name

        df.to_csv(output_path, index=False)

        # Record processed inventory after cleaning
        processed_inventory.append(
            inventory_record(file_path.name, df)
        )

        show("\nPROCESSED DATASET")
        show(f"Saved to: {output_path}")
        show(f"Processed rows: {len(df)}")
        show(f"Processed columns: {len(df.columns)}")

    # --------------------------------------------------------
    # JSON FILES
    # --------------------------------------------------------

    elif file_path.suffix == ".json":

        with open(file_path, "r", encoding="utf-8") as json_file:
            data = json.load(json_file)

        show("\nJSON CONTENT:")
        show(json.dumps(data, indent=4))

    # --------------------------------------------------------
    # MARKDOWN FILES
    # --------------------------------------------------------

    elif file_path.suffix == ".md":

        content = file_path.read_text(encoding="utf-8")

        show("\nFILE CONTENT:")
        show(content)


# ============================================================
# STEP 5: SAVE INVENTORY REPORTS
# ============================================================

raw_inventory_df = pd.DataFrame(raw_inventory)
processed_inventory_df = pd.DataFrame(processed_inventory)

raw_inventory_df.to_csv(
    reports_folder / "data_inventory_raw_summary.csv",
    index=False
)

processed_inventory_df.to_csv(
    reports_folder / "data_inventory_processed_summary.csv",
    index=False
)

# Save detailed investigation and cleaning report
show("\nINVENTORY AND CLEANING COMPLETED!")

(reports_folder / "data_inventory_details.txt").write_text(
    "\n".join(report_lines),
    encoding="utf-8"
)

print("\nAll reports and processed datasets saved successfully.")

# ============================================================
# STEP 6: SAVE CLEANING METRICS FOR BUSINESS QUESTIONS
# ============================================================

cleaning_metrics = {
    "duplicate_rows_removed": int(total_duplicates_removed),
    "utc_stamped_raw_rows": int(raw_utc_rows),
    "test_rows_removed": int(test_orders_removed),
    "final_cleaned_order_rows": int(len(
        pd.read_csv(processed_folder / "orders.csv")
    ))
}

metrics_path = reports_folder / "cleaning_metrics.json"

with open(metrics_path, "w", encoding="utf-8") as file:
    json.dump(cleaning_metrics, file, indent=4)

print("\n========== CLEANING METRICS SAVED ==========")
print(json.dumps(cleaning_metrics, indent=4))
print(f"\nSaved to: {metrics_path}")
