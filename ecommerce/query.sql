SELECT o.order_id, o.order_date, c.customer_id, p.product_category, o.revenue
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
JOIN products p ON o.product_id = p.product_id
WHERE o.status = 'completed';
