
import sqlite3
import pandas as pd
import numpy as np
from pathlib import Path
from scipy import stats
from scipy.stats import norm

# ============================================================
# ZIPTTO NIGHT OWL
# COMPLETE EXPERIMENT STATISTICAL ANALYSIS
# ============================================================

# 1. SETTINGS
# ============================================================

PROJECT_FOLDER = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_FOLDER / "data" / "processed" / "zippto.db"

LAUNCH_DATE = pd.Timestamp("2026-09-28 00:00:00")
ANALYSIS_END_DATE = pd.Timestamp("2026-11-23 00:00:00")

GROSS_MARGIN_RATE = 0.22
PACKAGING_COST = 7
BOOTSTRAP_SAMPLES = 5000
RANDOM_SEED = 42
ALPHA = 0.05

rng = np.random.default_rng(RANDOM_SEED)


# 2. HELPER FUNCTIONS
# ============================================================

def bootstrap_mean_difference(control, treatment, samples=BOOTSTRAP_SAMPLES):
    """Bootstrap treatment minus control mean, resampling customers."""

    control = np.asarray(control, dtype=float)
    treatment = np.asarray(treatment, dtype=float)

    differences = np.empty(samples)

    for i in range(samples):
        c = rng.choice(control, size=len(control), replace=True)
        t = rng.choice(treatment, size=len(treatment), replace=True)

        differences[i] = np.mean(t) - np.mean(c)

    return np.percentile(differences, [2.5, 97.5])


def welch_test(control, treatment):
    """Welch's independent two-sample t-test."""

    return stats.ttest_ind(
        treatment,
        control,
        equal_var=False,
        alternative="two-sided"
    )


def standardized_mean_difference(control, treatment):
    """Calculate pooled-standard-deviation SMD."""

    control = np.asarray(control, dtype=float)
    treatment = np.asarray(treatment, dtype=float)

    control = control[~np.isnan(control)]
    treatment = treatment[~np.isnan(treatment)]

    n1 = len(control)
    n2 = len(treatment)

    if n1 < 2 or n2 < 2:
        return np.nan

    pooled_variance = (
        (n1 - 1) * np.var(control, ddof=1)
        + (n2 - 1) * np.var(treatment, ddof=1)
    ) / (n1 + n2 - 2)

    if pooled_variance == 0:
        return np.nan

    return (np.mean(treatment) - np.mean(control)) / np.sqrt(
        pooled_variance
    )


def holm_adjust(p_values):
    """Holm-Bonferroni correction for multiple hypothesis tests."""

    p_values = np.asarray(p_values, dtype=float)
    n = len(p_values)

    order = np.argsort(p_values)
    adjusted = np.empty(n)

    running_max = 0

    for rank, original_index in enumerate(order):
        adjusted_value = (n - rank) * p_values[original_index]
        running_max = max(running_max, adjusted_value)
        adjusted[original_index] = min(running_max, 1.0)

    return adjusted


def welch_confidence_interval(control, treatment):
    """95% Welch confidence interval for treatment-control mean difference."""

    control = np.asarray(control, dtype=float)
    treatment = np.asarray(treatment, dtype=float)

    n1 = len(control)
    n2 = len(treatment)

    mean_difference = np.mean(treatment) - np.mean(control)

    v1 = np.var(control, ddof=1) / n1
    v2 = np.var(treatment, ddof=1) / n2

    standard_error = np.sqrt(v1 + v2)

    df = (v1 + v2) ** 2 / (
        (v1 ** 2 / (n1 - 1))
        + (v2 ** 2 / (n2 - 1))
    )

    critical_value = stats.t.ppf(0.975, df)

    return (
        mean_difference - critical_value * standard_error,
        mean_difference + critical_value * standard_error
    )


# 3. LOAD DATABASE
# ============================================================

print("\n========== LOADING DATABASE TABLES ==========")

connection = sqlite3.connect(DATABASE_PATH)

