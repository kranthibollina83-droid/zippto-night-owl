
import sqlite3
import pandas as pd
from pathlib import Path

# ============================================================
# 1. PROJECT PATHS
# ============================================================

project_folder = Path(__file__).resolve().parent.parent
processed_folder = project_folder / "data" / "processed"
database_path = processed_folder / "zippto.db"

csv_files = [
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv"
]

# ============================================================
# 2. CHECK WHETHER ALL CSV FILES EXIST
# ============================================================

print("\n========== CHECKING PROCESSED CSV FILES ==========\n")

for file_name in csv_files:
    file_path = processed_folder / file_name

    if not file_path.exists():
        raise FileNotFoundError(
            f"Required CSV file not found: {file_path}"
        )

    print(f"Found: {file_name}")

# ============================================================
# 3. LOAD CSV FILES INTO SQLITE
# ============================================================

connection = sqlite3.connect(database_path)

try:
    print("\n========== LOADING DATABASE TABLES ==========\n")

    for file_name in csv_files:

        file_path = processed_folder / file_name
        table_name = file_path.stem

        # Read cleaned CSV
        df = pd.read_csv(file_path)

        csv_row_count = len(df)

        # Replace existing table with cleaned data
        df.to_sql(
            table_name,
            connection,
            if_exists="replace",
            index=False
        )

        # Verify actual SQLite row count
        database_row_count = connection.execute(
            f'SELECT COUNT(*) FROM "{table_name}"'
        ).fetchone()[0]

        print(f"Table: {table_name}")
        print(f"CSV rows: {csv_row_count}")
        print(f"Database rows: {database_row_count}")

        if csv_row_count == database_row_count:
            print("Status: PASSED\n")
        else:
            raise ValueError(
                f"Row count mismatch in table: {table_name}"
            )

    # ========================================================
    # 4. VERIFY DATABASE TABLES
    # ========================================================

    print("\n========== DATABASE TABLE VERIFICATION ==========\n")

    tables = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """).fetchall()

    for (table_name,) in tables:
        print(f"Found table: {table_name}")

    if len(tables) != len(csv_files):
        raise ValueError(
            "Expected 6 database tables, "
            f"but found {len(tables)}."
        )

    print("\nAll six tables verified successfully!")

finally:
    connection.close()

print("\nDatabase loading and verification completed!")
print(f"Database location: {database_path}")
