
import sqlite3
import pandas as pd
import json
import re
from pathlib import Path

# ============================================================
# ZIPTTO NIGHT OWL
# AUTOMATED BUSINESS QUESTIONS RUNNER: Q1-Q12
# ============================================================

PROJECT_FOLDER = Path(__file__).resolve().parent.parent

DATABASE_PATH = PROJECT_FOLDER / "data" / "processed" / "zippto.db"
SQL_FILE = PROJECT_FOLDER / "sql" / "business_questions.sql"
CLEANING_METRICS_FILE = PROJECT_FOLDER / "reports" / "cleaning_metrics.json"

OUTPUT_FOLDER = PROJECT_FOLDER / "reports" / "business_questions"

QUESTION_TEXT = {
    1: "Total delivered orders across all 16 weeks",
    2: "Net GMV by city since launch",
    3: "Percentage of delivered orders that are night orders",
    4: "Average order value - Night vs Day",
    5: "On-time delivery percentage - Night vs Day",
    6: "Contribution margin per order - Night vs Day",
    7: "City with the most negative contribution per night order",
    8: "Night repeat rate",
    9: "Refund rate - Night vs Day",
    10: "Number of duplicate order rows removed",
    11: "Number of raw rows explicitly stamped UTC",
    12: "Night orders per assigned user - Free Delivery vs Control"
}


# ============================================================
# STEP 1: CHECK REQUIRED FILES
# ============================================================

print("\n" + "=" * 65)
print("ZIPPTO NIGHT OWL - AUTOMATED BUSINESS QUESTIONS")
print("=" * 65)

required_files = [
    DATABASE_PATH,
    SQL_FILE,
    CLEANING_METRICS_FILE
]

for file_path in required_files:
    if not file_path.exists():
        raise FileNotFoundError(
            f"Required file not found: {file_path}"
        )

print("\nAll required input files found.")


# ============================================================
# STEP 2: READ SQL FILE AND IDENTIFY QUESTION SECTIONS
# ============================================================

sql_text = SQL_FILE.read_text(encoding="utf-8")
sql_lines = sql_text.splitlines()

question_sections = {}
current_question = None

for line in sql_lines:
    match = re.match(r"^\s*--\s*Q(\d+):", line)

    if match:
        current_question = int(match.group(1))
        question_sections[current_question] = []
        continue

    if current_question is not None:
        question_sections[current_question].append(line)

print("\nQuestion sections identified:", sorted(question_sections))


# ============================================================
# STEP 3: EXTRACT SQL FROM EACH QUESTION SECTION
# ============================================================

def extract_query(section_lines):
    query_lines = []
    query_started = False

    for line in section_lines:
        cleaned_line = line.strip()

        # Remove the leading SQL comment prefix.
        if cleaned_line.startswith("--"):
            cleaned_line = cleaned_line[2:]
            if cleaned_line.startswith(" "):
                cleaned_line = cleaned_line[1:]

        cleaned_line = cleaned_line.rstrip()

        if not query_started:
            if re.match(r"^(WITH|SELECT)\b", cleaned_line, re.IGNORECASE):
                query_started = True
            else:
                continue

        query_lines.append(cleaned_line)

        if ";" in cleaned_line:
            break

    if not query_started:
        return None

    query = "\n".join(query_lines).strip()

    if not query.endswith(";"):
        raise ValueError(
            "An SQL query was found without a terminating semicolon."
        )

    return query


# ============================================================
# STEP 4: EXECUTE Q1-Q9 AND Q12
# ============================================================

OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

summary_rows = []

connection = sqlite3.connect(DATABASE_PATH)

