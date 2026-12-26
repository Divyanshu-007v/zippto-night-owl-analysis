-- =====================================================================
-- 02_unit_economics.sql | night store cost + contribution margin per order
-- Cost sheet: gross margin on goods 22%, packaging 7/order, night store cost
-- 2,300 per night-enabled store per night since launch (spread over that
-- store-night's orders; store-nights with no orders still cost money).
-- Net revenue = 0.22*(GMV - discount) + delivery fee.
-- CM = net revenue - rider cost (by hour) - packaging - night store cost.
-- =====================================================================

-- every (night-enabled store, night) since launch, up to the last data date
create or replace table store_nights as
with nights as (
  select cast(d as date) as night_date
  from generate_series(date '2026-09-28', date '2026-11-22', interval 1 day) t(d)
)
select s.store_id, s.city, n.night_date,
       2300.0 as store_night_cost,
       count(o.order_id) as n_orders
from stores s cross join nights n
left join orders_clean o on o.store_id = s.store_id and o.order_date = n.night_date and o.day_night = 'Night'
where s.night_enabled
group by all;

-- city x week pool: cost of store-nights that had zero orders
create or replace table empty_night_cost as
select city, cast(floor(date_diff('day', date '2026-08-03', night_date) / 7) as int) + 1 as week_no,
       sum(store_night_cost) filter (where n_orders = 0) as empty_cost,
       count(*) filter (where n_orders = 0) as empty_store_nights,
       count(*) as store_nights
from store_nights group by all;

create or replace table night_orders_cw as
select city, week_no, count(*) as n from orders_clean where day_night = 'Night' and is_post_launch group by all;

-- order-level margin table
create or replace table order_margin as
select o.*,
  case when o.day_night = 'Night' and o.is_post_launch
       then 2300.0 / sn.n_orders else 0 end                                   as store_cost_alloc,
  case when o.day_night = 'Night' and o.is_post_launch
       then coalesce(e.empty_cost, 0) / nc.n else 0 end                       as empty_night_alloc,
  o.net_revenue - o.rider_cost - o.packaging_cost                              as cm_before_store
from orders_clean o
left join store_nights sn on sn.store_id = o.store_id and sn.night_date = o.order_date
left join empty_night_cost e on e.city = o.city and e.week_no = o.week_no
left join night_orders_cw nc on nc.city = o.city and nc.week_no = o.week_no;

alter table order_margin add column cm double;
update order_margin set cm = cm_before_store - store_cost_alloc - empty_night_alloc;

-- refund-adjusted stress view (NOT the cost-sheet definition): the 22% goods
-- margin on refunded GMV is given back
alter table order_margin add column cm_refund_adj double;
update order_margin set cm_refund_adj = cm - 0.22 * refund_gmv;
