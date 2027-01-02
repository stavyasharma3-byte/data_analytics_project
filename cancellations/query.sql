-- Weekly cancellation counts per country, with each country's earlier totals.
WITH clean AS (
    SELECT DISTINCT invoice, stock_code, quantity, invoice_date, price, customer_id, country
    FROM transactions
    -- product lines only: postage, fees and manual adjustments are left out
    WHERE stock_code GLOB '[0-9][0-9][0-9][0-9][0-9]*'
      AND price > 0
      AND (invoice LIKE 'C%' OR quantity > 0)
),
weekly AS (
    SELECT country,
           date(invoice_date, 'weekday 0', '-6 days') AS week_start,   -- Monday
           COUNT(*) AS order_lines,
           SUM(invoice LIKE 'C%') AS cancelled_lines
    FROM clean
    GROUP BY country, week_start
)
SELECT country, week_start, order_lines, cancelled_lines,
       SUM(order_lines) OVER earlier AS prior_lines,
       SUM(cancelled_lines) OVER earlier AS prior_cancelled
FROM weekly
WINDOW earlier AS (PARTITION BY country ORDER BY week_start
                   ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
ORDER BY country, week_start;
