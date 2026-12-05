WITH sizes AS (
 SELECT cohort_month,count(*) AS cohort_customers FROM analytics.customer_cohort_activity
 WHERE active_month=cohort_month GROUP BY 1
), activity AS (
 SELECT cohort_month,active_month,count(*) AS active_customers
 FROM analytics.customer_cohort_activity GROUP BY 1,2
)
SELECT s.cohort_month,m.month AS active_month,
       (extract(year FROM age(m.month,s.cohort_month))*12+extract(month FROM age(m.month,s.cohort_month)))::int AS month_age,
       s.cohort_customers,coalesce(a.active_customers,0) AS active_customers,
       100.0*coalesce(a.active_customers,0)/s.cohort_customers AS retention_pct
FROM sizes s JOIN analytics.monthly_operations c ON c.month=s.cohort_month AND c.comparable
JOIN analytics.monthly_operations m ON m.month>=s.cohort_month AND m.comparable
LEFT JOIN activity a ON a.cohort_month=s.cohort_month AND a.active_month=m.month
ORDER BY 1,2;
