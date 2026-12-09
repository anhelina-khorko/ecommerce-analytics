create schema if not exists mart;

drop table if exists mart.dim_date cascade;

create table mart.dim_date as
select
    to_char(d, 'YYYYMMDD')::int as date_key,
    d::date as date,
    extract(year from d)::int as year,
    extract(quarter from d)::int as quarter,
    'Q' || extract(quarter from d)::int as quarter_label,
    extract(month from d)::int as month_number,
    trim(to_char(d, 'Month')) as month_name,
    to_char(d, 'Mon') as month_short,
    to_char(d, 'YYYY-MM') as year_month,
    extract(year from d)::int * 100 + extract(month from d)::int as year_month_number,
    date_trunc('month', d)::date as month_start,
    extract(isodow from d)::int as day_of_week,
    trim(to_char(d, 'Day')) as day_name,
    extract(isodow from d) in (6, 7) as is_weekend
from generate_series(date '2016-01-01', date '2018-12-31', interval '1 day') as d;

alter table mart.dim_date add primary key (date_key);

drop table if exists mart.dim_customer cascade;

create table mart.dim_customer as
with orders_with_items as (
    select distinct order_id
    from staging.stg_order_items
),
customer_orders as (
    select
        c.customer_unique_id,
        o.order_id,
        o.purchased_at,
        c.zip_code_prefix,
        c.city,
        c.state,
        o.is_valid_purchase and oi.order_id is not null as is_purchase
    from staging.stg_orders o
    join staging.stg_customers c on c.customer_id = o.customer_id
    left join orders_with_items oi on oi.order_id = o.order_id
),
latest_address as (
    select distinct on (customer_unique_id)
        customer_unique_id, zip_code_prefix, city, state
    from customer_orders
    order by customer_unique_id, purchased_at desc
),
purchase_stats as (
    select
        customer_unique_id,
        min(purchased_at) filter (where is_purchase) as first_purchase_at,
        max(purchased_at) filter (where is_purchase) as last_purchase_at,
        count(*) filter (where is_purchase) as orders_count
    from customer_orders
    group by customer_unique_id
)
select
    row_number() over (order by a.customer_unique_id)::int as customer_key,
    a.customer_unique_id,
    a.zip_code_prefix,
    a.city,
    a.state,
    s.first_purchase_at,
    s.last_purchase_at,
    date_trunc('month', s.first_purchase_at)::date as cohort_month,
    s.orders_count::int as orders_count,
    s.orders_count > 1 as is_repeat_customer
from latest_address a
join purchase_stats s on s.customer_unique_id = a.customer_unique_id;

alter table mart.dim_customer add primary key (customer_key);
create unique index on mart.dim_customer (customer_unique_id);

drop table if exists mart.dim_product cascade;

create table mart.dim_product as
select
    row_number() over (order by product_id)::int as product_key,
    product_id,
    initcap(replace(category_en, '_', ' ')) as category,
    category_en,
    category_pt,
    photos_qty,
    weight_g,
    length_cm,
    height_cm,
    width_cm
from staging.stg_products;

alter table mart.dim_product add primary key (product_key);
create unique index on mart.dim_product (product_id);

drop table if exists mart.dim_seller cascade;

create table mart.dim_seller as
select
    row_number() over (order by seller_id)::int as seller_key,
    seller_id,
    'Seller ' || left(seller_id, 8) as seller_label,
    zip_code_prefix,
    city,
    state
from staging.stg_sellers;

alter table mart.dim_seller add primary key (seller_key);
create unique index on mart.dim_seller (seller_id);
