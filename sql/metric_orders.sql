SELECT
    o.*,
    CASE WHEN commerce_eligible = 1 THEN gmv ELSE 0 END AS eligible_gmv,
    CASE WHEN commerce_eligible = 1 THEN freight ELSE 0 END AS eligible_freight
FROM (
    SELECT m.*,
           CASE WHEN {{commerce_eligible}} THEN 1 ELSE 0 END AS commerce_eligible,
           {{is_on_time}} AS is_on_time
    FROM order_metrics AS m
) AS o
