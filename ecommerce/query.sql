-- One row per delivered item, joined to its order, customer and product.
SELECT o.order_id,
       o.order_purchase_timestamp AS order_date,
       date(o.order_delivered_customer_date) > date(o.order_estimated_delivery_date) AS late,
       c.customer_unique_id AS customer_id,   -- customer_id changes with every order
       COALESCE(t.product_category_name_english, 'unknown') AS category,
       i.price
FROM order_items i
JOIN orders o ON o.order_id = i.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN products p ON p.product_id = i.product_id
LEFT JOIN categories t ON t.product_category_name = p.product_category_name
WHERE o.order_status = 'delivered';
