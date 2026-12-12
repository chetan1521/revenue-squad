SELECT
  t.PULocationID AS pickup_zone_id,
  z.borough AS borough,
  z.zone AS zone,
  t.payment_type AS payment_type,
  CASE t.payment_type
    WHEN 0 THEN 'Flex fare / unspecified'
    WHEN 1 THEN 'Credit card'
    WHEN 2 THEN 'Cash'
    WHEN 3 THEN 'No charge'
    WHEN 4 THEN 'Dispute'
    WHEN 5 THEN 'Unknown'
    WHEN 6 THEN 'Voided trip'
    ELSE NULL
  END AS payment_type_label,
  CAST(COUNT(*) AS INTEGER) AS trips,
  SUM(t.fare_amount) AS fare_revenue,
  SUM(t.tip_amount) AS tip_revenue,
  SUM(t.fare_amount + t.tip_amount) AS revenue,
  SUM(t.total_amount) AS gross_billed,
  CAST(SUM(CASE WHEN t.fare_amount < 0 OR t.tip_amount < 0 THEN 1 ELSE 0 END) AS INTEGER) AS negative_amount_trips
FROM trips AS t
LEFT JOIN zones AS z
  ON z.location_id = t.PULocationID
WHERE t.tpep_pickup_datetime >= TIMESTAMP '2024-01-01 00:00:00'
  AND t.tpep_pickup_datetime < TIMESTAMP '2024-02-01 00:00:00'
GROUP BY t.PULocationID, z.borough, z.zone, t.payment_type