WITH filtered AS (
    SELECT *
    FROM trips
    WHERE tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
      AND tpep_pickup_datetime < TIMESTAMP '2025-02-01'
)
SELECT
    f.PULocationID AS pickup_zone_id,
    z.borough,
    z.zone,
    f.payment_type,
    CASE f.payment_type
        WHEN 0 THEN 'Flex fare / unspecified'
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE 'Other'
    END AS payment_type_label,
    COUNT(*) AS trips,
    SUM(f.fare_amount) AS fare_revenue,
    SUM(f.tip_amount) AS tip_revenue,
    SUM(f.fare_amount + f.tip_amount) AS revenue,
    SUM(f.total_amount) AS gross_billed,
    SUM(CASE WHEN f.fare_amount < 0 OR f.tip_amount < 0 THEN 1 ELSE 0 END) AS negative_amount_trips
FROM filtered f
LEFT JOIN zones z ON z.location_id = f.PULocationID
GROUP BY
    f.PULocationID,
    z.borough,
    z.zone,
    f.payment_type,
    CASE f.payment_type
        WHEN 0 THEN 'Flex fare / unspecified'
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE 'Other'
    END
ORDER BY pickup_zone_id, payment_type;