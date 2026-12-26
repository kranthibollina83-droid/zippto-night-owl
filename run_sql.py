
import sqlite3
import pandas as pd
from pathlib import Path

# Project paths
project_folder = Path(__file__).resolve().parent.parent
database_path = project_folder / "data" / "processed" / "zippto.db"
sql_file = project_folder / "sql" / "business_questions.sql"

# Check files exist
if not database_path.exists():
    raise FileNotFoundError(f"Database not found: {database_path}")

if not sql_file.exists():
    raise FileNotFoundError(f"SQL file not found: {sql_file}")

# Execute the active SQL query
connection = sqlite3.connect(database_path)

try:
    query = sql_file.read_text(encoding="utf-8")

    result = pd.read_sql_query(query, connection)

    print("\n========== BUSINESS QUESTIONS RESULTS ==========\n")
    print(result.to_string(index=False))

finally:
    connection.close()
