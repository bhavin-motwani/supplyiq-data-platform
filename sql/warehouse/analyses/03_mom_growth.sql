WITH monthly AS (
 SELECT *, lag(month) OVER (ORDER BY month) AS prior_month,
        lag(orders) OVER (ORDER BY month) AS prior_orders,
        lag(comparable) OVER (ORDER BY month) AS prior_comparable
 FROM analytics.monthly_operations
)
SELECT month, orders, prior_orders,
       100.0*(orders-prior_orders)/nullif(prior_orders,0) AS mom_order_growth_pct
FROM monthly WHERE comparable AND prior_comparable AND prior_month=month-interval '1 month'
ORDER BY month;
