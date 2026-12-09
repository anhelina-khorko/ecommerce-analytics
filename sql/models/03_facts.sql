create schema if not exists ai;

create table if not exists ai.review_classification (
    review_id text primary key,
    review_text text not null,
    topic text not null,
    topic_score numeric(6, 4),
    sentiment text not null,
    sentiment_score numeric(6, 4),
    topic_model text not null,
    sentiment_model text not null,
    classified_at timestamptz not null default now()
);

drop table if exists mart.fct_order_items cascade;

create table mart.fct_order_items as
with purchases as (
    select o.*, c.customer_unique_id
    from staging.stg_orders o
    join staging.stg_customers c on c.customer_id = o.customer_id
    where o.is_valid_purchase
),
order_review as (
    select order_id, review_score
    from staging.stg_order_reviews
    where is_latest_for_order
)
select
    i.order_id,
    i.order_item_id,
    dc.customer_key,
    dp.product_key,
    ds.seller_key,
    to_char(p.purchased_at, 'YYYYMMDD')::int as purchase_date_key,
    p.order_status,
    i.price,
    i.freight_value,
    p.is_delivered::int as is_delivered,
    case when p.is_delivered then p.delivered_to_customer_at::date - p.purchased_at::date end as delivery_days,
    case when p.is_delivered then (p.delivered_to_customer_at::date > p.estimated_delivery_date)::int end as delivered_late,
    case when p.is_delivered then p.delivered_to_customer_at::date - p.estimated_delivery_date end as days_vs_estimate,
    case
        when not p.is_delivered then 'Not delivered'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= -15 then '15+ days early'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= -8 then '8-14 days early'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 0 then '0-7 days early'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 3 then '1-3 days late'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 7 then '4-7 days late'
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 14 then '8-14 days late'
        else '15+ days late'
    end as delivery_vs_estimate,
    case
        when not p.is_delivered then 8
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= -15 then 1
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= -8 then 2
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 0 then 3
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 3 then 4
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 7 then 5
        when p.delivered_to_customer_at::date - p.estimated_delivery_date <= 14 then 6
        else 7
    end as delivery_vs_estimate_order,
    r.review_score,
    (r.review_score is not null)::int as has_review,
    (r.review_score <= 2)::int as is_low_review,
    (
        (extract(year from p.purchased_at) - extract(year from dc.cohort_month)) * 12
        + extract(month from p.purchased_at) - extract(month from dc.cohort_month)
    )::int as months_since_first_purchase,
    (p.purchased_at = dc.first_purchase_at)::int as is_first_order
from staging.stg_order_items i
join purchases p on p.order_id = i.order_id
join mart.dim_customer dc on dc.customer_unique_id = p.customer_unique_id
join mart.dim_product dp on dp.product_id = i.product_id
join mart.dim_seller ds on ds.seller_id = i.seller_id
left join order_review r on r.order_id = i.order_id;

alter table mart.fct_order_items add primary key (order_id, order_item_id);

drop table if exists mart.fct_reviews cascade;

create table mart.fct_reviews as
with order_main_item as (
    select distinct on (order_id) order_id, product_id, seller_id
    from staging.stg_order_items
    order by order_id, price desc, order_item_id
)
select
    row_number() over (order by r.review_id, r.order_id)::int as review_key,
    r.review_id,
    r.order_id,
    dc.customer_key,
    ds.seller_key,
    dp.product_key,
    to_char(o.purchased_at, 'YYYYMMDD')::int as purchase_date_key,
    to_char(r.review_created_date, 'YYYYMMDD')::int as review_date_key,
    o.order_status,
    r.review_score,
    (r.review_score <= 2)::int as is_low_review,
    (r.review_text is not null)::int as has_comment,
    r.review_title,
    r.review_message,
    r.review_text,
    r.is_latest_for_order::int as is_latest_for_order,
    case when o.is_delivered then (o.delivered_to_customer_at::date > o.estimated_delivery_date)::int end as delivered_late,
    case when o.is_delivered then o.delivered_to_customer_at::date - o.purchased_at::date end as delivery_days,
    case
        when r.review_text is null then 'No comment'
        else coalesce(ac.topic, 'Not classified')
    end as topic,
    case
        when r.review_text is null then 'No comment'
        else coalesce(ac.sentiment, 'Not classified')
    end as sentiment,
    ac.topic_score,
    ac.sentiment_score
from staging.stg_order_reviews r
join staging.stg_orders o on o.order_id = r.order_id
join staging.stg_customers c on c.customer_id = o.customer_id
join mart.dim_customer dc on dc.customer_unique_id = c.customer_unique_id
left join order_main_item m on m.order_id = r.order_id
left join mart.dim_seller ds on ds.seller_id = m.seller_id
left join mart.dim_product dp on dp.product_id = m.product_id
left join ai.review_classification ac on ac.review_id = r.review_id;

alter table mart.fct_reviews add primary key (review_key);
create index on mart.fct_reviews (order_id);
