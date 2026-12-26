-- =====================================================================
-- 04_unit_economics_tables.sql | M2 tables: margin build-up by hour band and city
-- =====================================================================

-- @T1 | CM build-up per order by hour band (since launch)
select hour_band, count(*) as orders,
       round(avg(gmv),2) as gmv_po, round(avg(discount),2) as discount_po,
       round(0.22*avg(gmv-discount),2) as goods_margin_po, round(avg(delivery_fee),2) as delivery_fee_po,
       round(avg(net_revenue),2) as net_revenue_po,
       round(avg(rider_cost),2) as rider_po, round(avg(packaging_cost),2) as packaging_po,
       round(avg(store_cost_alloc+empty_night_alloc),2) as night_store_po,
       round(avg(cm),2) as cm_po, round(avg(cm_refund_adj),2) as cm_refund_adj_po
from order_margin where is_post_launch group by hour_band order by hour_band;

-- @T2 | CM per order by city x day/night (since launch)
select city, day_night, count(*) as orders,
       round(avg(net_revenue),2) as net_revenue_po, round(avg(rider_cost),2) as rider_po,
       round(avg(store_cost_alloc+empty_night_alloc),2) as night_store_po,
       round(avg(cm),2) as cm_po, round(sum(cm),0) as total_cm
from order_margin where is_post_launch group by all order by city, day_night desc;

-- @T3 | CM per order by city x hour band (since launch)
select city, hour_band, count(*) as orders, round(avg(cm),2) as cm_po
from order_margin where is_post_launch group by all order by city, hour_band;

-- @T4 | Night economics by week (is the loss closing?)
select week_no, count(*) as night_orders, round(count(*)/ (16*7.0),2) as orders_per_store_night,
       round(avg(cm_before_store),2) as cm_before_store_po,
       round(avg(store_cost_alloc+empty_night_alloc),2) as store_po, round(avg(cm),2) as cm_po,
       round(sum(cm),0) as total_cm
from order_margin where is_post_launch and day_night='Night' group by week_no order by week_no;

-- @T5 | Night: pre-store-cost margin and break-even volume per city
with c as (select city, count(*) as orders, avg(cm_before_store) as cm_pre
           from order_margin where is_post_launch and day_night='Night' group by city)
select city, orders, round(orders/(4*56.0),1) as orders_per_store_night,
       round(cm_pre,2) as cm_before_store_po,
       round(2300/cm_pre,1) as breakeven_orders_per_store_night,
       round(orders*cm_pre - 4*56*2300,0) as night_profit_inr
from c order by city;

-- @T6 | Night by fee group (free-delivery waives the 25 fee)
select exp_group, count(*) as orders, round(avg(delivery_fee),2) as fee_po,
       round(avg(net_revenue),2) as net_rev_po, round(avg(cm_before_store),2) as cm_before_store_po,
       round(100*avg((promo_code is not null)::int),1) as promo_pct
from order_margin where is_post_launch and day_night='Night' group by exp_group;