orders = pd.read_sql_query("SELECT * FROM orders", connection)
customers = pd.read_sql_query("SELECT * FROM customers", connection)
assignments = pd.read_sql_query(
    "SELECT * FROM experiment_assignment", connection
)
rider_costs = pd.read_sql_query(
    "SELECT * FROM cost_rider_by_hour", connection
)

connection.close()

print("Orders loaded:", len(orders))
print("Customers loaded:", len(customers))
print("Experiment assignments loaded:", len(assignments))
print("Rider cost records loaded:", len(rider_costs))


# 4. VALIDATE INPUT DATA
# ============================================================

print("\n========== BASIC DATA VALIDATION ==========")

assert assignments["customer_id"].is_unique
assert assignments["customer_id"].notna().all()
assert assignments["experiment_group"].notna().all()

assert set(assignments["experiment_group"].unique()) == {
    "control", "free_delivery"
}

assert orders["order_id"].is_unique

assert set(assignments["customer_id"]) == set(customers["customer_id"])

print("Unique customer assignments: PASSED")
print("Missing assignment information: PASSED")
print("Experiment group validation: PASSED")
print("Customer matching: PASSED")
print("Unique cleaned order IDs: PASSED")


# 5. PREPARE ORDER DATA
# ============================================================

orders["created_at_ist"] = pd.to_datetime(
    orders["created_at_ist"], errors="coerce"
)

for column in [
    "gmv", "discount", "delivery_fee",
    "delivered_minutes", "promised_minutes"
]:
    orders[column] = pd.to_numeric(
        orders[column], errors="coerce"
    )

orders["discount"] = orders["discount"].fillna(0)
orders["delivery_fee"] = orders["delivery_fee"].fillna(0)

orders["order_hour"] = orders["created_at_ist"].dt.hour

orders["is_night"] = orders["order_hour"].between(0, 3)

delivered_orders = orders[
    orders["status"].eq("DELIVERED")
].copy()

post_launch_night = delivered_orders[
    (delivered_orders["created_at_ist"] >= LAUNCH_DATE)
    & (delivered_orders["created_at_ist"] < ANALYSIS_END_DATE)
    & (delivered_orders["is_night"])
].copy()

pre_launch_orders = delivered_orders[
    delivered_orders["created_at_ist"] < LAUNCH_DATE
].copy()

print("\n========== ORDER PERIOD VALIDATION ==========")

print("Delivered orders:", len(delivered_orders))
print("Pre-launch delivered orders:", len(pre_launch_orders))
print("Post-launch night delivered orders:", len(post_launch_night))

assert post_launch_night["order_hour"].between(0, 3).all()
assert post_launch_night["created_at_ist"].ge(LAUNCH_DATE).all()
assert post_launch_night["created_at_ist"].lt(
    ANALYSIS_END_DATE
).all()


# 6. NET REVENUE AND VARIABLE CONTRIBUTION
# ============================================================

post_launch_night = post_launch_night.merge(
    rider_costs,
    left_on="order_hour",
    right_on="hour",
    how="left",
    validate="many_to_one"
)

assert post_launch_night["rider_cost_per_order"].notna().all()

post_launch_night["net_revenue"] = (
    GROSS_MARGIN_RATE
    * (post_launch_night["gmv"] - post_launch_night["discount"])
    + post_launch_night["delivery_fee"]
)

post_launch_night["variable_contribution"] = (
    post_launch_night["net_revenue"]
    - post_launch_night["rider_cost_per_order"]
    - PACKAGING_COST
)


# 7. CUSTOMER-LEVEL BASELINE DATA
# ============================================================

baseline_metrics = (
    pre_launch_orders
    .groupby("customer_id")
    .agg(
        pre_launch_orders=("order_id", "count"),
        pre_launch_gmv=("gmv", "sum")
    )
    .reset_index()
)

customer_data = assignments.merge(
    customers[["customer_id", "city"]],
    on="customer_id",
    how="left",
    validate="one_to_one"
)

