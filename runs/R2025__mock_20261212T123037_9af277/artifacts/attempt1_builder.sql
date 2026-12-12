WITH t AS (
  SELECT * FROM trips
  WHERE tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
    AND tpep_pickup_datetime < TIMESTAMP '2025-01-01' + INTERVAL 1 MONTH
)
SELECT
  t.PULocationID AS pickup_zone_id,
  z.borough,
  z.zone,
  t.payment_type,
  CASE t.payment_type WHEN 0 THEN 'Flex fare / unspecified' WHEN 1 THEN 'Credit card' WHEN 2 THEN 'Cash' WHEN 3 THEN 'No charge' WHEN 4 THEN 'Dispute' WHEN 5 THEN 'Unknown' WHEN 6 THEN 'Voided trip' END AS payment_type_label,
  count(*) AS trips,
  sum(t.fare_amount) AS fare_revenue,
  sum(t.tip_amount) AS tip_revenue,
  sum(t.fare_amount + t.tip_amount) AS revenue,
  sum(t.total_amount) AS gross_billed,
  count(*) FILTER (WHERE t.fare_amount < 0 OR t.tip_amount < 0) AS negative_amount_trips
FROM t
LEFT JOIN zones z ON z.location_id = t.PULocationID
GROUP BY ALL
ORDER BY pickup_zone_id, payment_type