WITH monthly_trips AS (
  SELECT
    t.PULocationID AS pickup_zone_id,
    z.borough,
    z.zone,
    t.payment_type,
    COUNT(*) AS trips,
    SUM(t.fare_amount) AS fare_revenue,
    SUM(t.tip_amount) AS tip_revenue,
    SUM(t.fare_amount + t.tip_amount) AS revenue,
    SUM(t.total_amount) AS gross_billed,
    SUM(CASE WHEN t.fare_amount < 0 OR t.tip_amount < 0 THEN 1 ELSE 0 END) AS negative_amount_trips
  FROM trips t
  LEFT JOIN zones z ON z.location_id = t.PULocationID
  WHERE t.tpep_pickup_datetime >= '2025-01-01' AND t.tpep_pickup_datetime < '2025-02-01'
  GROUP BY t.PULocationID, z.borough, z.zone, t.payment_type
)
SELECT
  pickup_zone_id,
  borough,
  zone,
  payment_type,
  CASE payment_type
    WHEN 1 THEN 'Credit card'
    WHEN 2 THEN 'Cash'
    WHEN 3 THEN 'No charge'
    WHEN 4 THEN 'Dispute'
    WHEN 5 THEN 'Unknown'
    WHEN 6 THEN 'Voided trip'
    ELSE 'Flex fare / unspecified'
  END AS payment_type_label,
  trips,
  fare_revenue,
  tip_revenue,
  revenue,
  gross_billed,
  negative_amount_trips
FROM monthly_trips