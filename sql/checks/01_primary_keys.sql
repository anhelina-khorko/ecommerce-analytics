select 'mart.dim_date.date_key is unique and not null' as check_name, 'error' as severity,
       count(*) - count(distinct date_key) + count(*) filter (where date_key is null) as failed_rows
from mart.dim_date
union all
select 'mart.dim_customer.customer_key is unique and not null', 'error',
       count(*) - count(distinct customer_key) + count(*) filter (where customer_key is null)
from mart.dim_customer
union all
select 'mart.dim_customer.customer_unique_id is unique', 'error',
       count(*) - count(distinct customer_unique_id)
from mart.dim_customer
union all
select 'mart.dim_product.product_key is unique and not null', 'error',
       count(*) - count(distinct product_key) + count(*) filter (where product_key is null)
from mart.dim_product
union all
select 'mart.dim_seller.seller_key is unique and not null', 'error',
       count(*) - count(distinct seller_key) + count(*) filter (where seller_key is null)
from mart.dim_seller
union all
select 'mart.fct_order_items (order_id, order_item_id) is unique and not null', 'error',
       count(*) - count(distinct (order_id, order_item_id))
       + count(*) filter (where order_id is null or order_item_id is null)
from mart.fct_order_items
union all
select 'mart.fct_reviews.review_key is unique and not null', 'error',
       count(*) - count(distinct review_key) + count(*) filter (where review_key is null)
from mart.fct_reviews
union all
select 'raw.orders.order_id is unique and not null', 'error',
       count(*) - count(distinct order_id) + count(*) filter (where order_id is null)
from raw.orders
union all
select 'raw.order_reviews.review_id is unique', 'warn',
       count(*) - count(distinct review_id)
from raw.order_reviews
union all
select 'raw.order_reviews (review_id, order_id) is unique', 'error',
       count(*) - count(distinct (review_id, order_id))
from raw.order_reviews;
