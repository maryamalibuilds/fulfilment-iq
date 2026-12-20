-- Run after ingestion and experiments. SQLite dialect.
-- 1. Real transaction demand by month; this is not warehouse throughput.
SELECT substr(o.ordered_at,1,7) AS month,
       COUNT(DISTINCT o.invoice) AS invoices,
       COUNT(*) AS unique_sku_lines,
       SUM(l.quantity) AS units
FROM orders o JOIN order_lines l USING(invoice)
GROUP BY month ORDER BY month;

-- 2. ABC-style SKU order frequency: use training data only.
WITH demand AS (
    SELECT l.sku, COUNT(*) AS frequency
    FROM order_lines l JOIN orders o USING(invoice)
    WHERE o.ordered_at < '2010-12-01'
    GROUP BY l.sku
), cumulative AS (
    SELECT sku, frequency,
           SUM(frequency) OVER (ORDER BY frequency DESC, sku ROWS UNBOUNDED PRECEDING) AS running_frequency,
           SUM(frequency) OVER () AS total_frequency
    FROM demand
)
SELECT sku, frequency, ROUND(100.0*running_frequency/total_frequency,2) AS cumulative_share_pct,
    CASE WHEN running_frequency <= total_frequency*0.8 THEN 'A'
         WHEN running_frequency <= total_frequency*0.95 THEN 'B' ELSE 'C' END AS demand_class
FROM cumulative ORDER BY frequency DESC,sku;

-- 3. Simulated operational KPIs by strategy, not realised business outcomes.
SELECT slotting,routing,COUNT(*) AS eligible_orders,
    ROUND(AVG(distance_m),2) AS mean_travel_m,
    ROUND(SUM(distance_m)/1000.0,2) AS total_km,
    ROUND(AVG(estimated_seconds)/60.0,2) AS mean_estimated_minutes,
    ROUND(COUNT(*)/(SUM(estimated_seconds)/3600.0),2) AS orders_per_active_hour
FROM simulation_results GROUP BY slotting,routing;

-- 4. Paired order-level comparison: avoids comparing different demand samples.
WITH baseline AS (
    SELECT invoice,distance_m,estimated_seconds FROM simulation_results
    WHERE slotting='random' AND routing='invoice'
), candidate AS (
    SELECT invoice,distance_m,estimated_seconds FROM simulation_results
    WHERE slotting='demand' AND routing='nearest'
)
SELECT COUNT(*) AS matched_orders,
    ROUND(100.0*(SUM(b.distance_m)-SUM(c.distance_m))/SUM(b.distance_m),2) AS travel_reduction_pct,
    ROUND(SUM(b.distance_m-c.distance_m)/1000.0,2) AS km_saved,
    ROUND(SUM(b.estimated_seconds-c.estimated_seconds)/3600.0,2) AS modelled_hours_saved
FROM baseline b JOIN candidate c USING(invoice);

-- 5. Monthly impact: paired demand.
WITH pairs AS (
    SELECT b.date,b.invoice,b.distance_m AS baseline_m,c.distance_m AS candidate_m
    FROM simulation_results b JOIN simulation_results c USING(invoice)
    WHERE b.slotting='random' AND b.routing='invoice' AND c.slotting='demand' AND c.routing='nearest'
)
SELECT substr(date,1,7) AS month,COUNT(*) AS eligible_orders,
    ROUND(AVG(baseline_m),2) AS baseline_mean_m,
    ROUND(AVG(candidate_m),2) AS candidate_mean_m
FROM pairs GROUP BY month ORDER BY month;
