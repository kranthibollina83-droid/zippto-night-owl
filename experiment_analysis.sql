
-- ============================================================
-- ZIPTTO NIGHT OWL
-- EXPERIMENT ANALYSIS
-- Experiment: Free Delivery vs Control
-- Launch date: 2026-09-28
-- Night window: 00:00 to before 04:00 IST
-- Analysis end date: 2026-11-23 (exclusive)
-- ============================================================

-- IMPORTANT:
-- This file contains multiple independent SQL queries.
-- Execute ONE section at a time.
-- Do not execute the entire file through the existing
-- src/run_sql.py, because it reads the complete file as one query.
--
-- Delivered orders only are used for order-based metrics.
-- All assigned users are retained in user-level denominators.
-- Refund rows are excluded from experiment order counts.


-- ============================================================
-- SECTION 1: EXPERIMENT ASSIGNMENT INTEGRITY
-- Purpose: Check whether each customer was assigned exactly once.
-- ============================================================

-- 1A. Total assignment records and unique customers

SELECT
    COUNT(*) AS total_assignment_records,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM experiment_assignment;


-- 1B. Users in each experiment group

SELECT
    experiment_group,
    COUNT(*) AS assigned_users
FROM experiment_assignment
GROUP BY experiment_group
ORDER BY experiment_group;


-- 1C. Duplicate customer assignments

SELECT
    customer_id,
    COUNT(*) AS assignment_count
FROM experiment_assignment
GROUP BY customer_id
HAVING COUNT(*) > 1;


-- 1D. Missing assignment information

SELECT
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)
        AS missing_customer_id,
    SUM(CASE WHEN experiment_group IS NULL THEN 1 ELSE 0 END)
        AS missing_experiment_group,
    SUM(CASE WHEN assigned_at IS NULL THEN 1 ELSE 0 END)
        AS missing_assigned_at
FROM experiment_assignment;


-- 1E. Assignment date range

SELECT
    MIN(assigned_at) AS first_assignment,
    MAX(assigned_at) AS last_assignment
FROM experiment_assignment;


-- ============================================================
-- SECTION 2: PRE-EXPERIMENT BASELINE BALANCE
-- Purpose: Compare customer behaviour before launch.
-- Baseline period: Before 2026-09-28 00:00:00 IST.
-- ============================================================

WITH customer_baseline AS (
    SELECT
        a.customer_id,
        a.experiment_group,

        COUNT(o.order_id) AS pre_launch_orders,

        COALESCE(SUM(o.gmv), 0) AS pre_launch_gmv,

        CASE
            WHEN COUNT(o.order_id) > 0 THEN 1
            ELSE 0
        END AS ordered_before_launch

    FROM experiment_assignment a

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist < '2026-09-28 00:00:00'

    GROUP BY
        a.customer_id,
        a.experiment_group
)

SELECT
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(ordered_before_launch) AS customers_who_ordered,

    ROUND(
        100.0 * SUM(ordered_before_launch) / COUNT(*),
        2
    ) AS pre_launch_customer_conversion_pct,

    ROUND(
        1.0 * SUM(pre_launch_orders) / COUNT(*),
        4
    ) AS orders_per_assigned_user,

    ROUND(
        1.0 * SUM(pre_launch_gmv) / COUNT(*),
        2
    ) AS gmv_per_assigned_user,

    ROUND(
        1.0 * SUM(pre_launch_gmv)
        / NULLIF(SUM(pre_launch_orders), 0),
        2
    ) AS aov

FROM customer_baseline
GROUP BY experiment_group
ORDER BY experiment_group;


-- ============================================================
-- SECTION 3: NIGHT CUSTOMER CONVERSION
-- Purpose: Percentage of assigned customers with at least
-- one delivered night order after launch.
-- Denominator includes customers with zero night orders.
-- ============================================================

WITH customer_night_orders AS (
    SELECT
        a.customer_id,
        a.experiment_group,

        COUNT(o.order_id) AS night_orders

    FROM experiment_assignment a

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist >= '2026-09-28 00:00:00'
        AND o.created_at_ist < '2026-11-23 00:00:00'
        AND CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) BETWEEN 0 AND 3

    GROUP BY
        a.customer_id,
        a.experiment_group
)

SELECT
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(
        CASE WHEN night_orders > 0 THEN 1 ELSE 0 END
    ) AS customers_who_ordered,

    ROUND(
        100.0 *
        SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END)
        / COUNT(*),
        2
    ) AS night_conversion_pct

FROM customer_night_orders
GROUP BY experiment_group
ORDER BY experiment_group;


-- ============================================================
-- SECTION 4: NIGHT ORDER FREQUENCY
-- Purpose: Calculate night orders per assigned user.
-- Zero-order users remain in the denominator.
-- ============================================================

