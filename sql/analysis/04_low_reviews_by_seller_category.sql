with order_category as (
    select distinct f.order_id, p.category, f.review_score, f.is_low_review, f.delivered_late
    from mart.fct_order_items f
    join mart.dim_product p on p.product_key = f.product_key
    where f.has_review = 1
)
select
    category,
    count(*) as reviewed_orders,
    sum(is_low_review) as low_reviews,
    round(100.0 * avg(is_low_review), 1) as low_review_pct,
    round(avg(review_score), 2) as avg_review_score,
    round(100.0 * sum(is_low_review) / sum(sum(is_low_review)) over (), 1) as share_of_all_low_reviews_pct,
    rank() over (order by sum(is_low_review) desc) as rank_by_low_reviews
from order_category
group by category
having count(*) >= 200
order by low_reviews desc
limit 15;

with order_seller as (
    select distinct f.order_id, f.seller_key, f.review_score, f.is_low_review, f.delivered_late, f.delivery_days
    from mart.fct_order_items f
    where f.has_review = 1
),
seller_stats as (
    select
        s.seller_label,
        s.city,
        s.state,
        count(*) as reviewed_orders,
        sum(o.is_low_review) as low_reviews,
        round(100.0 * avg(o.is_low_review), 1) as low_review_pct,
        round(avg(o.review_score), 2) as avg_review_score,
        round(100.0 * avg(o.delivered_late), 1) as late_delivery_rate_pct,
        round(100.0 * sum(o.is_low_review) / sum(sum(o.is_low_review)) over (), 2) as share_of_all_low_reviews_pct,
        round(100.0 * sum(sum(o.is_low_review)) over (order by sum(o.is_low_review) desc, s.seller_label rows unbounded preceding)
            / sum(sum(o.is_low_review)) over (), 1) as cumulative_share_pct
    from order_seller o
    join mart.dim_seller s on s.seller_key = o.seller_key
    group by s.seller_label, s.city, s.state
)
select *
from seller_stats
order by low_reviews desc, seller_label
limit 20;

with seller_low as (
    select seller_key, sum(is_low_review) as low_reviews
    from (select distinct order_id, seller_key, is_low_review from mart.fct_order_items where has_review = 1) o
    group by seller_key
),
ranked as (
    select
        low_reviews,
        row_number() over (order by low_reviews desc) as seller_rank,
        count(*) over () as sellers,
        sum(low_reviews) over () as total_low_reviews,
        sum(low_reviews) over (order by low_reviews desc rows unbounded preceding) as cumulative_low_reviews
    from seller_low
)
select
    min(seller_rank) as sellers_needed,
    max(sellers) as sellers_total,
    round(100.0 * min(seller_rank) / max(sellers), 1) as sellers_needed_pct
from ranked
where cumulative_low_reviews >= 0.5 * total_low_reviews;

select
    topic,
    count(*) as low_reviews_with_text,
    round(100.0 * count(*) / sum(count(*)) over (), 1) as share_pct,
    round(100.0 * avg(delivered_late), 1) as late_delivery_rate_pct
from mart.fct_reviews
where is_low_review = 1 and has_comment = 1
group by topic
order by low_reviews_with_text desc;
