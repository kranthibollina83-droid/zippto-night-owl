
-- ============================================================
-- ZIPTTO NIGHT OWL
-- BUSINESS QUESTIONS: Q1-Q12
-- Analysis period: 2026-09-28 to 2026-11-22 inclusive
-- Night window: 00:00 to before 04:00 IST
--
-- IMPORTANT:
-- Execute ONE query at a time.
-- Q1 is active initially.
-- To execute another question:
--   1. Comment out the currently active query.
--   2. Remove the /* and */ surrounding the required query.
--   3. Run: python src/run_sql.py
-- ============================================================


-- ============================================================
-- Q1: Total delivered orders across all 16 weeks
-- ============================================================

SELECT
    COUNT(*) AS delivered_orders
FROM orders
WHERE status = 'DELIVERED'
  AND is_test = 0;


-- ============================================================
-- Q2: Net GMV by city since launch
-- Net GMV = Delivered order GMV - Refunded GMV
-- Refunds are linked to their original delivered orders.
-- ============================================================


-- WITH delivered_orders AS (
--     SELECT
--         order_id,
--         city,
--         gmv,
--         created_at_ist
--     FROM orders
--     WHERE status = 'DELIVERED'
--       AND is_test = 0
--       AND created_at_ist >= '2026-09-28 00:00:00'
--       AND created_at_ist < '2026-11-23 00:00:00'
-- ),

-- refunds_by_order AS (
--     SELECT
--         SUBSTR(order_id, 1, LENGTH(order_id) - 2) AS original_order_id,
--         SUM(gmv) AS refund_gmv
--     FROM orders
--     WHERE status = 'REFUNDED'
--       AND is_test = 0
--     GROUP BY SUBSTR(order_id, 1, LENGTH(order_id) - 2)
-- )

-- SELECT
--     d.city,
--     ROUND(SUM(d.gmv), 2) AS original_gmv,
--     ROUND(-SUM(COALESCE(r.refund_gmv, 0)), 2) AS refunded_gmv,
--     ROUND(
--         SUM(d.gmv) + SUM(COALESCE(r.refund_gmv, 0)),
--         2
--     ) AS net_gmv
-- FROM delivered_orders d
-- LEFT JOIN refunds_by_order r
--     ON d.order_id = r.original_order_id
-- GROUP BY d.city
-- ORDER BY net_gmv DESC;



-- ============================================================
-- Q3: Percentage of delivered orders that are night orders
-- ============================================================


-- SELECT
--     COUNT(*) AS total_orders,

--     SUM(
--         CASE
--             WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4
--             THEN 1
--             ELSE 0
--         END
--     ) AS night_orders,

--     ROUND(
--         100.0 * SUM(
--             CASE
--                 WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4
--                 THEN 1
--                 ELSE 0
--             END
--         ) / COUNT(*),
--         2
--     ) AS night_order_percentage

-- FROM orders
-- WHERE status = 'DELIVERED'
--   AND is_test = 0
--   AND created_at_ist >= '2026-09-28 00:00:00'
--   AND created_at_ist < '2026-11-23 00:00:00';



-- ============================================================
-- Q4: Average Order Value (AOV) - Night vs Day
-- AOV = Original GMV / Delivered order count
-- ============================================================


-- SELECT
--     CASE
--         WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4
--         THEN 'Night'
--         ELSE 'Day'
--     END AS time_period,

--     COUNT(*) AS order_count,

--     ROUND(SUM(gmv), 2) AS total_gmv,

--     ROUND(
--         SUM(gmv) / COUNT(*),
--         2
--     ) AS aov

-- FROM orders
-- WHERE status = 'DELIVERED'
--   AND is_test = 0
--   AND created_at_ist >= '2026-09-28 00:00:00'
--   AND created_at_ist < '2026-11-23 00:00:00'

-- GROUP BY time_period
-- ORDER BY
--     CASE WHEN time_period = 'Night' THEN 1 ELSE 2 END;



-- ============================================================
-- Q5: On-time delivery percentage - Night vs Day
-- On-time = delivered_minutes <= promised_minutes
-- ============================================================



-- SELECT
--     CASE
--         WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4
--         THEN 'Night'
--         ELSE 'Day'
--     END AS time_period,

--     COUNT(*) AS total_orders,