WITH customer_night_orders AS (
    SELECT
        a.customer_id,
        a.experiment_group,

        COUNT(o.order_id) AS night_orders

    FROM experiment_assignment a

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist >= '2026-09-28 00:00:00'
        AND o.created_at_ist < '2026-11-23 00:00:00'
        AND CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) BETWEEN 0 AND 3

    GROUP BY
        a.customer_id,
        a.experiment_group
)

SELECT
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(night_orders) AS total_night_orders,

    ROUND(
        1.0 * SUM(night_orders) / COUNT(*),
        4
    ) AS night_orders_per_assigned_user

FROM customer_night_orders
GROUP BY experiment_group
ORDER BY experiment_group;


-- ============================================================
-- SECTION 5: NIGHT AVERAGE ORDER VALUE (AOV)
-- Purpose: Compare original GMV per delivered night order.
-- AOV = Original GMV / Delivered night orders.
-- ============================================================

SELECT
    a.experiment_group,

    COUNT(o.order_id) AS night_orders,

    ROUND(SUM(o.gmv), 2) AS total_original_gmv,

    ROUND(
        1.0 * SUM(o.gmv) / COUNT(o.order_id),
        2
    ) AS night_aov

FROM experiment_assignment a

JOIN orders o
    ON a.customer_id = o.customer_id

WHERE
    o.status = 'DELIVERED'
    AND o.created_at_ist >= '2026-09-28 00:00:00'
    AND o.created_at_ist < '2026-11-23 00:00:00'
    AND CAST(
        strftime('%H', o.created_at_ist) AS INTEGER
    ) BETWEEN 0 AND 3

GROUP BY a.experiment_group
ORDER BY a.experiment_group;



-- ============================================================
-- SECTION 6: NIGHT GMV, DISCOUNTS AND NET REVENUE
-- Purpose: Compare revenue components between experiment groups.
--
-- Net revenue =
-- 22% * (GMV - Discount) + Delivery Fee
--
-- Revenue is before rider, packaging and store costs.
-- All assigned users are included in per-user calculations,
-- including customers with zero night orders.
-- ============================================================

SELECT
    a.experiment_group,

    COUNT(o.order_id) AS night_orders,

    ROUND(COALESCE(SUM(o.gmv), 0), 2) AS total_gmv,

    ROUND(COALESCE(SUM(o.discount), 0), 2) AS total_discount,

    ROUND(COALESCE(SUM(o.delivery_fee), 0), 2)
        AS total_delivery_fees,

    ROUND(
        COALESCE(
            SUM(
                0.22 * (o.gmv - o.discount)
                + o.delivery_fee
            ),
            0
        ),
        2
    ) AS total_net_revenue,

    ROUND(
        1.0 * COALESCE(SUM(o.gmv), 0)
        / COUNT(DISTINCT a.customer_id),
        2
    ) AS gmv_per_assigned_user,

    ROUND(
        1.0 * COALESCE(
            SUM(
                0.22 * (o.gmv - o.discount)
                + o.delivery_fee
            ),
            0
        )
        / COUNT(DISTINCT a.customer_id),
        2
    ) AS net_revenue_per_assigned_user

FROM experiment_assignment a

LEFT JOIN orders o
    ON a.customer_id = o.customer_id
    AND o.status = 'DELIVERED'
    AND o.created_at_ist >= '2026-09-28 00:00:00'
    AND o.created_at_ist < '2026-11-23 00:00:00'
    AND CAST(
        strftime('%H', o.created_at_ist) AS INTEGER
    ) BETWEEN 0 AND 3

GROUP BY a.experiment_group
ORDER BY a.experiment_group;


-- ============================================================
-- SECTION 7: DELIVERY FEE WAIVER VALIDATION
-- Purpose: Confirm that the treatment group received free
-- delivery and the control group paid delivery fees.
-- ============================================================

SELECT
    a.experiment_group,

    COUNT(o.order_id) AS night_orders,

    SUM(
        CASE WHEN o.delivery_fee = 0 THEN 1 ELSE 0 END
    ) AS zero_delivery_fee_orders,

    SUM(
        CASE WHEN o.delivery_fee > 0 THEN 1 ELSE 0 END
    ) AS paid_delivery_fee_orders,

    ROUND(SUM(o.delivery_fee), 2) AS total_delivery_fees

FROM experiment_assignment a

JOIN orders o
    ON a.customer_id = o.customer_id

WHERE
    o.status = 'DELIVERED'
    AND o.created_at_ist >= '2026-09-28 00:00:00'
    AND o.created_at_ist < '2026-11-23 00:00:00'
    AND CAST(
        strftime('%H', o.created_at_ist) AS INTEGER
    ) BETWEEN 0 AND 3

GROUP BY a.experiment_group
ORDER BY a.experiment_group;