customer_data = customer_data.merge(
    baseline_metrics,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

customer_data["pre_launch_orders"] = (
    customer_data["pre_launch_orders"].fillna(0)
)

customer_data["pre_launch_gmv"] = (
    customer_data["pre_launch_gmv"].fillna(0)
)

customer_data["ordered_before_launch"] = (
    customer_data["pre_launch_orders"] > 0
).astype(int)


# 8. CUSTOMER-LEVEL POST-LAUNCH DATA
# ============================================================

post_metrics = (
    post_launch_night
    .groupby("customer_id")
    .agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_discount=("discount", "sum"),
        night_delivery_fees=("delivery_fee", "sum"),
        night_net_revenue=("net_revenue", "sum"),
        night_variable_contribution=(
            "variable_contribution", "sum"
        )
    )
    .reset_index()
)

customer_data = customer_data.merge(
    post_metrics,
    on="customer_id",
    how="left",
    validate="one_to_one"
)

zero_fill = [
    "night_orders", "night_gmv", "night_discount",
    "night_delivery_fees", "night_net_revenue",
    "night_variable_contribution"
]

customer_data[zero_fill] = customer_data[zero_fill].fillna(0)

customer_data["ordered_after_launch"] = (
    customer_data["night_orders"] > 0
).astype(int)

customer_data["customer_night_aov"] = np.where(
    customer_data["night_orders"] > 0,
    customer_data["night_gmv"] / customer_data["night_orders"],
    np.nan
)


# 9. VALIDATE CUSTOMER DATASET
# ============================================================

print("\n========== CUSTOMER-LEVEL VALIDATION ==========")

print("Total assigned customers:", len(customer_data))
print("Unique assigned customers:", customer_data["customer_id"].nunique())

print(
    "Customers with zero night orders:",
    (customer_data["night_orders"] == 0).sum()
)

print(
    "Customers with at least one night order:",
    (customer_data["night_orders"] > 0).sum()
)

assert len(customer_data) == len(assignments)
assert customer_data["customer_id"].is_unique
assert customer_data["night_orders"].sum() == len(post_launch_night)

print("Customer-level dataset validation: PASSED")


# 10. GROUP SUMMARY
# ============================================================

group_summary = (
    customer_data
    .groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),
        customers_who_ordered=("ordered_after_launch", "sum"),
        total_night_orders=("night_orders", "sum"),
        total_gmv=("night_gmv", "sum"),
        total_net_revenue=("night_net_revenue", "sum"),
        total_variable_contribution=(
            "night_variable_contribution", "sum"
        ),
        pre_launch_customers_ordered=("ordered_before_launch", "sum"),
        pre_launch_orders=("pre_launch_orders", "sum"),
        pre_launch_gmv=("pre_launch_gmv", "sum")
    )
    .reset_index()
)

group_summary["night_conversion_pct"] = (
    100 * group_summary["customers_who_ordered"]
    / group_summary["assigned_users"]
)

group_summary["night_orders_per_user"] = (
    group_summary["total_night_orders"]
    / group_summary["assigned_users"]
)

group_summary["night_aov"] = (
    group_summary["total_gmv"]
    / group_summary["total_night_orders"]
)

group_summary["gmv_per_assigned_user"] = (
    group_summary["total_gmv"]
    / group_summary["assigned_users"]
)

group_summary["net_revenue_per_user"] = (
    group_summary["total_net_revenue"]
    / group_summary["assigned_users"]
)

group_summary["variable_contribution_per_user"] = (
    group_summary["total_variable_contribution"]
    / group_summary["assigned_users"]
)

group_summary["pre_launch_conversion_pct"] = (
    100 * group_summary["pre_launch_customers_ordered"]
    / group_summary["assigned_users"]
)

group_summary["pre_launch_orders_per_user"] = (
    group_summary["pre_launch_orders"]
    / group_summary["assigned_users"]
)

group_summary["pre_launch_gmv_per_user"] = (
    group_summary["pre_launch_gmv"]
    / group_summary["assigned_users"]
)

