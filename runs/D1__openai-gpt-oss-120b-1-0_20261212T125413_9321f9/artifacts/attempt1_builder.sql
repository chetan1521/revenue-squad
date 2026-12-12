WITH filtered AS (
    SELECT *
    FROM trips
    WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01'
      AND tpep_pickup_datetime < TIMESTAMP '2024-02-01'
),
 labeled AS (
    SELECT f.*, 
           CASE f.payment_type
               WHEN 0 THEN 'Flex fare / unspecified'
               WHEN 1 THEN 'Credit card'
               WHEN 2 THEN 'Cash'
               WHEN 3 THEN 'No charge'
               WHEN 4 THEN 'Dispute'
               WHEN 5 THEN 'Unknown'
               WHEN 6 THEN 'Voided trip'
               ELSE 'Other'
           END AS payment_type_label
    FROM filtered f
)
SELECT
    l.PULocationID AS pickup_zone_id,
    z.borough,
    z.zone,
    l.payment_type,
    l.payment_type_label,
    COUNT(*) AS trips,
    SUM(l.fare_amount) AS fare_revenue,
    SUM(l.tip_amount) AS tip_revenue,
    SUM(l.fare_amount + l.tip_amount) AS revenue,
    SUM(l.total_amount) AS gross_billed,
    SUM(CASE WHEN l.fare_amount < 0 OR l.tip_amount < 0 THEN 1 ELSE 0 END) AS negative_amount_trips
FROM labeled l
LEFT JOIN zones z ON z.location_id = l.PULocationID
GROUP BY l.PULocationID, z.borough, z.zone, l.payment_type, l.payment_type_label
ORDER BY pickup_zone_id, payment_type;