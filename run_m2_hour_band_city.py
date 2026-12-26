
import sqlite3
import pandas as pd
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent.parent

DB_PATH = PROJECT_FOLDER / "data" / "processed" / "zippto.db"
SQL_PATH = PROJECT_FOLDER / "sql" / "unit_economics_hour_band_city.sql"
OUTPUT_FOLDER = PROJECT_FOLDER / "reports" / "unit_economics"

OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

connection = sqlite3.connect(DB_PATH)

try:
    query = SQL_PATH.read_text(encoding="utf-8")

    result = pd.read_sql_query(query, connection)

    output_path = OUTPUT_FOLDER / "city_hour_band_unit_economics.csv"
    result.to_csv(output_path, index=False)

    print("\n========== M2: CITY-WISE HOUR-BAND ECONOMICS ==========\n")
    print(result.to_string(index=False))

    print("\nOutput saved:", output_path)
    print("\nNumber of result rows:", len(result))

    print("\n========== NIGHT STORE COST CHECK ==========")
    print(
        result.groupby("hour_band")["store_cost"]
        .sum()
        .to_string()
    )

finally:
    connection.close()