group_summary["pre_launch_aov"] = (
    group_summary["pre_launch_gmv"]
    / group_summary["pre_launch_orders"].replace(0, np.nan)
)

print("\n========== EXPERIMENT GROUP SUMMARY ==========")

print(group_summary.round(4).to_string(index=False))


# 11. BASELINE BALANCE AND SMD
# ============================================================

print("\n========== BASELINE BALANCE AND SMD ==========")

control = customer_data[
    customer_data["experiment_group"] == "control"
]

treatment = customer_data[
    customer_data["experiment_group"] == "free_delivery"
]

baseline_variables = {
    "Pre-launch conversion": "ordered_before_launch",
    "Pre-launch orders/user": "pre_launch_orders",
    "Pre-launch GMV/user": "pre_launch_gmv",
}

baseline_results = []

for label, column in baseline_variables.items():

    c = control[column].to_numpy()
    t = treatment[column].to_numpy()

    smd = standardized_mean_difference(c, t)

    baseline_results.append({
        "metric": label,
        "control_mean": np.mean(c),
        "treatment_mean": np.mean(t),
        "difference": np.mean(t) - np.mean(c),
        "SMD": smd,
        "absolute_SMD": abs(smd)
    })

# Pre-launch AOV among customers with at least one pre-launch order.
c_aov = (
    control.loc[control["pre_launch_orders"] > 0, "pre_launch_gmv"]
    / control.loc[control["pre_launch_orders"] > 0, "pre_launch_orders"]
)

t_aov = (
    treatment.loc[
        treatment["pre_launch_orders"] > 0, "pre_launch_gmv"
    ]
    / treatment.loc[
        treatment["pre_launch_orders"] > 0, "pre_launch_orders"
    ]
)

aov_smd = standardized_mean_difference(c_aov, t_aov)

baseline_results.append({
    "metric": "Pre-launch customer AOV",
    "control_mean": c_aov.mean(),
    "treatment_mean": t_aov.mean(),
    "difference": t_aov.mean() - c_aov.mean(),
    "SMD": aov_smd,
    "absolute_SMD": abs(aov_smd)
})

baseline_results = pd.DataFrame(baseline_results)

print(baseline_results.round(4).to_string(index=False))

print("\nSMD interpretation:")
print("Absolute SMD below 0.10 generally indicates small imbalance.")


# 12. CONVERSION TEST
# ============================================================

print("\n========== NIGHT CUSTOMER CONVERSION TEST ==========")

c_success = int(control["ordered_after_launch"].sum())
t_success = int(treatment["ordered_after_launch"].sum())

c_total = len(control)
t_total = len(treatment)

c_conversion = c_success / c_total
t_conversion = t_success / t_total

conversion_difference = t_conversion - c_conversion

pooled = (c_success + t_success) / (c_total + t_total)

se = np.sqrt(
    pooled * (1 - pooled) * (1 / c_total + 1 / t_total)
)

z_stat = conversion_difference / se
conversion_p = 2 * norm.sf(abs(z_stat))

print(f"Control conversion: {c_conversion * 100:.2f}%")
print(f"Treatment conversion: {t_conversion * 100:.2f}%")
print(f"Difference: {conversion_difference * 100:.2f} percentage points")
print(f"Z-statistic: {z_stat:.4f}")
print(f"P-value: {conversion_p:.6f}")

if conversion_p < ALPHA:
    print("Result: Statistically significant.")
else:
    print("Result: NOT statistically significant.")


# 13. NIGHT ORDER FREQUENCY TEST
# ============================================================

print("\n========== NIGHT ORDER FREQUENCY TEST ==========")

c_orders = control["night_orders"].to_numpy()
t_orders = treatment["night_orders"].to_numpy()

c_frequency = np.mean(c_orders)
t_frequency = np.mean(t_orders)

frequency_difference = t_frequency - c_frequency

frequency_test = welch_test(c_orders, t_orders)

frequency_ci = bootstrap_mean_difference(c_orders, t_orders)

