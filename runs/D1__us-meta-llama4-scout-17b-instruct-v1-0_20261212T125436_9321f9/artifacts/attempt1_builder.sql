
    WITH 
    target_trips AS (
      SELECT 
        t.PULocationID AS pickup_zone_id,
        t.payment_type,
        t.fare_amount,
        t.tip_amount,
        t.total_amount,
        CASE 
          WHEN t.fare_amount < 0 OR t.tip_amount < 0 THEN 1 
          ELSE 0 
        END AS is_negative_fare,
        z.borough,
        z.zone
      FROM 
        trips t
      LEFT JOIN 
        zones z ON z.location_id = t.PULocationID
      WHERE 
        EXTRACT(MONTH FROM t.tpep_pickup_datetime) = 1 
        AND EXTRACT(YEAR FROM t.tpep_pickup_datetime) = 2024
    )
    SELECT 
      pickup_zone_id,
      borough,
      zone,
      payment_type,
      CASE 
        WHEN payment_type = 0 THEN 'Flex fare / unspecified'
        WHEN payment_type = 1 THEN 'Credit card'
        WHEN payment_type = 2 THEN 'Cash'
        WHEN payment_type = 3 THEN 'No charge'
        WHEN payment_type = 4 THEN 'Dispute'
        WHEN payment_type = 5 THEN 'Unknown'
        WHEN payment_type = 6 THEN 'Voided trip'
      END AS payment_type_label,
      COUNT(*) AS trips,
      SUM(fare_amount) AS fare_revenue,
      SUM(tip_amount) AS tip_revenue,
      SUM(fare_amount + tip_amount) AS revenue,
      SUM(total_amount) AS gross_billed,
      SUM(is_negative_fare) AS negative_amount_trips
    FROM 
      target_trips
    GROUP BY 
      pickup_zone_id, borough, zone, payment_type
  