--     SUM(
--         CASE
--             WHEN delivered_minutes <= promised_minutes
--             THEN 1
--             ELSE 0
--         END
--     ) AS on_time_orders,

--     ROUND(
--         100.0 * SUM(
--             CASE
--                 WHEN delivered_minutes <= promised_minutes
--                 THEN 1
--                 ELSE 0
--             END
--         ) / COUNT(*),
--         2
--     ) AS on_time_percentage

-- FROM orders

-- WHERE status = 'DELIVERED'
--   AND is_test = 0
--   AND created_at_ist >= '2026-09-28 00:00:00'
--   AND created_at_ist < '2026-11-23 00:00:00'

-- GROUP BY time_period
-- ORDER BY
--     CASE WHEN time_period = 'Night' THEN 1 ELSE 2 END;



-- ============================================================
-- Q6: Contribution margin per order - Night vs Day
--
-- Net revenue = 22% * (GMV - Discount) + Delivery fee
-- Variable costs = Rider cost + Packaging cost
-- Packaging = Rs. 7 per order
-- Night store cost = Rs. 2,300 per enabled store per night
--
-- All enabled store-nights are included, even if a store
-- has zero orders on a particular night.
-- ============================================================


-- WITH RECURSIVE calendar_days(day) AS (
--     SELECT DATE('2026-09-28')

--     UNION ALL

--     SELECT DATE(day, '+1 day')
--     FROM calendar_days
--     WHERE day < '2026-11-22'
-- ),

-- order_level AS (
--     SELECT
--         o.order_id,
--         o.city,
--         CASE
--             WHEN CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) < 4
--             THEN 'NIGHT'
--             ELSE 'DAY'
--         END AS time_period,

--         o.gmv,
--         o.discount,
--         o.delivery_fee,

--         0.22 * (o.gmv - o.discount)
--             + o.delivery_fee AS net_revenue,

--         c.rider_cost_per_order AS rider_cost,

--         7.0 AS packaging_cost

--     FROM orders o

--     JOIN cost_rider_by_hour c
--         ON CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) = c.hour

--     WHERE o.status = 'DELIVERED'
--       AND o.is_test = 0
--       AND o.created_at_ist >= '2026-09-28 00:00:00'
--       AND o.created_at_ist < '2026-11-23 00:00:00'
-- ),

-- night_store_cost AS (
--     SELECT
--         COUNT(*) * 2300.0 AS total_store_cost
--     FROM stores s
--     CROSS JOIN calendar_days d
--     WHERE s.night_enabled = 1
-- ),

-- period_totals AS (
--     SELECT
--         time_period,
--         COUNT(*) AS order_count,
--         SUM(gmv) AS total_gmv,
--         SUM(discount) AS total_discount,
--         SUM(delivery_fee) AS total_delivery_fee,
--         SUM(net_revenue) AS total_net_revenue,
--         SUM(rider_cost) AS total_rider_cost,
--         SUM(packaging_cost) AS total_packaging_cost,
--         SUM(net_revenue - rider_cost - packaging_cost)
--             AS contribution_before_store_cost
--     FROM order_level
--     GROUP BY time_period
-- )

-- SELECT
--     'OVERALL' AS analysis_level,
--     time_period AS category,

--     order_count,

--     ROUND(total_gmv, 2) AS total_gmv,
--     ROUND(total_discount, 2) AS total_discount,
--     ROUND(total_delivery_fee, 2) AS total_delivery_fee,
--     ROUND(total_net_revenue, 2) AS total_net_revenue,

--     ROUND(total_rider_cost, 2) AS total_rider_cost,
--     ROUND(total_packaging_cost, 2) AS total_packaging_cost,

--     ROUND(
--         CASE
--             WHEN time_period = 'NIGHT'
--             THEN night_store_cost.total_store_cost
--             ELSE 0
--         END,
--         2
--     ) AS store_cost,

--     ROUND(
--         contribution_before_store_cost
--         - CASE
--             WHEN time_period = 'NIGHT'
--             THEN night_store_cost.total_store_cost
--             ELSE 0
--           END,
--         2
--     ) AS total_contribution,

--     ROUND(
--         (
--             contribution_before_store_cost
--             - CASE
--                 WHEN time_period = 'NIGHT'
--                 THEN night_store_cost.total_store_cost
--                 ELSE 0
--               END
--         ) / order_count,
--         2
--     ) AS contribution_per_order

