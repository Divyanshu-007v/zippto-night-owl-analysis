-- =====================================================================
-- 01_clean.sql  |  raw files -> cleaned tables + audit log   (DuckDB SQL)
-- $DATA is replaced by the dataset folder at run time.
-- =====================================================================

create or replace table raw_orders as
select row_number() over () as raw_row, *
from read_csv('$DATA/orders.csv', all_varchar = true, header = true);

create or replace table stores as select * from read_csv('$DATA/stores.csv');
create or replace table customers as select * from read_csv('$DATA/customers.csv');
create or replace table experiment_assignment as select * from read_csv('$DATA/experiment_assignment.csv');
create or replace table rider_cost as select * from read_csv('$DATA/cost_rider_by_hour.csv');

-- ---------------------------------------------------------------------
-- Stage 1: type the columns, put EVERY timestamp on IST, canonical city
--   * created_at ending in 'Z' is UTC (all legacy_pos rows) -> +05:30
--   * app rows are already IST (no suffix)
--   * 13 raw city spellings -> 4 cities (trim + lower-case + alias map)
-- ---------------------------------------------------------------------
create or replace table orders_typed as
select
  raw_row, order_id, customer_id, store_id, rider_id,
  city as city_raw,
  case lower(trim(city))
    when 'bengaluru' then 'Bengaluru' when 'bangalore' then 'Bengaluru' when 'blr' then 'Bengaluru'
    when 'mumbai'    then 'Mumbai'    when 'bombay'    then 'Mumbai'
    when 'gurugram'  then 'Gurugram'  when 'gurgaon'   then 'Gurugram'
    when 'hyderabad' then 'Hyderabad' when 'hyd'       then 'Hyderabad'
  end as city,
  created_at as created_at_raw,
  source_system,
  created_at like '%Z' as ts_is_utc,
  case when created_at like '%Z'
       then strptime(replace(replace(created_at,'T',' '),'Z',''), '%Y-%m-%d %H:%M:%S') + interval 330 minute
       else strptime(created_at, '%Y-%m-%d %H:%M:%S') end as created_ist,
  -- what a careless reader would get by treating the raw string as IST
  strptime(replace(replace(created_at,'T',' '),'Z',''), '%Y-%m-%d %H:%M:%S') as created_naive,
  status,
  cast(gmv as double) as gmv,
  cast(discount as double) as discount,
  cast(delivery_fee as double) as delivery_fee,
  nullif(promo_code,'') as promo_code,
  cast(promised_minutes as int) as promised_minutes,
  cast(delivered_minutes as double) as delivered_minutes,
  is_test = 'True' as is_test
from raw_orders;

-- ---------------------------------------------------------------------
-- Stage 2: de-duplicate.  Key = (order_id, status).  Refund rows carry an
-- "-R" suffix on the order_id, so a refund never collides with its order.
-- Duplicates are the same order written twice (app twice, legacy twice, or
-- once by each system - the last kind is only visible after the IST fix).
-- Keep the app row when both exist, otherwise the first raw row.
-- ---------------------------------------------------------------------
create or replace table orders_dedup as
select * from orders_typed
qualify row_number() over (partition by order_id, status
                           order by (source_system = 'app') desc, raw_row) = 1;

create or replace table removed_duplicates as
select t.* from orders_typed t
anti join orders_dedup d on d.raw_row = t.raw_row;

-- ---------------------------------------------------------------------
-- Stage 3: split by row type
--   test rows (is_test, order_id 'T*', customer C_TEST_QA)  -> dropped
--   CANCELLED                                                -> dropped (not delivered)
--   REFUNDED (negative gmv, order_id '<order>-R')            -> refunds table
--   DELIVERED                                                -> orders
-- ---------------------------------------------------------------------
create or replace table refunds as
select replace(order_id, '-R', '') as order_id,
       order_id as refund_row_id,
       -gmv as refund_gmv,                 -- stored as a positive amount
       created_ist as refunded_at
from orders_dedup where status = 'REFUNDED' and not is_test;

create or replace table orders_base as
select * from orders_dedup where status = 'DELIVERED' and not is_test;

-- ---------------------------------------------------------------------
-- Stage 4: the analysis table, one row per cleaned delivered order
--   time attributes come from the ORDER's IST timestamp (never the refund's:
--   a refund row is stamped exactly 6h after its order).
-- ---------------------------------------------------------------------
create or replace table orders_clean as
select
  o.order_id, o.customer_id, o.store_id, o.rider_id, o.city,
  o.created_ist,
  cast(o.created_ist as date)                                   as order_date,
  cast(floor(date_diff('day', date '2026-08-03', cast(o.created_ist as date)) / 7) as int) + 1 as week_no,
  cast(extract(hour from o.created_ist) as int)                 as hr,
  case when extract(hour from o.created_ist) < 4 then 'Night' else 'Day' end as day_night,
  case when extract(hour from o.created_ist) < 4  then '1 Night 00-04'
       when extract(hour from o.created_ist) < 11 then '2 Morning 04-11'
       when extract(hour from o.created_ist) < 16 then '3 Midday 11-16'
       when extract(hour from o.created_ist) < 22 then '4 Evening 16-22'
       else '5 Late 22-24' end                                   as hour_band,
  o.created_ist >= timestamp '2026-09-28 00:00:00'              as is_post_launch,
  o.gmv, o.discount, o.delivery_fee, o.promo_code,
  o.promised_minutes, o.delivered_minutes,
  o.delivered_minutes <= o.promised_minutes                     as on_time,
  coalesce(r.refund_gmv, 0)                                     as refund_gmv,
  e.experiment_group                                            as exp_group,
  rc.rider_cost_per_order                                       as rider_cost,
  7.0                                                           as packaging_cost,
  0.22 * (o.gmv - o.discount) + o.delivery_fee                  as net_revenue
