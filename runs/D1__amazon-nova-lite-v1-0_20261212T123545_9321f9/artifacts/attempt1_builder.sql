WITH monthly_trips AS (
  SELECT
    t.PULocationID AS pickup_zone_id,
    z.borough,
    z.zone,
    t.payment_type,
    CASE t.payment_type
      WHEN 1 THEN 'Credit card'
      WHEN 2 THEN 'Cash'
      WHEN 3 THEN 'No charge'
      WHEN 4 THEN 'Dispute'
      WHEN 5 THEN 'Unknown'
      WHEN 6 THEN 'Voided trip'
      ELSE 'Flex fare / unspecified'
    END AS payment_type_label,
    t.fare_amount,
    t.tip_amount,
    t.total_amount,
    t.fare_amount < 0 OR t.tip_amount < 0 AS negative_amount
  FROM trips t
  LEFT JOIN zones z ON z.location_id = t.PULocationID
  WHERE t.tpep_pickup_datetime >= '2024-01-01' AND t.tpep_pickup_datetime < '2024-02-01'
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
  SUM(CASE WHEN negative_amount THEN 1 ELSE 0 END) AS negative_amount_trips
FROM monthly_trips
GROUP BY pickup_zone_id, borough, zone, payment_type, payment_type_label
ORDER BY pickup_zone_id, payment_type