-- FROM period_totals
-- CROSS JOIN night_store_cost
-- ORDER BY
--     CASE WHEN time_period = 'NIGHT' THEN 1 ELSE 2 END;



-- ============================================================
-- Q7: City with the most negative contribution per night order
--
-- Uses the same contribution formula as Q6.
-- Fixed store cost is allocated to each city based on
-- its night-enabled stores and all calendar nights.
-- ============================================================



-- WITH RECURSIVE calendar_days(day) AS (
--     SELECT DATE('2026-09-28')

--     UNION ALL

--     SELECT DATE(day, '+1 day')
--     FROM calendar_days
--     WHERE day < '2026-11-22'
-- ),

-- city_night_orders AS (
--     SELECT
--         o.city,

--         COUNT(*) AS night_orders,

--         SUM(
--             0.22 * (o.gmv - o.discount)
--             + o.delivery_fee
--             - c.rider_cost_per_order
--             - 7.0
--         ) AS contribution_before_store_cost

--     FROM orders o

--     JOIN cost_rider_by_hour c
--         ON CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) = c.hour

--     WHERE o.status = 'DELIVERED'
--       AND o.is_test = 0
--       AND o.created_at_ist >= '2026-09-28 00:00:00'
--       AND o.created_at_ist < '2026-11-23 00:00:00'
--       AND CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) < 4

--     GROUP BY o.city
-- ),

-- city_store_cost AS (
--     SELECT
--         s.city,
--         COUNT(*) * 2300.0 AS total_store_cost

--     FROM stores s
--     CROSS JOIN calendar_days d

--     WHERE s.night_enabled = 1

--     GROUP BY s.city
-- )

-- SELECT
--     n.city,
--     n.night_orders,

--     ROUND(n.contribution_before_store_cost, 2)
--         AS contribution_before_store_cost,

--     ROUND(COALESCE(s.total_store_cost, 0), 2)
--         AS store_cost,

--     ROUND(
--         n.contribution_before_store_cost
--         - COALESCE(s.total_store_cost, 0),
--         2
--     ) AS total_contribution,

--     ROUND(
--         (
--             n.contribution_before_store_cost
--             - COALESCE(s.total_store_cost, 0)
--         ) / n.night_orders,
--         2
--     ) AS contribution_per_night_order

-- FROM city_night_orders n

-- LEFT JOIN city_store_cost s
--     ON n.city = s.city

-- ORDER BY contribution_per_night_order ASC;




-- ============================================================
-- Q8: Night repeat rate
-- Among customers with at least one night order,
-- percentage with two or more night orders.
-- ============================================================


-- WITH customer_night_orders AS (
--     SELECT
--         customer_id,
--         COUNT(*) AS night_order_count

--     FROM orders

--     WHERE status = 'DELIVERED'
--       AND is_test = 0
--       AND created_at_ist >= '2026-09-28 00:00:00'
--       AND created_at_ist < '2026-11-23 00:00:00'
--       AND CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4

--     GROUP BY customer_id
-- )

-- SELECT
--     COUNT(*) AS night_customers,

--     SUM(
--         CASE
--             WHEN night_order_count >= 2 THEN 1
--             ELSE 0
--         END
--     ) AS repeat_night_customers,

--     ROUND(
--         100.0 * SUM(
--             CASE
--                 WHEN night_order_count >= 2 THEN 1
--                 ELSE 0
--             END
--         ) / COUNT(*),
--         2
--     ) AS night_repeat_rate_percentage

-- FROM customer_night_orders;



-- ============================================================
-- Q9: Refund rate - Night vs Day
-- Refunds are assigned to the original order's time period.
-- Refund rate = Refunded GMV / Original GMV * 100
-- ============================================================



-- WITH delivered_orders AS (
--     SELECT
--         order_id,
--         gmv,
--         CASE
--             WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4
--             THEN 'Night'
--             ELSE 'Day'
--         END AS time_period

--     FROM orders

--     WHERE status = 'DELIVERED'
--       AND is_test = 0
--       AND created_at_ist >= '2026-09-28 00:00:00'
--       AND created_at_ist < '2026-11-23 00:00:00'
-- ),