print(f"Control orders/customer: {c_frequency:.4f}")
print(f"Treatment orders/customer: {t_frequency:.4f}")
print(f"Difference: {frequency_difference:.4f}")
print(f"Lift: {frequency_difference / c_frequency * 100:.2f}%")
print(f"Welch t-statistic: {frequency_test.statistic:.4f}")
print(f"P-value: {frequency_test.pvalue:.12g}")
print(
    f"Bootstrap 95% CI: "
    f"[{frequency_ci[0]:.4f}, {frequency_ci[1]:.4f}]"
)

print(
    "Result:",
    "Significant increase."
    if frequency_test.pvalue < ALPHA
    else "Not statistically significant."
)


# 14. AOV TEST - CUSTOMER-LEVEL CLUSTER BOOTSTRAP
# ============================================================

print("\n========== NIGHT AOV TEST ==========")

# The estimand is pooled AOV:
# total GMV / total delivered orders.
# Resample customers, retaining each customer's GMV and order count.

c_gmv = control["night_gmv"].to_numpy()
t_gmv = treatment["night_gmv"].to_numpy()

c_count = control["night_orders"].to_numpy()
t_count = treatment["night_orders"].to_numpy()

c_aov = c_gmv.sum() / c_count.sum()
t_aov = t_gmv.sum() / t_count.sum()

aov_difference = t_aov - c_aov

aov_bootstrap = np.empty(BOOTSTRAP_SAMPLES)

for i in range(BOOTSTRAP_SAMPLES):

    ci = rng.integers(0, len(c_gmv), len(c_gmv))
    ti = rng.integers(0, len(t_gmv), len(t_gmv))

    sampled_c_orders = c_count[ci].sum()
    sampled_t_orders = t_count[ti].sum()

    sampled_c_aov = c_gmv[ci].sum() / sampled_c_orders
    sampled_t_aov = t_gmv[ti].sum() / sampled_t_orders

    aov_bootstrap[i] = sampled_t_aov - sampled_c_aov

aov_ci = np.percentile(aov_bootstrap, [2.5, 97.5])

print(f"Control pooled AOV: ₹{c_aov:.2f}")
print(f"Treatment pooled AOV: ₹{t_aov:.2f}")
print(f"Difference: ₹{aov_difference:.2f}")
print(f"Bootstrap 95% CI: [₹{aov_ci[0]:.2f}, ₹{aov_ci[1]:.2f}]")

if aov_ci[0] > 0 or aov_ci[1] < 0:
    print("Result: Bootstrap confidence interval excludes zero.")
else:
    print("Result: Bootstrap confidence interval includes zero.")


# 15. GMV PER ASSIGNED CUSTOMER TEST
# ============================================================

print("\n========== GMV PER ASSIGNED CUSTOMER TEST ==========")

c_gmv_user = control["night_gmv"].to_numpy()
t_gmv_user = treatment["night_gmv"].to_numpy()

gmv_test = welch_test(c_gmv_user, t_gmv_user)
gmv_ci = bootstrap_mean_difference(c_gmv_user, t_gmv_user)

gmv_difference = np.mean(t_gmv_user) - np.mean(c_gmv_user)

print(f"Control GMV/user: ₹{np.mean(c_gmv_user):.2f}")
print(f"Treatment GMV/user: ₹{np.mean(t_gmv_user):.2f}")
print(f"Difference: ₹{gmv_difference:.2f}")
print(f"Welch p-value: {gmv_test.pvalue:.12g}")
print(f"Bootstrap 95% CI: [₹{gmv_ci[0]:.2f}, ₹{gmv_ci[1]:.2f}]")


# 16. NET REVENUE PER ASSIGNED CUSTOMER TEST
# ============================================================

print("\n========== NET REVENUE PER CUSTOMER TEST ==========")

c_revenue = control["night_net_revenue"].to_numpy()
t_revenue = treatment["night_net_revenue"].to_numpy()

