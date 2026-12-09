with orders as (
    select distinct order_id, delivered_late, days_vs_estimate, delivery_days, review_score
    from mart.fct_order_items
    where is_delivered = 1 and review_score is not null
)
select
    case delivered_late when 1 then 'Late' else 'On time' end as delivery,
    count(*) as orders,
    round(avg(review_score), 2) as avg_review_score,
    percentile_cont(0.5) within group (order by review_score) as median_review_score,
    round(100.0 * avg((review_score <= 2)::int), 1) as low_review_pct,
    round(100.0 * avg((review_score = 5)::int), 1) as five_star_pct,
    round(avg(delivery_days), 1) as avg_delivery_days
from orders
group by delivered_late
order by delivered_late;

with orders as (
    select distinct order_id, days_vs_estimate, review_score
    from mart.fct_order_items
    where is_delivered = 1 and review_score is not null
)
select
    case
        when days_vs_estimate <= -15 then '1. 15+ days early'
        when days_vs_estimate <= -8 then '2. 8-14 days early'
        when days_vs_estimate <= 0 then '3. 0-7 days early'
        when days_vs_estimate <= 3 then '4. 1-3 days late'
        when days_vs_estimate <= 7 then '5. 4-7 days late'
        when days_vs_estimate <= 14 then '6. 8-14 days late'
        else '7. 15+ days late'
    end as delivery_vs_estimate,
    count(*) as orders,
    round(avg(review_score), 2) as avg_review_score,
    round(100.0 * avg((review_score <= 2)::int), 1) as low_review_pct
from orders
group by 1
order by 1;

with orders as (
    select distinct f.order_id, f.delivered_late, f.review_score, c.state
    from mart.fct_order_items f
    join mart.dim_customer c on c.customer_key = f.customer_key
    where f.is_delivered = 1 and f.review_score is not null
)
select
    state,
    count(*) as orders,
    round(100.0 * avg(delivered_late), 1) as late_delivery_rate_pct,
    round(avg(review_score), 2) as avg_review_score
from orders
group by state
having count(*) >= 500
order by late_delivery_rate_pct desc;
