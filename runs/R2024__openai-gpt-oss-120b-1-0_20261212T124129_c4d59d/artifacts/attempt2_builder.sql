WITH filtered AS (
  SELECT *
  FROM trips
  WHERE tpep_pickup_datetime >= TIMESTAMP '2024-01-01'
    AND tpep_pickup_datetime < TIMESTAMP '2024-02-01'
)
SELECT
  f.PULocationID AS pickup_zone_id,
  COALESCE(z.borough, '') AS borough,
  COALESCE(z.zone, '') AS zone,
  f.payment_type,
  CASE f.payment_type
    WHEN 0 THEN 'Flex fare / unspecified'
    WHEN 1 THEN 'Credit card'
    WHEN 2 THEN 'Cash'
    WHEN 3 THEN 'No charge'
    WHEN 4 THEN 'Dispute'
    WHEN 5 THEN 'Unknown'
    WHEN 6 THEN 'Voided trip'
  END AS payment_type_label,
  CAST(COUNT(*) AS INTEGER) AS trips,
  CAST(SUM(f.fare_amount) AS NUMERIC) AS fare_revenue,
  CAST(SUM(f.tip_amount) AS NUMERIC) AS tip_revenue,
  CAST(SUM(f.fare_amount + f.tip_amount) AS NUMERIC) AS revenue,
  CAST(SUM(f.total_amount) AS NUMERIC) AS gross_billed,
  CAST(SUM(CASE WHEN f.fare_amount < 0 OR f.tip_amount < 0 THEN 1 ELSE 0 END) AS INTEGER) AS negative_amount_trips
FROM filtered f
LEFT JOIN zones z ON z.location_id = f.PULocationID
GROUP BY f.PULocationID, z.borough, z.zone, f.payment_type
ORDER BY f.PULocationID, f.payment_type;