from orders_base o
left join refunds r using (order_id)
left join experiment_assignment e using (customer_id)
left join rider_cost rc on rc.hour = cast(extract(hour from o.created_ist) as int);

-- ---------------------------------------------------------------------
-- Audit log  (rows affected, fix, before -> after)
-- ---------------------------------------------------------------------
create or replace table clean_log as
with
 a as (select count(*) n from raw_orders),
 utc as (select count(*) n,
                count(*) filter (where cast(created_ist as date) <> cast(created_naive as date)) date_shift,
                count(*) filter (where (extract(hour from created_ist) < 4) <> (extract(hour from created_naive) < 4)) band_shift
         from orders_typed where ts_is_utc),
 cty as (select count(*) filter (where city_raw not in ('Bengaluru','Mumbai','Gurugram','Hyderabad')) n,
                count(distinct city_raw) d_before, count(distinct city) d_after from orders_typed),
 dup as (select count(*) n,
                count(*) filter (where status='DELIVERED') n_del,
                count(*) filter (where status='CANCELLED') n_can,
                count(*) filter (where status='REFUNDED')  n_ref,
                count(*) filter (where is_test) n_test
         from removed_duplicates),
 xdup as (select count(*) n from removed_duplicates r
          join orders_dedup d using (order_id, status) where r.source_system <> d.source_system),
 tst as (select count(*) n_raw, count(*) filter (where status='DELIVERED') n_del_raw from orders_typed where is_test),
 tst2 as (select count(*) n from orders_dedup where is_test),
 can as (select count(*) n from orders_dedup where status='CANCELLED' and not is_test),
 ref as (select count(*) n_raw from orders_typed where status='REFUNDED'),
 ref2 as (select count(*) n, count(*) filter (where o.order_id is not null) linked from refunds r left join orders_base o using(order_id)),
 fin as (select count(*) n from orders_clean)
select 1 as step, 'Raw rows loaded' as issue, (select n from a) as rows_affected,
       'baseline: orders.csv as delivered' as fix, (select n from a) as rows_before, (select n from a) as rows_after
union all select 2, 'Timestamps in UTC (created_at ends in Z, all source_system = legacy_pos)', (select n from utc),
       'convert to IST (+05:30); ' || (select date_shift from utc) || ' rows change calendar date and ' || (select band_shift from utc) || ' rows flip night/day if left in UTC',
       (select n from utc), 0
union all select 3, 'City spelling variants (Bombay, mumbai, BLR, Bangalore, bengaluru, Gurgaon, gurugram, hyderabad, Hyd ...)', (select n from cty),
       'trim + lower-case + alias map: ' || (select d_before from cty) || ' spellings -> ' || (select d_after from cty) || ' cities', (select d_before from cty), (select d_after from cty)
union all select 4, 'Duplicate rows (same order_id + status written 2x)', (select n from dup),
       'keep 1 row per (order_id,status): ' || (select n_del from dup) || ' DELIVERED, ' || (select n_can from dup) || ' CANCELLED, ' || (select n_ref from dup) || ' REFUNDED (' || (select n_test from dup) || ' of the duplicates were test rows); ' || (select n from xdup) || ' were app-vs-legacy pairs only visible after the IST fix',
       (select n from a), (select count(*) from orders_dedup)
union all select 5, 'Test orders (is_test, T-ids, customer C_TEST_QA, GMV = 1.00)', (select n from tst2),
       'dropped after de-dup (' || (select n_raw from tst) || ' before de-dup)', (select count(*) from orders_dedup), (select count(*) from orders_dedup where not is_test)
union all select 6, 'Cancelled orders (no delivered_minutes)', (select n from can),
       'excluded: not delivered', (select count(*) from orders_dedup where not is_test), (select count(*) from orders_dedup where not is_test and status<>'CANCELLED')
union all select 7, 'Refunds stored as negative rows (order_id + "-R", status REFUNDED, stamped 6h after the order)', (select n from ref2),
       'moved to refunds table, linked to the original order (' || (select linked from ref2) || ' of ' || (select n from ref2) || ' linked); time attributes taken from the ORDER row',
       (select count(*) from orders_dedup where not is_test and status<>'CANCELLED'), (select count(*) from orders_clean)
union all select 8, 'Cleaned delivered orders (all 16 weeks)', (select n from fin), 'orders_clean', (select n from fin), (select n from fin);