revenue_test = welch_test(c_revenue, t_revenue)
revenue_ci = bootstrap_mean_difference(c_revenue, t_revenue)

revenue_difference = np.mean(t_revenue) - np.mean(c_revenue)

print(f"Control net revenue/user: ₹{np.mean(c_revenue):.2f}")
print(f"Treatment net revenue/user: ₹{np.mean(t_revenue):.2f}")
print(f"Difference: ₹{revenue_difference:.2f}")
print(f"Welch t-statistic: {revenue_test.statistic:.4f}")
print(f"P-value: {revenue_test.pvalue:.12g}")
print(
    f"Bootstrap 95% CI: "
    f"[₹{revenue_ci[0]:.2f}, ₹{revenue_ci[1]:.2f}]"
)


# 17. VARIABLE CONTRIBUTION TEST
# ============================================================

print("\n========== VARIABLE CONTRIBUTION TEST ==========")

c_contribution = control["night_variable_contribution"].to_numpy()
t_contribution = treatment["night_variable_contribution"].to_numpy()

contribution_test = welch_test(
    c_contribution, t_contribution
)

contribution_ci = bootstrap_mean_difference(
    c_contribution, t_contribution
)

contribution_difference = (
    np.mean(t_contribution) - np.mean(c_contribution)
)

print(f"Control contribution/user: ₹{np.mean(c_contribution):.2f}")
print(f"Treatment contribution/user: ₹{np.mean(t_contribution):.2f}")
print(f"Difference: ₹{contribution_difference:.2f}")
print(f"Welch t-statistic: {contribution_test.statistic:.4f}")
print(f"P-value: {contribution_test.pvalue:.12g}")
print(
    f"Bootstrap 95% CI: "
    f"[₹{contribution_ci[0]:.2f}, ₹{contribution_ci[1]:.2f}]"
)

if contribution_ci[1] < 0:
    print("Conclusion: Free delivery significantly reduces contribution.")
elif contribution_ci[0] > 0:
    print("Conclusion: Free delivery significantly increases contribution.")
else:
    print("Conclusion: Contribution difference is not conclusive.")


# 18. WEEKLY EXPERIMENT ANALYSIS
# ============================================================

print("\n========== WEEKLY EXPERIMENT ANALYSIS ==========")

weekly_orders = post_launch_night[
    ["customer_id", "created_at_ist"]
].copy()

weekly_orders["week_number"] = (
    (weekly_orders["created_at_ist"] - LAUNCH_DATE).dt.days // 7
) + 1

weekly_orders = weekly_orders[
    weekly_orders["week_number"].between(1, 8)
]

weekly_counts = (
    weekly_orders
    .groupby(["customer_id", "week_number"])
    .size()
    .rename("night_orders")
    .reset_index()
)

weekly_customer_data = (
    assignments[["customer_id", "experiment_group"]]
    .assign(_key=1)
    .merge(
        pd.DataFrame({
            "week_number": range(1, 9),
            "_key": 1
        }),
        on="_key"
    )
    .drop(columns="_key")
)

weekly_customer_data = weekly_customer_data.merge(
    weekly_counts,
    on=["customer_id", "week_number"],
    how="left"
)

weekly_customer_data["night_orders"] = (
    weekly_customer_data["night_orders"].fillna(0)
)

weekly_summary = (
    weekly_customer_data
    .groupby(["week_number", "experiment_group"])
    .agg(
        assigned_users=("customer_id", "count"),
        total_night_orders=("night_orders", "sum")
    )
    .reset_index()
)

weekly_summary["orders_per_user"] = (
    weekly_summary["total_night_orders"]
    / weekly_summary["assigned_users"]
)

weekly_wide = weekly_summary.pivot(
    index="week_number",
    columns="experiment_group",
    values="orders_per_user"
)

weekly_wide["lift_pct"] = (
    (
        weekly_wide["free_delivery"]
        - weekly_wide["control"]
    )
    / weekly_wide["control"]
) * 100

print(weekly_wide.round(4).to_string())

