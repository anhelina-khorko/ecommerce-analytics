create extension if not exists unaccent;

drop schema if exists staging cascade;

create schema staging;

create or replace function staging.clean_city(city text)
returns text
language sql
stable
as $$
    select case
        when city is null or city ~ '@' or city ~ '^\s*\d+\s*$' then null
        else nullif(
            trim(
                regexp_replace(
                    replace(lower(unaccent(trim(city))), '´', ''''),
                    '\s+-\s+.*$|\s*[/,\\].*$',
                    ''
                )
            ),
            ''
        )
    end
$$;

create or replace view staging.stg_orders as
select
    order_id,
    customer_id,
    lower(trim(order_status)) as order_status,
    order_purchase_timestamp::timestamp as purchased_at,
    order_approved_at::timestamp as approved_at,
    case
        when order_delivered_carrier_date::timestamp < order_purchase_timestamp::timestamp then null
        else order_delivered_carrier_date::timestamp
    end as delivered_to_carrier_at,
    order_delivered_customer_date::timestamp as delivered_to_customer_at,
    order_estimated_delivery_date::date as estimated_delivery_date,
    lower(trim(order_status)) not in ('canceled', 'unavailable') as is_valid_purchase,
    lower(trim(order_status)) = 'delivered' and order_delivered_customer_date is not null as is_delivered
from raw.orders;

create or replace view staging.stg_order_items as
select
    order_id,
    order_item_id::int as order_item_id,
    product_id,
    seller_id,
    shipping_limit_date::timestamp as shipping_limit_at,
    price::numeric(12, 2) as price,
    freight_value::numeric(12, 2) as freight_value
from raw.order_items;

create or replace view staging.stg_order_payments as
select
    order_id,
    payment_sequential::int as payment_sequential,
    lower(trim(payment_type)) as payment_type,
    payment_installments::int as payment_installments,
    payment_value::numeric(12, 2) as payment_value
from raw.order_payments;

create or replace view staging.stg_order_reviews as
select
    review_id,
    order_id,
    review_score::int as review_score,
    nullif(trim(review_comment_title), '') as review_title,
    nullif(trim(regexp_replace(review_comment_message, '\s+', ' ', 'g')), '') as review_message,
    nullif(
        concat_ws(
            '. ',
            nullif(trim(review_comment_title), ''),
            nullif(trim(regexp_replace(review_comment_message, '\s+', ' ', 'g')), '')
        ),
        ''
    ) as review_text,
    review_creation_date::date as review_created_date,
    review_answer_timestamp::timestamp as review_answered_at,
    row_number() over (
        partition by order_id
        order by review_answer_timestamp::timestamp desc, review_creation_date::date desc, review_id
    ) = 1 as is_latest_for_order
from raw.order_reviews;

create or replace view staging.stg_customers as
select
    customer_id,
    customer_unique_id,
    customer_zip_code_prefix as zip_code_prefix,
    staging.clean_city(customer_city) as city,
    upper(trim(customer_state)) as state
from raw.customers;

create or replace view staging.stg_sellers as
select
    seller_id,
    seller_zip_code_prefix as zip_code_prefix,
    staging.clean_city(seller_city) as city,
    upper(trim(seller_state)) as state
from raw.sellers;

create or replace view staging.stg_category_translation as
select product_category_name as category_pt, product_category_name_english as category_en
from raw.product_category_name_translation
union all
select category_pt, category_en
from (
    values
        ('pc_gamer', 'pc_gamer'),
        ('portateis_cozinha_e_preparadores_de_alimentos', 'portable_kitchen_food_preparers')
) as manual (category_pt, category_en)
where not exists (
    select 1 from raw.product_category_name_translation t where t.product_category_name = manual.category_pt
);

create or replace view staging.stg_products as
select
    p.product_id,
    coalesce(p.product_category_name, 'unknown') as category_pt,
    coalesce(t.category_en, 'unknown') as category_en,
    p.product_name_lenght::int as name_length,
    p.product_description_lenght::int as description_length,
    p.product_photos_qty::int as photos_qty,
    p.product_weight_g::int as weight_g,
    p.product_length_cm::int as length_cm,
    p.product_height_cm::int as height_cm,
    p.product_width_cm::int as width_cm
from raw.products p
left join staging.stg_category_translation t on t.category_pt = p.product_category_name;

create or replace view staging.stg_geolocation as
select
    geolocation_zip_code_prefix as zip_code_prefix,
    round(avg(geolocation_lat::numeric), 6) as latitude,
    round(avg(geolocation_lng::numeric), 6) as longitude,
    mode() within group (order by staging.clean_city(geolocation_city)) as city,
    mode() within group (order by upper(geolocation_state)) as state
from raw.geolocation
where geolocation_lat::numeric between -34 and 6
  and geolocation_lng::numeric between -74 and -34
group by geolocation_zip_code_prefix;
