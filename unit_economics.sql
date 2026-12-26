
-- ============================================================
-- ZIPTTO NIGHT OWL
-- M2: UNIT ECONOMICS ANALYSIS
-- Launch date: 2026-09-28
-- Analysis end date: 2026-11-23 (exclusive)
-- ============================================================

WITH RECURSIVE

-- 1. Generate all calendar nights in the analysis period
calendar_nights(night_date) AS (
    SELECT DATE('2026-09-28')

    UNION ALL

    SELECT DATE(night_date, '+1 day')
    FROM calendar_nights
    WHERE night_date < DATE('2026-11-22')
),

-- 2. Include every enabled store on every calendar night.
-- This includes store-nights with zero orders.
store_night_grid AS (
    SELECT
        s.store_id,
        s.city,
        c.night_date,
        2300.0 AS store_night_cost
    FROM stores s
    CROSS JOIN calendar_nights c
    WHERE s.night_enabled = 1
),

-- 3. Calculate fixed store costs city-wise
store_cost_by_city AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(store_night_cost) AS total_store_cost
    FROM store_night_grid
    GROUP BY city
),

-- 4. Select delivered orders since launch
base_orders AS (
    SELECT
        order_id,
        city,
        gmv,
        discount,
        delivery_fee,
        CAST(
            SUBSTR(created_at_ist, 12, 2)
            AS INTEGER
        ) AS order_hour
    FROM orders
    WHERE status = 'DELIVERED'
      AND is_test = 0
      AND created_at_ist >= '2026-09-28 00:00:00'
      AND created_at_ist < '2026-11-23 00:00:00'
),

-- 5. Calculate revenue and variable costs per order
order_economics AS (
    SELECT
        o.order_id,
        o.city,
        o.order_hour,

        CASE
            WHEN o.order_hour < 4 THEN 'NIGHT'
            ELSE 'DAY'
        END AS time_period,

        o.gmv,
        o.discount,
        o.delivery_fee,

        (o.gmv - o.discount) * 0.22
            + o.delivery_fee AS net_revenue,

        r.rider_cost_per_order AS rider_cost,

        7.0 AS packaging_cost

    FROM base_orders o
    JOIN cost_rider_by_hour r
        ON o.order_hour = r.hour
),

-- 6. Calculate contribution before fixed store costs
order_contribution AS (
    SELECT
        *,
        net_revenue
        - rider_cost
        - packaging_cost AS variable_contribution
    FROM order_economics
),

-- 7. Overall day/night summary
period_summary AS (
    SELECT
        time_period,
        COUNT(*) AS order_count,
        SUM(gmv) AS total_gmv,
        SUM(discount) AS total_discount,
        SUM(delivery_fee) AS total_delivery_fee,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(variable_contribution) AS variable_contribution
    FROM order_contribution
    GROUP BY time_period
),

-- 8. Calculate total fixed night-store costs
total_night_store_cost AS (
    SELECT
        SUM(total_store_cost) AS total_store_cost
    FROM store_cost_by_city
),

-- 9. Overall day/night contribution margin
overall_results AS (
    SELECT
        'OVERALL' AS analysis_level,
        p.time_period AS category,
        p.order_count,
        p.total_gmv,
        p.total_discount,
        p.total_delivery_fee,
        p.total_net_revenue,
        p.total_rider_cost,
        p.total_packaging_cost,

        CASE
            WHEN p.time_period = 'NIGHT'
            THEN COALESCE(t.total_store_cost, 0)
            ELSE 0
        END AS store_cost,

        p.variable_contribution
        - CASE
            WHEN p.time_period = 'NIGHT'
            THEN COALESCE(t.total_store_cost, 0)
            ELSE 0
          END AS total_contribution

    FROM period_summary p
    CROSS JOIN total_night_store_cost t
),

-- 10. City-wise night contribution
city_night_results AS (
    SELECT
        'CITY' AS analysis_level,
        o.city AS category,
        COUNT(*) AS order_count,
        SUM(o.gmv) AS total_gmv,
        SUM(o.discount) AS total_discount,
        SUM(o.delivery_fee) AS total_delivery_fee,
        SUM(o.net_revenue) AS total_net_revenue,
        SUM(o.rider_cost) AS total_rider_cost,
        SUM(o.packaging_cost) AS total_packaging_cost,
        COALESCE(s.total_store_cost, 0) AS store_cost,

        SUM(o.variable_contribution)
        - COALESCE(s.total_store_cost, 0) AS total_contribution

    FROM order_contribution o
    LEFT JOIN store_cost_by_city s
        ON o.city = s.city
    WHERE o.time_period = 'NIGHT'
    GROUP BY o.city, s.total_store_cost
)

-- 11. Final results
SELECT
    analysis_level,
    category,
    order_count,
    ROUND(total_gmv, 2) AS total_gmv,
    ROUND(total_discount, 2) AS total_discount,
    ROUND(total_delivery_fee, 2) AS total_delivery_fee,
    ROUND(total_net_revenue, 2) AS total_net_revenue,
    ROUND(total_rider_cost, 2) AS total_rider_cost,
    ROUND(total_packaging_cost, 2) AS total_packaging_cost,
    ROUND(store_cost, 2) AS store_cost,
    ROUND(total_contribution, 2) AS total_contribution,

    ROUND(
        total_contribution / NULLIF(order_count, 0),
        2
    ) AS contribution_per_order

FROM (
    SELECT * FROM overall_results

    UNION ALL

    SELECT * FROM city_night_results
)

ORDER BY
    CASE analysis_level
        WHEN 'OVERALL' THEN 1
        ELSE 2
    END,
    category;
