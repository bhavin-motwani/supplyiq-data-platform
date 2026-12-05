SELECT status,count(*) AS orders,count(*) FILTER (WHERE payment_records=0) AS orders_without_payment,
       count(*) FILTER (WHERE abs(difference)>0.01) AS differences_over_cent,
       sum(payment_amount) AS payments,sum(item_value+freight) AS item_and_freight,
       sum(difference) AS net_difference,sum(abs(difference)) AS absolute_difference
FROM analytics.payment_reconciliation GROUP BY 1 ORDER BY orders DESC;