try:
    print("\n========== EXECUTING SQL QUESTIONS ==========\n")

    for question_number in list(range(1, 10)) + [12]:

        if question_number not in question_sections:
            raise ValueError(
                f"Q{question_number} section not found in SQL file."
            )

        query = extract_query(
            question_sections[question_number]
        )

        if query is None:
            raise ValueError(
                f"No SQL query found for Q{question_number}."
            )

        result = pd.read_sql_query(query, connection)

        output_file = (
            OUTPUT_FOLDER /
            f"Q{question_number}_result.csv"
        )

        result.to_csv(output_file, index=False)

        answer = json.dumps(
            result.to_dict(orient="records"),
            default=str,
            ensure_ascii=False
        )

        summary_rows.append({
            "question_number": f"Q{question_number}",
            "question": QUESTION_TEXT[question_number],
            "answer": answer,
            "source": "business_questions.sql"
        })

        print(f"Q{question_number} executed successfully.")
        print(f"Rows returned: {len(result)}")
        print(f"Saved: {output_file.name}\n")

finally:
    connection.close()


# ============================================================
# STEP 5: LOAD Q10 AND Q11 FROM CLEANING METRICS
# ============================================================

print("\n========== ADDING CLEANING RESULTS ==========\n")

with open(CLEANING_METRICS_FILE, "r", encoding="utf-8") as file:
    cleaning_metrics = json.load(file)

required_metrics = [
    "duplicate_rows_removed",
    "utc_stamped_raw_rows"
]

for metric in required_metrics:
    if metric not in cleaning_metrics:
        raise ValueError(
            f"Required cleaning metric missing: {metric}"
        )

cleaning_questions = {
    10: (
        "duplicate_rows_removed",
        "Duplicate order rows removed"
    ),
    11: (
        "utc_stamped_raw_rows",
        "Raw rows explicitly stamped UTC"
    )
}

for question_number, (metric_key, metric_name) in cleaning_questions.items():

    metric_value = int(cleaning_metrics[metric_key])

    result = pd.DataFrame([{
        "metric": metric_name,
        "value": metric_value
    }])

    output_file = (
        OUTPUT_FOLDER /
        f"Q{question_number}_result.csv"
    )

    result.to_csv(output_file, index=False)

    answer = json.dumps(
        result.to_dict(orient="records"),
        ensure_ascii=False
    )

    summary_rows.append({
        "question_number": f"Q{question_number}",
        "question": QUESTION_TEXT[question_number],
        "answer": answer,
        "source": "reports/cleaning_metrics.json"
    })

    print(f"Q{question_number} added successfully.")
    print(f"Answer: {metric_value:,}")
    print(f"Saved: {output_file.name}\n")


# ============================================================
# STEP 6: CREATE CONSOLIDATED Q1-Q12 ANSWER TABLE
# ============================================================

summary_df = pd.DataFrame(summary_rows)

summary_df["sort_order"] = (
    summary_df["question_number"]
    .str.replace("Q", "", regex=False)
    .astype(int)
)

summary_df = (
    summary_df
    .sort_values("sort_order")
    .drop(columns=["sort_order"])
    .reset_index(drop=True)
)

summary_file = OUTPUT_FOLDER / "business_questions_summary.csv"

summary_df.to_csv(summary_file, index=False)


# ============================================================
# STEP 7: FINAL VERIFICATION
# ============================================================

print("\n" + "=" * 65)
print("BUSINESS QUESTIONS OUTPUT VERIFICATION")
print("=" * 65)

expected_files = [
    OUTPUT_FOLDER / f"Q{i}_result.csv"
    for i in range(1, 13)
]

expected_files.append(summary_file)

for file_path in expected_files:
    if not file_path.exists():
        raise FileNotFoundError(
            f"Expected output missing: {file_path}"
        )

    if file_path.stat().st_size == 0:
        raise ValueError(
            f"Output file is empty: {file_path}"
        )

    print(f"Verified: {file_path.name}")

if len(summary_df) != 12:
    raise ValueError(
        f"Expected 12 answers, found {len(summary_df)}."
    )

print("\nTotal questions answered:", len(summary_df))
print("Individual result files: 12")
print("Consolidated answer file: 1")

print("\nOutput folder:")
print(OUTPUT_FOLDER)

print("\n" + "=" * 65)
print("ALL 12 BUSINESS QUESTIONS COMPLETED SUCCESSFULLY!")
print("=" * 65)
