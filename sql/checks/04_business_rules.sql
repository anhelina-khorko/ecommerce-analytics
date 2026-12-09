select 'delivery date is not earlier than purchase date' as check_name, 'error' as severity, count(*) as failed_rows
from staging.stg_orders
where delivered_to_customer_at < purchased_at
union all
select 'approval date is not earlier than purchase date', 'error', count(*)
from staging.stg_orders
where approved_at < purchased_at
union all
select 'carrier hand-over date is not earlier than purchase date (raw)', 'warn', count(*)
from raw.orders
where order_delivered_carrier_date::timestamp < order_purchase_timestamp::timestamp
union all
select 'carrier hand-over date is not earlier than purchase date (staging)', 'error', count(*)
from staging.stg_orders
where delivered_to_carrier_at < purchased_at
union all
select 'delivered orders have a delivery date', 'warn', count(*)
from staging.stg_orders
where order_status = 'delivered' and delivered_to_customer_at is null
union all
select 'non-delivered orders have no delivery date', 'warn', count(*)
from staging.stg_orders
where order_status <> 'delivered' and delivered_to_customer_at is not null
union all
select 'price is positive', 'error', count(*)
from staging.stg_order_items
where price <= 0 or price is null
union all
select 'freight value is not negative', 'error', count(*)
from staging.stg_order_items
where freight_value < 0 or freight_value is null
union all
select 'payment value is positive', 'warn', count(*)
from staging.stg_order_payments
where payment_value <= 0
union all
select 'payments match items plus freight (tolerance 0.05)', 'warn', count(*)
from (
    select order_id, sum(payment_value) as paid
    from staging.stg_order_payments
    group by order_id
) p
join (
    select order_id, sum(price + freight_value) as billed
    from staging.stg_order_items
    group by order_id
) i using (order_id)
where abs(paid - billed) > 0.05
union all
select 'delivery_days is not negative in fct_order_items', 'error', count(*)
from mart.fct_order_items
where delivery_days < 0
union all
select 'delivered_late is set for every delivered item', 'error', count(*)
from mart.fct_order_items
where is_delivered = 1 and delivered_late is null
union all
select 'months_since_first_purchase is not negative', 'error', count(*)
from mart.fct_order_items
where months_since_first_purchase < 0
union all
select 'review answer is not earlier than review creation', 'error', count(*)
from staging.stg_order_reviews
where review_answered_at < review_created_date
union all
select 'fct_order_items revenue equals staging revenue for valid orders', 'error',
       (abs(
           (select sum(price) from mart.fct_order_items)
           - (select sum(i.price) from staging.stg_order_items i
              join staging.stg_orders o using (order_id) where o.is_valid_purchase)
       ) > 0.01)::int;