-- refunds_by_order AS (
--     SELECT
--         SUBSTR(order_id, 1, LENGTH(order_id) - 2)
--             AS original_order_id,

--         SUM(gmv) AS refund_gmv

--     FROM orders

--     WHERE status = 'REFUNDED'
--       AND is_test = 0

--     GROUP BY SUBSTR(order_id, 1, LENGTH(order_id) - 2)
-- )

-- SELECT
--     d.time_period,

--     ROUND(SUM(d.gmv), 2) AS original_gmv,

--     ROUND(
--         -SUM(COALESCE(r.refund_gmv, 0)),
--         2
--     ) AS refunded_gmv,

--     ROUND(
--         100.0 * -SUM(COALESCE(r.refund_gmv, 0))
--         / SUM(d.gmv),
--         2
--     ) AS refund_rate_percentage

-- FROM delivered_orders d

-- LEFT JOIN refunds_by_order r
--     ON d.order_id = r.original_order_id

-- GROUP BY d.time_period

-- ORDER BY
--     CASE WHEN d.time_period = 'Night' THEN 1 ELSE 2 END;




-- ============================================================
-- Q10: Number of duplicate order rows removed
--
-- DOCUMENTED CLEANING RESULT:
-- Exact duplicates removed:                 1,133
-- Duplicates after city standardisation:    1,022
-- Cross-system duplicate records removed:  1,547
-- TOTAL DUPLICATE ROWS REMOVED:             3,702
--
-- Source: src/data_inventory.py
-- This is a raw-data cleaning result.
-- It cannot be recalculated from the cleaned orders table.
-- ============================================================


-- ============================================================
-- Q11: Number of raw rows explicitly stamped UTC
--
-- DOCUMENTED CLEANING RESULT:
-- Raw rows with timestamps explicitly ending in Z: 102,224
--
-- Source: Raw orders.csv, before timestamp conversion.
-- This is a raw-data inventory result.
-- It cannot be recalculated from the cleaned orders table.
-- ============================================================


-- ============================================================
-- Q12: Night orders per assigned user - Free Delivery vs Control
--
-- Includes every assigned customer, even customers with
-- zero night orders.
--
-- Lift = (Treatment average - Control average)
--        / Control average * 100
-- ============================================================



-- WITH night_orders_by_user AS (
--     SELECT
--         customer_id,
--         COUNT(*) AS night_order_count

--     FROM orders

--     WHERE status = 'DELIVERED'
--       AND is_test = 0
--       AND created_at_ist >= '2026-09-28 00:00:00'
--       AND created_at_ist < '2026-11-23 00:00:00'
--       AND CAST(STRFTIME('%H', created_at_ist) AS INTEGER) < 4

--     GROUP BY customer_id
-- ),

-- user_level AS (
--     SELECT
--         a.customer_id,
--         a.experiment_group,

--         COALESCE(n.night_order_count, 0)
--             AS night_order_count

--     FROM experiment_assignment a

--     LEFT JOIN night_orders_by_user n
--         ON a.customer_id = n.customer_id
-- ),

-- group_summary AS (
--     SELECT
--         experiment_group,

--         COUNT(*) AS assigned_users,

--         SUM(night_order_count) AS total_night_orders,

--         ROUND(
--             1.0 * SUM(night_order_count) / COUNT(*),
--             4
--         ) AS night_orders_per_user

--     FROM user_level

--     GROUP BY experiment_group
-- ),

-- group_values AS (
--     SELECT
--         MAX(
--             CASE
--                 WHEN experiment_group = 'control'
--                 THEN night_orders_per_user
--             END
--         ) AS control_orders_per_user,

--         MAX(
--             CASE
--                 WHEN experiment_group = 'free_delivery'
--                 THEN night_orders_per_user
--             END
--         ) AS free_delivery_orders_per_user

--     FROM group_summary
-- )

-- SELECT
--     g.experiment_group,
--     g.assigned_users,
--     g.total_night_orders,
--     g.night_orders_per_user,

--     ROUND(
--         100.0 * (
--             v.free_delivery_orders_per_user
--             - v.control_orders_per_user
--         ) / NULLIF(v.control_orders_per_user, 0),
--         2
--     ) AS treatment_lift_percentage

-- FROM group_summary g
-- CROSS JOIN group_values v

-- ORDER BY
--     CASE
--         WHEN g.experiment_group = 'control' THEN 1
--         ELSE 2
--     END;