# Customer-level week 1 versus week 8 difference-in-differences.
# This compares the change in treatment with the change in control.

weekly_pivot = weekly_customer_data.pivot(
    index="customer_id",
    columns="week_number",
    values="night_orders"
)

weekly_info = assignments.set_index("customer_id")["experiment_group"]

control_ids = weekly_info[weekly_info == "control"].index
treatment_ids = weekly_info[weekly_info == "free_delivery"].index

control_change = (
    weekly_pivot.loc[control_ids, 8].to_numpy()
    - weekly_pivot.loc[control_ids, 1].to_numpy()
)

treatment_change = (
    weekly_pivot.loc[treatment_ids, 8].to_numpy()
    - weekly_pivot.loc[treatment_ids, 1].to_numpy()
)

observed_did = np.mean(treatment_change) - np.mean(control_change)

did_bootstrap = np.empty(BOOTSTRAP_SAMPLES)

for i in range(BOOTSTRAP_SAMPLES):

    c_sample = rng.choice(
        control_change,
        size=len(control_change),
        replace=True
    )

    t_sample = rng.choice(
        treatment_change,
        size=len(treatment_change),
        replace=True
    )

    did_bootstrap[i] = np.mean(t_sample) - np.mean(c_sample)

did_ci = np.percentile(did_bootstrap, [2.5, 97.5])

did_test = welch_test(control_change, treatment_change)

print("\n--- WEEK 1 TO WEEK 8 COMPARISON ---")
print(f"Difference-in-differences: {observed_did:.5f}")
print(f"Welch p-value: {did_test.pvalue:.12g}")
print(f"Bootstrap 95% CI: [{did_ci[0]:.5f}, {did_ci[1]:.5f}]")

if did_ci[1] < 0:
    print("Treatment advantage declined significantly relative to control.")
elif did_ci[0] > 0:
    print("Treatment advantage improved significantly relative to control.")
else:
    print("The week 1 to week 8 change is not conclusive.")


# 19. CITY-WISE STATISTICAL TESTS
# ============================================================

print("\n========== CITY-WISE STATISTICAL TESTS ==========")

city_results = []

for city in sorted(customer_data["city"].dropna().unique()):

    city_data = customer_data[
        customer_data["city"] == city
    ]

    city_control = city_data[
        city_data["experiment_group"] == "control"
    ]

    city_treatment = city_data[
        city_data["experiment_group"] == "free_delivery"
    ]

    for metric in [
        "night_orders",
        "night_variable_contribution"
    ]:

        c = city_control[metric].to_numpy()
        t = city_treatment[metric].to_numpy()

        test = welch_test(c, t)
        ci = welch_confidence_interval(c, t)

        difference = np.mean(t) - np.mean(c)

        city_results.append({
            "city": city,
            "metric": metric,
            "control_mean": np.mean(c),
            "treatment_mean": np.mean(t),
            "difference": difference,
            "p_value": test.pvalue,
            "ci_lower": ci[0],
            "ci_upper": ci[1]
        })

city_results = pd.DataFrame(city_results)

# Eight tests: four cities x two metrics.
# Adjust p-values using Holm correction.

city_results["holm_p_value"] = holm_adjust(
    city_results["p_value"].to_numpy()
)

city_results["significant_after_holm"] = (
    city_results["holm_p_value"] < ALPHA
)

print(city_results.round(5).to_string(index=False))


# 20. CONSOLIDATED EXPERIMENT SUMMARY
# ============================================================

print("\n========== CONSOLIDATED EXPERIMENT SUMMARY ==========")

