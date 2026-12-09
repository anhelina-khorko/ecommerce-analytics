select 'fct_order_items.customer_key exists in dim_customer' as check_name, 'error' as severity, count(*) as failed_rows
from mart.fct_order_items f
left join mart.dim_customer d on d.customer_key = f.customer_key
where d.customer_key is null
union all
select 'fct_order_items.product_key exists in dim_product', 'error', count(*)
from mart.fct_order_items f
left join mart.dim_product d on d.product_key = f.product_key
where d.product_key is null
union all
select 'fct_order_items.seller_key exists in dim_seller', 'error', count(*)
from mart.fct_order_items f
left join mart.dim_seller d on d.seller_key = f.seller_key
where d.seller_key is null
union all
select 'fct_order_items.purchase_date_key exists in dim_date', 'error', count(*)
from mart.fct_order_items f
left join mart.dim_date d on d.date_key = f.purchase_date_key
where d.date_key is null
union all
select 'fct_reviews.customer_key exists in dim_customer', 'error', count(*)
from mart.fct_reviews f
left join mart.dim_customer d on d.customer_key = f.customer_key
where d.customer_key is null
union all
select 'fct_reviews.purchase_date_key exists in dim_date', 'error', count(*)
from mart.fct_reviews f
left join mart.dim_date d on d.date_key = f.purchase_date_key
where d.date_key is null
union all
select 'fct_reviews.seller_key is set (orders without items have no seller)', 'warn', count(*)
from mart.fct_reviews
where seller_key is null
union all
select 'raw.order_items.product_id exists in raw.products', 'error', count(*)
from raw.order_items i
left join raw.products p on p.product_id = i.product_id
where p.product_id is null
union all
select 'raw.order_items.seller_id exists in raw.sellers', 'error', count(*)
from raw.order_items i
left join raw.sellers s on s.seller_id = i.seller_id
where s.seller_id is null
union all
select 'raw.orders.customer_id exists in raw.customers', 'error', count(*)
from raw.orders o
left join raw.customers c on c.customer_id = o.customer_id
where c.customer_id is null
union all
select 'raw.order_reviews.order_id exists in raw.orders', 'error', count(*)
from raw.order_reviews r
left join raw.orders o on o.order_id = r.order_id
where o.order_id is null
union all
select 'raw.orders has at least one item', 'warn', count(*)
from raw.orders o
where not exists (select 1 from raw.order_items i where i.order_id = o.order_id)
union all
select 'raw.orders has at least one payment', 'warn', count(*)
from raw.orders o
where not exists (select 1 from raw.order_payments p where p.order_id = o.order_id)
union all
select 'raw.customers.zip_code_prefix exists in raw.geolocation', 'warn', count(*)
from raw.customers c
where not exists (
    select 1 from raw.geolocation g where g.geolocation_zip_code_prefix = c.customer_zip_code_prefix
);
