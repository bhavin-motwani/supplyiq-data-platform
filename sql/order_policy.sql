-- commerce_eligible
status NOT IN ('canceled', 'unavailable')
-- is_on_time
CASE WHEN status = 'delivered' AND late IN (0, 1) THEN 1 - late END
-- minimum_seller_orders
20
