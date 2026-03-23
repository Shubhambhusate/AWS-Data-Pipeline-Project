-- =============================================================================
-- E-Commerce Analytics - Athena SQL Queries
-- =============================================================================
-- Run these in the Athena Console after:
--   1. Glue Crawler has cataloged your processed data
--   2. (Optional) Glue ETL job has created analytics datasets
--
-- Database: ecommerce_db
-- =============================================================================


-- ---------------------------------------------------------------------------
-- BASIC QUERIES (Start Here)
-- ---------------------------------------------------------------------------

-- Preview the processed orders data
SELECT * FROM ecommerce_db.processed_orders LIMIT 10;

-- Count total records and unique orders
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    COUNT(DISTINCT customer_id) AS unique_customers
FROM ecommerce_db.processed_orders;

-- Date range of available data
SELECT
    MIN(order_date) AS earliest_order,
    MAX(order_date) AS latest_order
FROM ecommerce_db.processed_orders;


-- ---------------------------------------------------------------------------
-- REVENUE ANALYTICS
-- ---------------------------------------------------------------------------

-- Revenue by product category
SELECT
    category,
    COUNT(DISTINCT order_id) AS total_orders,
    SUM(CAST(line_total AS double)) AS total_revenue,
    SUM(CAST(quantity AS int)) AS items_sold,
    ROUND(AVG(CAST(line_total AS double)), 2) AS avg_item_revenue
FROM ecommerce_db.processed_orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY category
ORDER BY total_revenue DESC;

-- Top 10 products by revenue
SELECT
    product_id,
    product_name,
    category,
    SUM(CAST(line_total AS double)) AS total_revenue,
    SUM(CAST(quantity AS int)) AS total_sold
FROM ecommerce_db.processed_orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY product_id, product_name, category
ORDER BY total_revenue DESC
LIMIT 10;

-- Monthly revenue trend
SELECT
    SUBSTR(order_date, 1, 7) AS month,
    COUNT(DISTINCT order_id) AS total_orders,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS total_revenue,
    ROUND(AVG(CAST(total_amount AS double)), 2) AS avg_order_value
FROM ecommerce_db.processed_orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY SUBSTR(order_date, 1, 7)
ORDER BY month;


-- ---------------------------------------------------------------------------
-- ORDER ANALYTICS
-- ---------------------------------------------------------------------------

-- Daily order count
SELECT
    SUBSTR(order_date, 1, 10) AS order_day,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS daily_revenue
FROM ecommerce_db.processed_orders
GROUP BY SUBSTR(order_date, 1, 10)
ORDER BY order_day;

-- Order status breakdown
SELECT
    order_status,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(100.0 * COUNT(DISTINCT order_id) / (SELECT COUNT(DISTINCT order_id) FROM ecommerce_db.processed_orders), 1) AS percentage
FROM ecommerce_db.processed_orders
GROUP BY order_status
ORDER BY order_count DESC;

-- Average order value
SELECT
    ROUND(AVG(CAST(total_amount AS double)), 2) AS avg_order_value,
    ROUND(MIN(CAST(total_amount AS double)), 2) AS min_order_value,
    ROUND(MAX(CAST(total_amount AS double)), 2) AS max_order_value
FROM (
    SELECT DISTINCT order_id, total_amount
    FROM ecommerce_db.processed_orders
    WHERE order_status NOT IN ('cancelled', 'returned')
);

-- Orders by payment method
SELECT
    payment_method,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS total_revenue
FROM ecommerce_db.processed_orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY payment_method
ORDER BY total_revenue DESC;


-- ---------------------------------------------------------------------------
-- CUSTOMER ANALYTICS
-- ---------------------------------------------------------------------------

-- Orders by country
SELECT
    customer_country,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS total_revenue
FROM ecommerce_db.processed_orders
GROUP BY customer_country
ORDER BY total_revenue DESC;

-- Top 10 states by revenue (US only)
SELECT
    customer_state,
    COUNT(DISTINCT order_id) AS total_orders,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS total_revenue
FROM ecommerce_db.processed_orders
WHERE customer_country = 'US'
GROUP BY customer_state
ORDER BY total_revenue DESC
LIMIT 10;

-- Repeat customers (customers with more than 1 order)
SELECT
    customer_id,
    customer_name,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(CAST(total_amount AS double)), 2) AS lifetime_value
FROM ecommerce_db.processed_orders
GROUP BY customer_id, customer_name
HAVING COUNT(DISTINCT order_id) > 1
ORDER BY lifetime_value DESC;


-- ---------------------------------------------------------------------------
-- DISCOUNT ANALYTICS
-- ---------------------------------------------------------------------------

-- Revenue impact of discounts
SELECT
    CAST(discount_percent AS int) AS discount_tier,
    COUNT(*) AS items_sold,
    ROUND(SUM(CAST(line_total AS double)), 2) AS total_revenue,
    ROUND(AVG(CAST(unit_price AS double)), 2) AS avg_original_price
FROM ecommerce_db.processed_orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY CAST(discount_percent AS int)
ORDER BY discount_tier;


-- ---------------------------------------------------------------------------
-- CANCELLATION ANALYSIS
-- ---------------------------------------------------------------------------

-- Cancellation rate by category
SELECT
    category,
    COUNT(DISTINCT CASE WHEN order_status = 'cancelled' THEN order_id END) AS cancelled_orders,
    COUNT(DISTINCT order_id) AS total_orders,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN order_status = 'cancelled' THEN order_id END) / COUNT(DISTINCT order_id), 1) AS cancel_rate_pct
FROM ecommerce_db.processed_orders
GROUP BY category
ORDER BY cancel_rate_pct DESC;


-- ---------------------------------------------------------------------------
-- ADVANCED: CREATE OPTIMIZED TABLE (CTAS)
-- ---------------------------------------------------------------------------

-- Convert processed CSV data to Parquet with partitioning for faster queries
-- This creates a new table in the Glue Catalog with Parquet files in S3

-- CREATE TABLE ecommerce_db.orders_parquet
-- WITH (
--     format = 'PARQUET',
--     external_location = 's3://shubham-ecommerce-analytics/orders_parquet/',
--     partitioned_by = ARRAY['customer_country']
-- ) AS
-- SELECT
--     order_id, customer_id, customer_name, customer_email,
--     customer_city, customer_state,
--     order_date, order_status, payment_method,
--     CAST(subtotal AS double) AS subtotal,
--     CAST(tax_amount AS double) AS tax_amount,
--     CAST(shipping_cost AS double) AS shipping_cost,
--     CAST(total_amount AS double) AS total_amount,
--     product_id, product_name, category,
--     CAST(quantity AS int) AS quantity,
--     CAST(unit_price AS double) AS unit_price,
--     CAST(discount_percent AS int) AS discount_percent,
--     CAST(line_total AS double) AS line_total,
--     customer_country
-- FROM ecommerce_db.processed_orders;
