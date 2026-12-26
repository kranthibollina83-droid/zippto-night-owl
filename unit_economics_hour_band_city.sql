
-- M2: Unit economics by city and hour band
-- Analysis period: 28 Sep 2026 to 22 Nov 2026
-- Night store costs: 2300 per enabled store per calendar night

WITH RECURSIVE calendar_nights(night_date) AS (
    SELECT DATE('2026-09-28')

    UNION ALL

    SELECT DATE(night_date, '+1 day')
    FROM calendar_nights
    WHERE night_date < DATE('2026-11-22')
),

night_count AS (
    SELECT COUNT(*) AS total_nights
    FROM calendar_nights
),

night_store_cost AS (
    SELECT
        s.city,
        COUNT(*) * nc.total_nights * 2300.0 AS store_cost
    FROM stores s
    CROSS JOIN night_count nc
    WHERE s.night_enabled = 1
    GROUP BY s.city, nc.total_nights
),

banded_orders AS (
    SELECT
        o.order_id,
        o.city,
        CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) AS order_hour,
        o.gmv,
        o.discount,
        o.delivery_fee,
        c.rider_cost_per_order,

        CASE
            WHEN CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER)
                 BETWEEN 0 AND 3
                THEN 'Night (00-04)'

            WHEN CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER)
                 BETWEEN 4 AND 5
                THEN 'Early Morning (04-06)'

            WHEN CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER)
                 BETWEEN 6 AND 21
                THEN 'Day (06-22)'

            ELSE 'Late Evening (22-24)'
        END AS hour_band

    FROM orders o

    JOIN cost_rider_by_hour c
        ON CAST(STRFTIME('%H', o.created_at_ist) AS INTEGER) = c.hour

    WHERE o.status = 'DELIVERED'
      AND o.is_test = 0
      AND o.created_at_ist >= '2026-09-28 00:00:00'
      AND o.created_at_ist <  '2026-11-23 00:00:00'
),

city_band_summary AS (
    SELECT
        city,
        hour_band,
        COUNT(*) AS order_count,
        SUM(gmv) AS total_gmv,
        SUM(discount) AS total_discount,
        SUM(delivery_fee) AS total_delivery_fee,

        SUM(
            0.22 * (gmv - discount) + delivery_fee
        ) AS net_revenue,

        SUM(rider_cost_per_order) AS total_rider_cost,
        COUNT(*) * 7.0 AS total_packaging_cost

    FROM banded_orders
    GROUP BY city, hour_band
),

final_results AS (
    SELECT
        b.city,
        b.hour_band,
        b.order_count,
        b.total_gmv,
        b.total_discount,
        b.total_delivery_fee,
        b.net_revenue,
        b.total_rider_cost,
        b.total_packaging_cost,

        CASE
            WHEN b.hour_band = 'Night (00-04)'
                THEN COALESCE(n.store_cost, 0)
            ELSE 0
        END AS store_cost,

        b.net_revenue
        - b.total_rider_cost
        - b.total_packaging_cost
        - CASE
            WHEN b.hour_band = 'Night (00-04)'
                THEN COALESCE(n.store_cost, 0)
            ELSE 0
          END AS total_contribution

    FROM city_band_summary b
    LEFT JOIN night_store_cost n
        ON b.city = n.city
)

SELECT
    city,
    hour_band,
    order_count,
    ROUND(total_gmv, 2) AS total_gmv,
    ROUND(total_discount, 2) AS total_discount,
    ROUND(total_delivery_fee, 2) AS total_delivery_fee,
    ROUND(net_revenue, 2) AS net_revenue,
    ROUND(total_rider_cost, 2) AS total_rider_cost,
    ROUND(total_packaging_cost, 2) AS total_packaging_cost,
    ROUND(store_cost, 2) AS store_cost,
    ROUND(total_contribution, 2) AS total_contribution,
    ROUND(total_contribution / order_count, 2)
        AS contribution_per_order

FROM final_results

ORDER BY
    city,
    CASE hour_band
        WHEN 'Night (00-04)' THEN 1
        WHEN 'Early Morning (04-06)' THEN 2
        WHEN 'Day (06-22)' THEN 3
        WHEN 'Late Evening (22-24)' THEN 4
    END;
