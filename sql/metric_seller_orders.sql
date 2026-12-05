SELECT DISTINCT
    i.seller_id, o.order_id, o.region, o.purchase_date, o.is_on_time,
    {{minimum_seller_orders}} AS minimum_eligible_orders
FROM order_items AS i
JOIN analytics_orders AS o ON o.order_id = i.order_id
WHERE o.is_on_time IS NOT NULL AND i.seller_id IS NOT NULL
