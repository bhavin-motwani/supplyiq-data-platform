SELECT payment_type,installments,count(*) AS payment_records,sum(amount) AS amount,avg(amount) AS avg_payment
FROM analytics.fact_payments GROUP BY 1,2 ORDER BY 1,2;
