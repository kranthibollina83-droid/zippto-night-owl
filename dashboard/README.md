# Zippto Night Owl
### Night-Time Delivery Analytics, Unit Economics & Free-Delivery Experiment

**Project:** India AI Open – Round 2 | Data Analyst (Gen AI) | Build  
**Author:** Bollina Kranthi  
**Analysis period:** 28 September–22 November 2026  
**Night window:** 12:00 AM–before 4:00 AM IST

Zippto Night Owl evaluates whether grocery delivery between midnight and 4 AM is financially sustainable and whether free delivery improves customer behaviour without damaging contribution. The project combines data cleaning, SQL business analysis, unit economics, statistical experimentation and a Power BI dashboard.

## Project links

- **Final project report:** [Open the Google Docs report](https://docs.google.com/document/d/1_pQrrT-2mqZLqnjVNeFXEIK9O1T_8WXH/edit?usp=sharing)
- **Power BI dashboard:** [Open the interactive dashboard](https://app.powerbi.com/links/BsB1k8W_OY?ctid=ebbbcd62-c0a9-46ff-a92c-5f2300087164&pbi_source=linkShare&bookmarkGuid=9e09cbec-bb02-4376-acc4-6db25c70b995)

> Before submission, check that both links open for a viewer who is not signed in with your account. Adjust sharing permissions if required.

## Business problem

Zippto operates in Bengaluru, Mumbai, Gurugram and Hyderabad. This project addresses two questions:

1. Do midnight-to-4 AM deliveries generate positive contribution after rider, packaging and allocated store-night costs?
2. Does free delivery generate enough additional customer activity to justify its impact on revenue and contribution?

## Key findings

| Measure | Result |
|---|---:|
| Cleaned delivered orders across the supplied 16-week dataset | 316,981 |
| Delivered orders since launch | 173,726 |
| Night orders since launch | 29,343 (16.89%) |
| Night contribution per order, after allocated store-night cost | **−₹21.52** |
| Day contribution per order | **+₹97.17** |
| Night on-time delivery | 80.31% |
| Day on-time delivery | 66.58% |
| Free-delivery lift in night orders per assigned user | +14.86% |
| Change in variable contribution per assigned user | **−₹12.48** |
| Week 8 order-frequency lift | −0.03% |

**Business recommendation:** Do not roll out free delivery universally. Improve night-time unit economics, review store and rider costs, and test only targeted promotions with contribution guardrails.

*Note: Experiment variable contribution per assigned user excludes fixed store-night costs. It is different from fully allocated night contribution per order.*

## Project features

- Raw-data inventory and cleaning, including duplicate and test-order removal.
- City-name standardisation and timestamp normalisation to IST.
- Refund linkage and raw-data quality audits.
- Python pipeline and SQLite database creation with row-count validation.
- SQL analysis answering all 12 required business questions.
- City- and hour-band-level unit economics.
- Free-delivery experiment analysis, including assignment and baseline checks, statistical tests, confidence intervals, city-level checks and weekly trends.
- Three-page Power BI dashboard: Business Overview, Night Operations and Experiment Analysis.
- CFO memo, final report and AI-use disclosure.

## Tools and technologies

Python, pandas, NumPy, SciPy, SQLite, SQL, Power BI and Visual Studio Code.

## Repository structure

```text
zippto-night-owl/
├── data/
│   ├── raw/                  # Add the supplied source data here
│   └── processed/            # Cleaned CSV outputs
├── dashboard/
│   ├── Zippto_Night_Owl_Dashboard.pbix
│   ├── AI_USAGE.md
│   └── README.md
├── reports/
│   ├── business_questions/   # Q1–Q12 outputs and query traceability
│   ├── experiment/           # Experiment and weekly analysis outputs
│   ├── unit_economics/       # City/hour-band unit economics
│   ├── Zippto_Night_Owl_Report.pdf
│   └── CFO_Memo_One_Page.pdf
├── sql/
│   ├── SQL_Appendix.sql
│   ├── unit_economics_hour_band_city.sql
│   └── experiment_analysis.sql
├── src/                      # Data cleaning, database and analysis scripts
├── main.py                   # Runs the analysis pipeline
├── requirements.txt
└── README.md
```

## Getting started

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd zippto-night-owl
```

### 2. Create and activate a virtual environment

**Windows PowerShell**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Add the source dataset

The original raw order dataset is not included in this repository. Add the files supplied with the project brief to `data/raw/`, keeping the original filenames and folder layout expected by the scripts. Refer to `data/raw/DATASET_README.md` and `data/raw/questions.md` for the data notes and required questions.

### 5. Run the pipeline

From the repository root:

```bash
python main.py
```

The pipeline runs data inventory and cleaning, SQLite loading and validation, Q1–Q12 business-question analysis, M2 city/hour-band unit economics and experiment analysis. Generated processed data and analysis outputs are saved in the project folders.

## Power BI dashboard

The PBIX file is located at `dashboard/Zippto_Night_Owl_Dashboard.pbix`.

It contains three pages:

1. **Business Overview** – overall orders, GMV, AOV, contribution and city comparisons.
2. **Night Operations** – night-time performance by city and hour.
3. **Experiment Analysis** – control versus free-delivery results and weekly order-frequency trends.

Use the online dashboard link in the Project links section above.

## Important definitions

- **Night:** orders placed from 00:00 up to but not including 04:00 IST.
- **Since launch:** orders placed on or after 28 September 2026, 00:00 IST.
- **Analysis end date:** 22 November 2026. The validated data contains no delivered orders after this date; the fixed-cost analysis therefore uses 56 calendar nights.
- **Net revenue:** `0.22 × (GMV − discount) + delivery fee`.
- **Variable contribution:** net revenue minus rider cost and ₹7 packaging per delivered order.
- **Fully allocated night contribution:** variable contribution less ₹2,300 per enabled store per calendar night. The analysis uses 16 enabled stores over 56 nights, giving ₹2,060,800 in fixed night store cost.

## Data quality and validation

The cleaning process started with 340,249 raw order rows. It removed 3,702 duplicate rows and 900 test orders, standardised 13 raw city labels into four cities, converted 102,224 UTC-stamped timestamps to IST for analysis, and retained linked negative refund rows for refund and net-GMV calculations.

The processed CSV-to-SQLite row counts were checked. The report documents the cleaning decisions, database validation, all 12 business-question answers, experiment results and AI-use verification.

## AI use and verification

AI assistance was used to help break down the task, explain and debug code, interpret statistical outputs and improve report wording. Scripts were run and outputs were checked against CSV and SQLite row counts, SQL results, experiment outputs and timestamp audits. An earlier fixed-cost calculation using 57 nights was corrected to the validated 56-night period.

See `dashboard/AI_USAGE.md` for the detailed disclosure.

## Project documentation

- [Final project report](https://docs.google.com/document/d/1_pQrrT-2mqZLqnjVNeFXEIK9O1T_8WXH/edit?usp=sharing)
- [Power BI dashboard](https://app.powerbi.com/links/BsB1k8W_OY?ctid=ebbbcd62-c0a9-46ff-a92c-5f2300087164&pbi_source=linkShare&bookmarkGuid=9e09cbec-bb02-4376-acc4-6db25c70b995)
- `sql/SQL_Appendix.sql` – executable SQL appendix for the business questions.
- `reports/` – saved business-question, unit-economics and experiment outputs.

## Author

**Bollina Kranthi**  
Zippto Night Owl Project  
India AI Open – Round 2 | Data Analyst (Gen AI) | Build
