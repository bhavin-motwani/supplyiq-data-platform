WITH lanes AS (
 SELECT origin_state,destination_state,count(*) AS shipments,count(straight_line_km) AS mapped_shipments,
        avg(straight_line_km) AS avg_straight_line_km,sum(seller_freight) AS freight,
        count(is_on_time) AS eligible_deliveries,100.0*avg(is_on_time) AS on_time_pct
 FROM analytics.seller_shipments WHERE commerce_eligible GROUP BY 1,2
), centers AS (
 SELECT state,avg(latitude) AS latitude,avg(longitude) AS longitude
 FROM analytics.dim_geography WHERE coordinate_samples>0 GROUP BY 1
)
SELECT l.*,o.latitude AS origin_latitude,o.longitude AS origin_longitude,
       d.latitude AS destination_latitude,d.longitude AS destination_longitude
FROM lanes l LEFT JOIN centers o ON o.state=l.origin_state LEFT JOIN centers d ON d.state=l.destination_state
ORDER BY shipments DESC,origin_state,destination_state;
