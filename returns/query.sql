SELECT brand,
       business_type,
       CASE WHEN order_date >= :recent_start THEN 'recent' ELSE 'baseline' END AS period,
       COUNT(*)      AS orders,
       SUM(returned) AS returns
FROM orders
GROUP BY brand, business_type, period;
