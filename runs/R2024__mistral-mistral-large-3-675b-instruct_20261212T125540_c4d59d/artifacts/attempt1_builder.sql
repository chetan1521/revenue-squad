
WITH monthly_trips AS (
    SELECT
        t.PULocationID AS pickup_zone_id,
        z.borough,
        z.zone,
        t.payment_type,
        CASE
            WHEN t.payment_type = 0 THEN 'Flex fare / unspecified'
            WHEN t.payment_type = 1 THEN 'Credit card'
            WHEN t.payment_type = 2 THEN 'Cash'
            WHEN t.payment_type = 3 THEN 'No charge'
            WHEN t.payment_type = 4 THEN 'Dispute'
            WHEN t.payment_type = 5 THEN 'Unknown'
            WHEN t.payment_type = 6 THEN 'Voided trip'
        END AS payment_type_label,
        t.fare_amount,
        t.tip_amount,
        t.total_amount,
        CASE WHEN t.fare_amount < 0 OR t.tip_amount < 0 THEN 1 ELSE 0 END AS negative_amount_flag
    FROM trips t
    LEFT JOIN zones z ON z.location_id = t.PULocationID
    WHERE EXTRACT(YEAR FROM t.tpep_pickup_datetime) = 2024
      AND EXTRACT(MONTH FROM t.tpep_pickup_datetime) = 1
)
SELECT
    pickup_zone_id,
    borough,
    zone,
    payment_type,
    payment_type_label,
    COUNT(*) AS trips,
    SUM(fare_amount) AS fare_revenue,
    SUM(tip_amount) AS tip_revenue,
    SUM(fare_amount + tip_amount) AS revenue,
    SUM(total_amount) AS gross_billed,
    SUM(negative_amount_flag) AS negative_amount_trips
FROM monthly_trips
GROUP BY pickup_zone_id, borough, zone, payment_type, payment_type_label
ORDER BY pickup_zone_id, payment_type;
  