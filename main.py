
import subprocess
import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent

SCRIPTS = [
    (
        "STEP 1: DATA CLEANING AND INVENTORY",
        PROJECT_FOLDER / "src" / "data_inventory.py"
    ),
    (
        "STEP 2: DATABASE LOADING",
        PROJECT_FOLDER / "src" / "load_to_sqlite.py"
    ),
    (
        "STEP 3: AUTOMATED BUSINESS QUESTIONS Q1-Q12",
        PROJECT_FOLDER / "src" / "run_all_business_questions.py"
    ),
    (
        "STEP 4: EXPERIMENT ANALYSIS",
        PROJECT_FOLDER / "src" / "experiment_analysis.py"
    ),
]


def run_script(step_name, script_path):
    print("\n" + "=" * 70, flush=True)
    print(step_name, flush=True)
    print("=" * 70, flush=True)

    if not script_path.exists():
        raise FileNotFoundError(
            f"Required script not found: {script_path}"
        )

    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=PROJECT_FOLDER
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"{step_name} failed. Remaining steps stopped."
        )

    print(f"\n{step_name} completed successfully!", flush=True)


def main():
    print("\n" + "=" * 70)
    print("WELCOME TO ZIPPTO NIGHT OWL")
    print("DATA ANALYST HACKATHON PROJECT")
    print("=" * 70)

    try:
        for step_name, script_path in SCRIPTS:
            run_script(step_name, script_path)

        print("\n" + "=" * 70)
        print("ZIPPTO NIGHT OWL PIPELINE COMPLETED SUCCESSFULLY!")
        print("All four major project stages completed.")
        print("=" * 70)

    except Exception as error:
        print("\n" + "!" * 70)
        print("PROJECT EXECUTION FAILED")
        print(f"Reason: {error}")
        print("!" * 70)
        sys.exit(1)


if __name__ == "__main__":
    main()
