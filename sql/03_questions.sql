-- =====================================================================
-- 03_questions.sql | the 12 business questions (DuckDB SQL)
-- Every query reads the cleaned tables built by 01/02:
--   orders_clean  one row per cleaned DELIVERED order (IST, 4 cities, no tests/dupes)
--   order_margin  orders_clean + cost build-up
--   refunds       refund rows linked to their order (time attributes come from the order)
-- Night = order placed 00:00-03:59:59 IST. Launch = 2026-09-28 00:00 IST.
-- =====================================================================

-- @Q1 | Delivered orders after cleaning (all 16 weeks)
select count(*) as delivered_orders from orders_clean;

-- @Q2 | Net GMV (GMV - refunds) by city since launch, ranked
select rank() over (order by sum(gmv - refund_gmv) desc) as rnk, city,
       round(sum(gmv),2) as gmv, round(sum(refund_gmv),2) as refunds,
       round(sum(gmv - refund_gmv),2) as net_gmv
from orders_clean where is_post_launch group by city order by net_gmv desc;

-- @Q3 | Share of orders since launch that are night orders (%)
select count(*) filter (where day_night='Night') as night_orders, count(*) as all_orders,
       round(100.0 * count(*) filter (where day_night='Night') / count(*), 2) as night_share_pct
from orders_clean where is_post_launch;

-- @Q4 | Average order value (GMV), night vs day, since launch
select day_night, count(*) as orders, round(avg(gmv),2) as aov
from orders_clean where is_post_launch group by day_night order by day_night desc;

-- @Q5 | On-time % (delivered_minutes <= promised_minutes), night vs day, since launch
select day_night, count(*) as orders, round(100.0 * avg(on_time::int),2) as on_time_pct
from orders_clean where is_post_launch group by day_night order by day_night desc;

-- @Q6 | Contribution margin per order, night vs day, since launch
-- CM = 0.22*(GMV-discount)+delivery_fee - rider_cost(hour) - 7 packaging - night store cost
-- (night store cost = all 16 stores x 56 nights x 2,300, empty store-nights included)
select day_night, count(*) as orders,
       round(avg(net_revenue),2) as net_revenue_po,
       round(avg(rider_cost),2) as rider_po, round(avg(packaging_cost),2) as packaging_po,
       round(avg(store_cost_alloc + empty_night_alloc),2) as night_store_po,
       round(avg(cm),2) as cm_per_order
from order_margin where is_post_launch group by day_night order by day_night desc;

-- @Q7 | City with the most negative CM per night order
select city, count(*) as night_orders, round(avg(cm),2) as cm_per_night_order,
       round(sum(cm),0) as total_cm
from order_margin where is_post_launch and day_night='Night'
group by city order by cm_per_night_order;

-- @Q8 | Night repeat rate: % of customers with a night order since launch who placed 2+ night orders
with c as (select customer_id, count(*) as n from orders_clean
           where is_post_launch and day_night='Night' group by customer_id)
select count(*) as night_customers, count(*) filter (where n >= 2) as repeat_customers,
       round(100.0 * count(*) filter (where n >= 2) / count(*), 2) as night_repeat_rate_pct
from c;

-- @Q9 | Refund rate (refunded GMV as % of GMV), night vs day, since launch
select day_night, round(sum(gmv),2) as gmv, round(sum(refund_gmv),2) as refunded_gmv,
       round(100.0 * sum(refund_gmv) / sum(gmv),2) as refund_rate_pct
from orders_clean where is_post_launch group by day_night order by day_night desc;

-- @Q10 | Duplicate order rows removed
select count(*) as duplicate_rows_removed from removed_duplicates;

-- @Q11 | Raw rows whose timestamp is stamped in UTC
select count(*) as raw_rows_utc from raw_orders where created_at like '%Z';

-- @Q12 | Experiment: night orders per assigned user since launch, free-delivery vs control
with users as (select experiment_group, count(*) as assigned_users from experiment_assignment group by 1),
     n as (select exp_group as experiment_group, count(*) as night_orders
           from orders_clean where is_post_launch and day_night='Night' group by 1)
select u.experiment_group, u.assigned_users, n.night_orders,
       round(n.night_orders * 1.0 / u.assigned_users, 4) as night_orders_per_user
from users u join n using (experiment_group) order by experiment_group desc;