-- ============================================================
-- SECTION 8: VARIABLE CONTRIBUTION PER ASSIGNED USER
-- Purpose: Compare contribution before fixed night-store costs.
--
-- Variable contribution =
-- Net revenue - Rider cost - Packaging cost
--
-- Rider cost comes from cost_rider_by_hour.
-- Packaging cost = Rs. 7 per delivered order.
--
-- Fixed store costs are excluded because they are shared
-- operating costs, not customer-level randomized costs.
-- ============================================================

WITH customer_contribution AS (
    SELECT
        a.customer_id,
        a.experiment_group,

        COUNT(o.order_id) AS night_orders,

        COALESCE(
            SUM(
                0.22 * (o.gmv - o.discount)
                + o.delivery_fee
                - r.rider_cost_per_order
                - 7
            ),
            0
        ) AS variable_contribution

    FROM experiment_assignment a

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist >= '2026-09-28 00:00:00'
        AND o.created_at_ist < '2026-11-23 00:00:00'
        AND CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) BETWEEN 0 AND 3

    LEFT JOIN cost_rider_by_hour r
        ON CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) = r.hour

    GROUP BY
        a.customer_id,
        a.experiment_group
)

SELECT
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(night_orders) AS total_night_orders,

    ROUND(SUM(variable_contribution), 2)
        AS total_variable_contribution,

    ROUND(
        1.0 * SUM(variable_contribution) / COUNT(*),
        2
    ) AS variable_contribution_per_assigned_user

FROM customer_contribution
GROUP BY experiment_group
ORDER BY experiment_group;


-- ============================================================
-- SECTION 9: WEEKLY EXPERIMENT PERFORMANCE
-- Purpose: Evaluate whether the treatment effect changes
-- during the eight weeks after launch.
--
-- Each week includes all assigned customers, including
-- customers with zero night orders.
-- Week 1: 2026-09-28
-- Week 8: 2026-11-16
-- ============================================================

WITH RECURSIVE experiment_weeks(week_number, week_start) AS (

    SELECT
        1,
        '2026-09-28'

    UNION ALL

    SELECT
        week_number + 1,
        date(week_start, '+7 days')

    FROM experiment_weeks
    WHERE week_number < 8
),

customer_weekly_orders AS (

    SELECT
        a.customer_id,
        a.experiment_group,

        w.week_number,
        w.week_start,

        COUNT(o.order_id) AS night_orders

    FROM experiment_assignment a

    CROSS JOIN experiment_weeks w

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist >= w.week_start || ' 00:00:00'
        AND o.created_at_ist < date(
            w.week_start,
            '+7 days'
        ) || ' 00:00:00'
        AND CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) BETWEEN 0 AND 3

    GROUP BY
        a.customer_id,
        a.experiment_group,
        w.week_number,
        w.week_start
)

SELECT
    week_number,
    week_start,
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(night_orders) AS total_night_orders,

    ROUND(
        1.0 * SUM(night_orders) / COUNT(*),
        4
    ) AS night_orders_per_assigned_user

FROM customer_weekly_orders

GROUP BY
    week_number,
    week_start,
    experiment_group

ORDER BY
    week_number,
    experiment_group;


-- ============================================================
-- SECTION 10: CITY-WISE EXPERIMENT PERFORMANCE
-- Purpose: Compare night order frequency and variable
-- contribution across the four cities.
-- All assigned customers are included.
-- ============================================================

WITH customer_city_metrics AS (

    SELECT
        a.customer_id,
        c.city,
        a.experiment_group,

        COUNT(o.order_id) AS night_orders,

        COALESCE(
            SUM(
                0.22 * (o.gmv - o.discount)
                + o.delivery_fee
                - r.rider_cost_per_order
                - 7
            ),
            0
        ) AS variable_contribution

    FROM experiment_assignment a

    JOIN customers c
        ON a.customer_id = c.customer_id

    LEFT JOIN orders o
        ON a.customer_id = o.customer_id
        AND o.status = 'DELIVERED'
        AND o.created_at_ist >= '2026-09-28 00:00:00'
        AND o.created_at_ist < '2026-11-23 00:00:00'
        AND CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) BETWEEN 0 AND 3

    LEFT JOIN cost_rider_by_hour r
        ON CAST(
            strftime('%H', o.created_at_ist) AS INTEGER
        ) = r.hour

    GROUP BY
        a.customer_id,
        c.city,
        a.experiment_group
)

SELECT
    city,
    experiment_group,

    COUNT(*) AS assigned_users,

    SUM(night_orders) AS total_night_orders,

    ROUND(
        1.0 * SUM(night_orders) / COUNT(*),
        4
    ) AS night_orders_per_assigned_user,

    ROUND(
        1.0 * SUM(variable_contribution) / COUNT(*),
        2
    ) AS variable_contribution_per_assigned_user

FROM customer_city_metrics

GROUP BY
    city,
    experiment_group

ORDER BY
    city,
    experiment_group;