summary_results = pd.DataFrame([
    {
        "metric": "Customer conversion",
        "control": c_conversion * 100,
        "treatment": t_conversion * 100,
        "difference": conversion_difference * 100,
        "p_value": conversion_p
    },
    {
        "metric": "Night orders/customer",
        "control": c_frequency,
        "treatment": t_frequency,
        "difference": frequency_difference,
        "p_value": frequency_test.pvalue
    },
    {
        "metric": "Night AOV",
        "control": c_aov,
        "treatment": t_aov,
        "difference": aov_difference,
        "p_value": np.nan
    },
    {
        "metric": "GMV/customer",
        "control": np.mean(c_gmv_user),
        "treatment": np.mean(t_gmv_user),
        "difference": gmv_difference,
        "p_value": gmv_test.pvalue
    },
    {
        "metric": "Net revenue/customer",
        "control": np.mean(c_revenue),
        "treatment": np.mean(t_revenue),
        "difference": revenue_difference,
        "p_value": revenue_test.pvalue
    },
    {
        "metric": "Variable contribution/customer",
        "control": np.mean(c_contribution),
        "treatment": np.mean(t_contribution),
        "difference": contribution_difference,
        "p_value": contribution_test.pvalue
    }
])

print(summary_results.round(5).to_string(index=False))


# 21. BUSINESS RECOMMENDATION
# ============================================================

print("\n========== FINAL BUSINESS INTERPRETATION ==========")

print("\n1. CUSTOMER ACQUISITION")
if conversion_p < ALPHA:
    print("Conversion changed significantly.")
else:
    print("No statistically significant conversion improvement.")

print("\n2. CUSTOMER ORDER FREQUENCY")
if frequency_test.pvalue < ALPHA and frequency_difference > 0:
    print("Free delivery significantly increased order frequency.")
else:
    print("No statistically significant increase in order frequency.")

print("\n3. AVERAGE ORDER VALUE")
if aov_ci[0] > 0:
    print("AOV increased according to the bootstrap confidence interval.")
elif aov_ci[1] < 0:
    print("AOV decreased according to the bootstrap confidence interval.")
else:
    print("AOV difference is inconclusive.")

print("\n4. FINANCIAL CONTRIBUTION")
if contribution_ci[1] < 0:
    print("Free delivery significantly reduced variable contribution/customer.")
else:
    print("Contribution result requires further interpretation.")

print("\n5. BUSINESS DECISION")

if contribution_ci[1] < 0:
    print("RECOMMENDATION: Do not roll out free delivery universally.")
    print("Investigate targeted offers, minimum order thresholds,")
    print("and delivery-cost optimisation before another experiment.")
else:
    print("Review all financial results before making a rollout decision.")

print("\nImportant:")
print("Variable contribution excludes fixed night store costs.")
print("It is not the same as final business profit.")
print("Overall night contribution after fixed store costs")
print("was previously calculated as -₹21.52 per night order.")

print("\n========== EXPERIMENT ANALYSIS COMPLETED ==========")


# ============================================================
# 22. SAVE EXPERIMENT ANALYSIS OUTPUTS
# ============================================================

print("\n========== SAVING EXPERIMENT OUTPUTS ==========")

# Create output folder automatically
OUTPUT_FOLDER = PROJECT_FOLDER / "reports" / "experiment"
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

# Save experiment group summary
group_summary.to_csv(
    OUTPUT_FOLDER / "experiment_group_summary.csv",
    index=False
)

# Save baseline balance results
baseline_results.to_csv(
    OUTPUT_FOLDER / "experiment_baseline_balance.csv",
    index=False
)

# Save city-wise statistical results
city_results.to_csv(
    OUTPUT_FOLDER / "experiment_city_results.csv",
    index=False
)

# Save weekly experiment results
weekly_wide.reset_index().to_csv(
    OUTPUT_FOLDER / "experiment_weekly_summary.csv",
    index=False
)

# Save consolidated experiment summary
summary_results.to_csv(
    OUTPUT_FOLDER / "experiment_final_summary.csv",
    index=False
)

print("Saved: experiment_group_summary.csv")
print("Saved: experiment_baseline_balance.csv")
print("Saved: experiment_city_results.csv")
print("Saved: experiment_weekly_summary.csv")
print("Saved: experiment_final_summary.csv")

print("\nAll five experiment output files saved successfully!")
print("Output folder:", OUTPUT_FOLDER)

