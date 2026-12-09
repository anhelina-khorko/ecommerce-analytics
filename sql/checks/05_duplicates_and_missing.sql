select 'orders with more than one review' as check_name, 'warn' as severity, count(*) as failed_rows
from (
    select order_id from raw.order_reviews group by order_id having count(*) > 1
) x
union all
select 'review_id reused for several orders', 'warn', count(*)
from (
    select review_id from raw.order_reviews group by review_id having count(*) > 1
) x
union all
select 'fct_order_items has exactly one review score per order', 'error', count(*)
from (
    select order_id from mart.fct_order_items group by order_id having count(distinct review_score) > 1
) x
union all
select 'orders without a review', 'warn', count(*)
from raw.orders o
where not exists (select 1 from raw.order_reviews r where r.order_id = o.order_id)
union all
select 'products without a category name (raw)', 'warn', count(*)
from raw.products
where product_category_name is null
union all
select 'categories without an English translation (raw)', 'warn', count(distinct p.product_category_name)
from raw.products p
left join raw.product_category_name_translation t on t.product_category_name = p.product_category_name
where p.product_category_name is not null and t.product_category_name is null
union all
select 'products without an English category (mart)', 'error', count(*)
from mart.dim_product
where category_en is null
union all
select 'products without weight or dimensions', 'warn', count(*)
from raw.products
where product_weight_g is null or product_length_cm is null
union all
select 'exact duplicate rows in geolocation', 'warn', count(*) - count(distinct (
    geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state
))
from raw.geolocation
union all
select 'customer_unique_id with several customer_id values (repeat buyers)', 'warn', count(*)
from (
    select customer_unique_id from raw.customers group by customer_unique_id having count(*) > 1
) x
union all
select 'review texts shorter than 3 characters', 'warn', count(*)
from staging.stg_order_reviews
where review_message is not null and length(review_message) < 3
union all
select 'review texts not yet classified by the AI step', 'warn', count(*)
from mart.fct_reviews
where topic = 'Not classified';
