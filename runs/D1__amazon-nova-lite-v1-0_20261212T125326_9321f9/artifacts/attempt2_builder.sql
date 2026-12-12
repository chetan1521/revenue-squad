WITH monthly_trips AS (
  SELECT
    t.PULocationID AS pickup_zone_id,
    t.payment_type,
    t.fare_amount,
    t.tip_amount,
    t.total_amount,
    z.borough,
    z.zone
  FROM trips t
  LEFT JOIN zones z ON t.PULocationID = z.location_id
  WHERE t.tpep_pickup_datetime >= '2024-01-01' AND t.tpep_pickup_datetime < '2024-02-01'
),
  revenue_summary AS (
    SELECT
      pickup_zone_id,
      borough,
      zone,
      payment_type,
      CASE payment_type
        WHEN 0 THEN 'Flex fare / unspecified'
        WHEN 1 THEN 'Credit card'
        WHEN 2 THEN 'Cash'
        WHEN 3 THEN 'No charge'
        WHEN 4 THEN 'Dispute'
        WHEN 5 THEN 'Unknown'
        WHEN 6 THEN 'Voided trip'
        ELSE 'Unknown'
      END AS payment_type_label,
      COUNT(*) AS trips,
      SUM(fare_amount) AS fare_revenue,
      SUM(tip_amount) AS tip_revenue,
      SUM(fare_amount + tip_amount) AS revenue,
      SUM(total_amount) AS gross_billed,
      SUM(CASE WHEN fare_amount < 0 OR tip_amount < 0 THEN 1 ELSE 0 END) AS negative_amount_trips
    FROM monthly_trips
    GROUP BY pickup_zone_id, borough, zone, payment_type
  )
  SELECT
    pickup_zone_id,
    borough,
    zone,
    payment_type,
    payment_type_label,
    trips,
    fare_revenue,
    tip_revenue,
    revenue,
    gross_billed,
    negative_amount_trips
  FROM revenue_summary