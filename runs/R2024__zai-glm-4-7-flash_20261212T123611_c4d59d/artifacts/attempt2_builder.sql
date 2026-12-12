WITH filtered_trips AS (
    SELECT
        tpep_pickup_datetime,
        PULocationID AS pickup_zone_id,
        payment_type,
        fare_amount,
        tip_amount,
        total_amount
    FROM trips
    WHERE tpep_pickup_datetime >= '2024-01-01' AND tpep_pickup_datetime < '2024-02-01'
),
revenue_metrics AS (
    SELECT
        pickup_zone_id,
        payment_type,
        COUNT(*) AS trips,
        SUM(fare_amount) AS fare_revenue,
        SUM(tip_amount) AS tip_revenue,
        SUM(total_amount) AS gross_billed,
        SUM(CASE WHEN fare_amount < 0 OR tip_amount < 0 THEN 1 ELSE 0 END) AS negative_amount_trips
    FROM filtered_trips
    GROUP BY pickup_zone_id, payment_type
)
SELECT
    r.pickup_zone_id,
    z.borough,
    z.zone,
    r.payment_type,
    CASE r.payment_type
        WHEN 0 THEN 'Flex fare / unspecified'
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE NULL
    END AS payment_type_label,
    r.trips,
    r.fare_revenue,
    r.tip_revenue,
    r.fare_revenue + r.tip_revenue AS revenue,
    r.gross_billed,
    r.negative_amount_trips
FROM revenue_metrics r
LEFT JOIN zones z ON z.location_id = r.pickup_zone_id
ORDER BY pickup_zone_id, payment_type